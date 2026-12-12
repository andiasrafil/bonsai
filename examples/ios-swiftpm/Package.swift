// swift-tools-version: 5.9
import PackageDescription

let package = Package(
    name: "CounterExample",
    targets: [
        .executableTarget(name: "CounterExample"),
        .testTarget(name: "CounterExampleTests", dependencies: ["CounterExample"])
    ]
)
