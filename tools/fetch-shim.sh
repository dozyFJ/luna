#!/bin/bash
# Fetch Fedora's Microsoft-signed shim (same source and checksum as the AUR shim-signed package)
# and unpack shimx64.efi + mmx64.efi into secureboot/shim/.
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
ver=16.1-7
url="https://kojipkgs.fedoraproject.org/packages/shim/${ver%-*}/${ver#*-}/x86_64/shim-x64-${ver}.x86_64.rpm"
sha512=642f7bd66f9d420fed5d5686d968a2065af445b4e7ba3d27a0a4f5852aefadd1835c485968e7bdc7cea5f377095bd3efcc8636837e3059a19cfab1c777e218f0
out="$here/secureboot/shim"

if [ -s "$out/shimx64.efi" ] && [ -s "$out/mmx64.efi" ] && [ "$(cat "$out/VERSION" 2>/dev/null)" = "$ver" ]; then
    exit 0
fi
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
echo "==> Downloading shim $ver"
curl -fL --retry 3 -o "$tmp/shim.rpm" "$url"
echo "$sha512  $tmp/shim.rpm" | sha512sum -c --quiet
mkdir -p "$tmp/x"
bsdtar -xf "$tmp/shim.rpm" -C "$tmp/x"
src="$tmp/x/usr/lib/efi/shim/$ver/EFI/fedora"
install -Dm644 "$src/shimx64.efi" "$out/shimx64.efi"
install -Dm644 "$src/mmx64.efi" "$out/mmx64.efi"
echo "$ver" > "$out/VERSION"
echo "==> shim $ver ready in $out"
