import SwiftUI
import NetworkExtension
import UniformTypeIdentifiers

@main
struct BehnoVPNApp: App {
    var body: some Scene { WindowGroup { Home() } }
}

struct Home: View {
    @State private var manager: NETunnelProviderManager?
    @State private var status = NEVPNStatus.invalid
    @State private var profile = ""
    @State private var importing = false
    @State private var busy = true
    @State private var message = ""
    private let provider = Bundle.main.bundleIdentifier! + ".Tunnel"
    private var idle: Bool { status == .invalid || status == .disconnected }

    var body: some View {
        NavigationStack {
            Form {
                Section("WireGuard") {
                    Label(status == .connected ? "Tunnel active" : idle ? "Disconnected" : "Changing state…",
                          systemImage: status == .connected ? "lock.shield.fill" : "shield")
                    Button(profile.isEmpty ? "Import BehnoVPN .conf" : "Replace profile") { importing = true }
                        .disabled(!idle)
                    Button(idle ? "Connect" : "Disconnect") {
                        if idle { busy = true; Task { await connect() } }
                        else { manager?.connection.stopVPNTunnel() }
                    }.disabled(idle && profile.isEmpty)
                }
                Text("Profiles stay in memory. Import again after reopening the app. Tunnel status does not verify Internet access.")
                if !message.isEmpty { Text(message).foregroundStyle(.red) }
            }
            .disabled(busy)
            .navigationTitle("Behno-VPN")
            .task {
                defer { busy = false }
                do {
                    let all = try await NETunnelProviderManager.loadAllFromPreferences()
                    manager = all.first { ($0.protocolConfiguration as? NETunnelProviderProtocol)?.providerBundleIdentifier == provider }
                    status = manager?.connection.status ?? .invalid
                } catch { message = error.localizedDescription }
            }
            .onReceive(NotificationCenter.default.publisher(for: .NEVPNStatusDidChange)) { _ in
                status = manager?.connection.status ?? .invalid
            }
            .fileImporter(isPresented: $importing, allowedContentTypes: [.data]) { result in
                profile = ""
                do {
                    let url = try result.get()
                    let scoped = url.startAccessingSecurityScopedResource()
                    defer { if scoped { url.stopAccessingSecurityScopedResource() } }
                    let file = try FileHandle(forReadingFrom: url)
                    defer { try? file.close() }
                    guard let bytes = try file.read(upToCount: 16385), bytes.count <= 16384,
                          let text = String(data: bytes, encoding: .utf8),
                          text.contains("[Interface]"), text.contains("[Peer]") else {
                        message = "Invalid BehnoVPN profile"; return
                    }
                    profile = text
                    message = ""
                } catch { message = error.localizedDescription }
            }
        }
    }

    @MainActor private func connect() async {
        defer { busy = false }
        do {
            let vpn = manager ?? NETunnelProviderManager()
            let proto = NETunnelProviderProtocol()
            proto.providerBundleIdentifier = provider
            proto.serverAddress = "BehnoVPN Bridge"
            vpn.protocolConfiguration = proto
            vpn.localizedDescription = "Behno-VPN"
            vpn.isEnabled = true
            try await vpn.saveToPreferences()
            try await vpn.loadFromPreferences()
            manager = vpn
            guard let session = vpn.connection as? NETunnelProviderSession else {
                message = "Tunnel extension unavailable"; return
            }
            message = ""
            try session.startTunnel(options: ["profile": profile as NSString])
            status = session.status
        } catch { message = error.localizedDescription }
    }
}
