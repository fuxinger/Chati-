import SwiftUI
@main struct PublicSimulatorProbe: App {
    var body: some Scene {
        WindowGroup {
            Text("Synthetic Apple runner probe")
                .accessibilityIdentifier("synthetic.probe")
        }
    }
}
