public struct Counter {
    public private(set) var value: Int = 0
    public init() {}
    public mutating func increment() { value += 1 }
}
