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
    @AppStorage("server") private var server = ""
    @State private var phone = ""
    @State private var password = ""
    @State private var profile = ""
    @State private var importing = false
    @State private var busy = true
    @State private var message = ""
    private let provider = Bundle.main.bundleIdentifier! + ".Tunnel"
    private var idle: Bool { status == .invalid || status == .disconnected }

    var body: some View {
        NavigationStack {
            Form {
                Section("Behno-VPN account") {
                    TextField("Server IP or domain", text: $server)
                        .textInputAutocapitalization(.never).autocorrectionDisabled().keyboardType(.URL)
                    TextField("Phone number", text: $phone).keyboardType(.phonePad).textContentType(.telephoneNumber)
                    SecureField("Password", text: $password).textContentType(.password)
                    Button("Sign in and load WireGuard") {
                        busy = true
                        Task { await login() }
                    }.disabled(!idle || phone.isEmpty || password.isEmpty || server.isEmpty)
                }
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
                Text("Sign in or import a profile after reopening the app. Your password is not saved.")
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

    @MainActor private func login() async {
        defer { busy = false }
        profile = ""
        message = ""
        let address = server.trimmingCharacters(in: .whitespacesAndNewlines)
        guard address.range(of: #"^[a-zA-Z0-9.-]{1,253}$"#, options: .regularExpression) != nil,
              let url = URL(string: "https://\(address):8443/api/mobile/login") else {
            message = "Enter an IP address or domain only."
            return
        }
        do {
            var request = URLRequest(url: url, timeoutInterval: 20)
            request.httpMethod = "POST"
            request.setValue("application/json", forHTTPHeaderField: "Content-Type")
            request.httpBody = try JSONEncoder().encode(["phone": phone, "password": password, "protocol": "wireguard"])
            password = ""
            let session = URLSession(configuration: .ephemeral, delegate: NoRedirect(), delegateQueue: nil)
            defer { session.invalidateAndCancel() }
            let (bytes, response) = try await session.data(for: request)
            let code = (response as? HTTPURLResponse)?.statusCode
            guard code == 200 else {
                message = code == 429 ? "Try again later." : "Check your phone number, password and account status."
                return
            }
            struct Login: Decodable { let profiles: [String: String] }
            guard let text = try JSONDecoder().decode(Login.self, from: bytes).profiles["wireguard"],
                  text.contains("[Interface]"), text.contains("[Peer]") else {
                message = "WireGuard is not ready for this account."
                return
            }
            profile = text
        } catch { message = error.localizedDescription }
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

private final class NoRedirect: NSObject, URLSessionTaskDelegate {
    func urlSession(_ session: URLSession, task: URLSessionTask,
                    willPerformHTTPRedirection response: HTTPURLResponse,
                    newRequest request: URLRequest,
                    completionHandler: @escaping (URLRequest?) -> Void) {
        completionHandler(nil)
    }
}
