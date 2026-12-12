import XCTest
@testable import CounterExample

final class CounterExampleTests: XCTestCase {
    func testIncrement() {
        var counter = Counter()
        counter.increment()
        XCTAssertEqual(counter.value, 1)
    }
}
