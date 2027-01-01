import NetworkExtension
import WireGuardKit

final class PacketTunnelProvider: NEPacketTunnelProvider {
    private lazy var adapter = WireGuardAdapter(with: self) { _, _ in }

    // Only the single-peer profile emitted by behno_vpn_bridge.wireguard.client_conf.
    private func parse(_ text: String) -> TunnelConfiguration? {
        var fields = [String: String]()
        var section = ""
        for raw in text.split(whereSeparator: { $0.isNewline }) {
            let line = raw.trimmingCharacters(in: .whitespaces)
            if line.isEmpty || line.hasPrefix("#") { continue }
            if line == "[Interface]" && section.isEmpty { section = "i"; continue }
            if line == "[Peer]" && section == "i" { section = "p"; continue }
            let pair = line.split(separator: "=", maxSplits: 1).map { $0.trimmingCharacters(in: .whitespaces) }
            guard pair.count == 2, !pair[1].isEmpty else { return nil }
            let key = section + pair[0]
            guard fields.updateValue(pair[1], forKey: key) == nil else { return nil }
        }
        guard let secret = PrivateKey(base64Key: fields["iPrivateKey"] ?? ""),
              let address = IPAddressRange(from: fields["iAddress"] ?? ""),
              let dns = DNSServer(from: fields["iDNS"] ?? ""),
              let mtu = UInt16(fields["iMTU"] ?? ""), mtu >= 1280,
              let key = PublicKey(base64Key: fields["pPublicKey"] ?? ""),
              let endpoint = Endpoint(from: fields["pEndpoint"] ?? ""),
              fields["pAllowedIPs"] == "0.0.0.0/0, ::/0",
              let interval = UInt16(fields["pPersistentKeepalive"] ?? "0"),
              fields.count == (fields["pPersistentKeepalive"] == nil ? 7 : 8)
        else { return nil }
        var local = InterfaceConfiguration(privateKey: secret)
        local.addresses = [address]
        local.dns = [dns]
        local.mtu = mtu
        var peer = PeerConfiguration(publicKey: key)
        peer.endpoint = endpoint
        peer.allowedIPs = ["0.0.0.0/0", "::/0"].compactMap { IPAddressRange(from: $0) }
        peer.persistentKeepAlive = interval
        return TunnelConfiguration(name: "BehnoVPN", interface: local, peers: [peer])
    }

    override func startTunnel(options: [String: NSObject]?, completionHandler: @escaping (Error?) -> Void) {
        guard let text = options?["profile"] as? String, let config = parse(text) else {
            completionHandler(NSError(domain: "BehnoVPN", code: 1,
                userInfo: [NSLocalizedDescriptionKey: "Open BehnoVPN and import a BehnoVPN wg-conf file."]))
            return
        }
        adapter.start(tunnelConfiguration: config) { error in completionHandler(error) }
    }

    override func stopTunnel(with reason: NEProviderStopReason, completionHandler: @escaping () -> Void) {
        adapter.stop { _ in completionHandler() }
    }
}
