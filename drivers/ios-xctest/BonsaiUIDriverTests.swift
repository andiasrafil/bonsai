import Foundation
import Network
import XCTest

/// Bonsai Mini XCTest UI Driver
/// Zero-dependency, 100% public Apple API (XCTest + Network.framework).
/// Exposes a lightweight localhost HTTP JSON server on the iOS Simulator so
/// `bonsai ui` can capture `@e1` accessibility snapshots and perform tap/type/swipe.
final class BonsaiUIDriverTests: XCTestCase {

    private var listener: NWListener?
    private let queue = DispatchQueue(label: "dev.bonsai.ui-driver")

    func testServe() throws {
        let portValue = UInt16(ProcessInfo.processInfo.environment["BONSAI_XCTEST_PORT"] ?? "8765") ?? 8765
        let port = NWEndpoint.Port(rawValue: portValue) ?? 8765

        let listener = try NWListener(using: .tcp, on: port)
        self.listener = listener

        listener.newConnectionHandler = { [weak self] connection in
            self?.handle(connection: connection)
        }

        listener.stateUpdateHandler = { state in
            if case .ready = state {
                print("[bonsai-xctest] Listening on http://127.0.0.1:\(portValue)")
            }
        }

        listener.start(queue: queue)

        // Keep XCTest runner alive until terminated by `bonsai`
        let keepAlive = expectation(description: "Bonsai UI Driver server")
        keepAlive.isInverted = true
        wait(for: [keepAlive], timeout: 60 * 60 * 24)
    }

    // MARK: - Minimal HTTP Handling

    private func handle(connection: NWConnection) {
        connection.start(queue: queue)
        connection.receive(minimumIncompleteLength: 1, maximumLength: 65536) { [weak self] data, _, _, _ in
            guard let self = self, let data = data, let raw = String(data: data, encoding: .utf8) else {
                connection.cancel()
                return
            }
            self.route(rawRequest: raw) { status, body in
                let response = "HTTP/1.1 \(status)\r\nContent-Type: application/json\r\nContent-Length: \(body.utf8.count)\r\nConnection: close\r\n\r\n\(body)"
                connection.send(content: response.data(using: .utf8), completion: .contentProcessed { _ in
                    connection.cancel()
                })
            }
        }
    }

    private func route(rawRequest: String, completion: @escaping (String, String) -> Void) {
        let parts = rawRequest.components(separatedBy: "\r\n\r\n")
        let headerLines = (parts.first ?? "").components(separatedBy: "\r\n")
        let requestLine = (headerLines.first ?? "").components(separatedBy: " ")
        guard requestLine.count >= 2 else {
            completion("400 Bad Request", #"{"error":"invalid request"}"#)
            return
        }

        let method = requestLine[0]
        let fullPath = requestLine[1]
        let bodyString = parts.count > 1 ? parts[1] : ""
        let bodyData = bodyString.data(using: .utf8) ?? Data()
        let jsonBody = (try? JSONSerialization.jsonObject(with: bodyData) as? [String: Any]) ?? [:]

        let urlComps = URLComponents(string: "http://127.0.0.1\(fullPath)")
        let path = urlComps?.path ?? fullPath
        let bundleId = urlComps?.queryItems?.first(where: { $0.name == "bundleId" })?.value
            ?? (jsonBody["bundleId"] as? String)

        DispatchQueue.main.async {
            switch (method, path) {
            case ("GET", "/health"):
                completion("200 OK", #"{"status":"ok","driver":"bonsai-xctest"}"#)

            case ("GET", "/snapshot"):
                let nodes = self.captureSnapshot(bundleId: bundleId)
                completion("200 OK", self.encodeJSON(nodes))

            case ("POST", "/tap"):
                guard let x = (jsonBody["x"] as? NSNumber)?.doubleValue,
                      let y = (jsonBody["y"] as? NSNumber)?.doubleValue else {
                    completion("400 Bad Request", #"{"error":"missing x/y"}"#)
                    return
                }
                self.performTap(x: x, y: y, bundleId: bundleId)
                completion("200 OK", #"{"ok":true}"#)

            case ("POST", "/type"):
                guard let text = jsonBody["text"] as? String else {
                    completion("400 Bad Request", #"{"error":"missing text"}"#)
                    return
                }
                self.performType(text: text, bundleId: bundleId)
                completion("200 OK", #"{"ok":true}"#)

            case ("POST", "/swipe"):
                guard let x1 = (jsonBody["x1"] as? NSNumber)?.doubleValue,
                      let y1 = (jsonBody["y1"] as? NSNumber)?.doubleValue,
                      let x2 = (jsonBody["x2"] as? NSNumber)?.doubleValue,
                      let y2 = (jsonBody["y2"] as? NSNumber)?.doubleValue else {
                    completion("400 Bad Request", #"{"error":"missing x1/y1/x2/y2"}"#)
                    return
                }
                self.performSwipe(x1: x1, y1: y1, x2: x2, y2: y2, bundleId: bundleId)
                completion("200 OK", #"{"ok":true}"#)

            default:
                completion("404 Not Found", #"{"error":"not found"}"#)
            }
        }
    }

    // MARK: - XCUIApplication Actions

    private func targetApp(bundleId: String?) -> XCUIApplication {
        if let bundleId = bundleId, !bundleId.isEmpty {
            return XCUIApplication(bundleIdentifier: bundleId)
        }
        return XCUIApplication(bundleIdentifier: "com.apple.springboard")
    }

    private func captureSnapshot(bundleId: String?) -> [[String: Any]] {
        let app = targetApp(bundleId: bundleId)
        guard let root = try? app.snapshot() else { return [] }
        var out: [[String: Any]] = []
        collect(snapshot: root, into: &out)
        return out
    }

    private func collect(snapshot: XCUIElementSnapshot, into out: inout [[String: Any]]) {
        let frame = snapshot.frame
        if frame.width > 0 && frame.height > 0 {
            let roleName = elementTypeName(snapshot.elementType)
            let clickableTypes: Set<XCUIElement.ElementType> = [
                .button, .textField, .secureTextField, .searchField, .switch, .checkBox, .cell, .link, .tab
            ]
            out.append([
                "role": roleName,
                "identifier": snapshot.identifier,
                "label": snapshot.label,
                "value": "\(snapshot.value ?? "")",
                "enabled": snapshot.isEnabled,
                "clickable": clickableTypes.contains(snapshot.elementType),
                "frame": [
                    "x": Int(frame.origin.x),
                    "y": Int(frame.origin.y),
                    "width": Int(frame.size.width),
                    "height": Int(frame.size.height),
                ],
            ])
        }
        for child in snapshot.children {
            collect(snapshot: child, into: &out)
        }
    }

    private func performTap(x: Double, y: Double, bundleId: String?) {
        let app = targetApp(bundleId: bundleId)
        let coord = app.coordinate(withNormalizedOffset: .zero).withOffset(CGVector(dx: x, dy: y))
        coord.tap()
    }

    private func performType(text: String, bundleId: String?) {
        let app = targetApp(bundleId: bundleId)
        app.typeText(text)
    }

    private func performSwipe(x1: Double, y1: Double, x2: Double, y2: Double, bundleId: String?) {
        let app = targetApp(bundleId: bundleId)
        let start = app.coordinate(withNormalizedOffset: .zero).withOffset(CGVector(dx: x1, dy: y1))
        let end = app.coordinate(withNormalizedOffset: .zero).withOffset(CGVector(dx: x2, dy: y2))
        start.press(forDuration: 0.05, thenDragTo: end)
    }

    private func elementTypeName(_ type: XCUIElement.ElementType) -> String {
        switch type {
        case .button: return "XCUIElementTypeButton"
        case .textField: return "XCUIElementTypeTextField"
        case .secureTextField: return "XCUIElementTypeSecureTextField"
        case .searchField: return "XCUIElementTypeSearchField"
        case .staticText: return "XCUIElementTypeStaticText"
        case .switch: return "XCUIElementTypeSwitch"
        case .checkBox: return "XCUIElementTypeCheckBox"
        case .cell: return "XCUIElementTypeCell"
        case .link: return "XCUIElementTypeLink"
        case .image: return "XCUIElementTypeImage"
        default: return "XCUIElementTypeOther"
        }
    }

    private func encodeJSON(_ obj: Any) -> String {
        guard let data = try? JSONSerialization.data(withJSONObject: obj),
              let str = String(data: data, encoding: .utf8) else {
            return "[]"
        }
        return str
    }
}
