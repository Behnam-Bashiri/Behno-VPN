#!/bin/sh
set -eu
cd "$(dirname "$0")"
repo=vendor/wireguard-apple
rev=2fec12a6e1f6e3460b6ee483aa00ad29cddadab1
if [ ! -d "$repo/.git" ]; then
    git clone https://github.com/WireGuard/wireguard-apple.git "$repo"
fi
git -C "$repo" checkout --detach "$rev"
mkdir -p Generated
xcodegen generate
