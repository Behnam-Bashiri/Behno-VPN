#!/bin/sh
set -eu
cd "$(dirname "$0")"
repo=vendor/wireguard-apple
rev=2fec12a6e1f6e3460b6ee483aa00ad29cddadab1
if [ ! -d "$repo/.git" ]; then
    git clone https://github.com/WireGuard/wireguard-apple.git "$repo"
fi
git -C "$repo" checkout --detach "$rev"
# The pinned manifest uses macOS 12 and iOS 15 platform constants added in SwiftPM 5.5.
sed '1s/swift-tools-version:5.3/swift-tools-version:5.5/' "$repo/Package.swift" > "$repo/Package.swift.new"
mv "$repo/Package.swift.new" "$repo/Package.swift"
header=Sources/WireGuardKitC/WireGuardKitC.h
{ echo '#include <sys/types.h>'; git -C "$repo" show "$rev:$header"; } > "$repo/$header"
mkdir -p Generated
xcodegen generate
