#!/usr/bin/env bash
# A test disk shaped like a Windows PC, for trying luna-installer in a UEFI VM (no root needed):
#   1 GiB EFI partition (with an EFI/Microsoft folder), 24 GiB "Windows" data partition,
#   the rest (~39 GiB) left free for LUNA.
#   tools/make-test-disk.sh [path]      default: vmtest/disk.img (sparse, 64 GiB)
set -euo pipefail
cd "$(dirname "$0")/.."
img=${1:-vmtest/disk.img}
mkdir -p "$(dirname "$img")"
rm -f "$img"; truncate -s 64G "$img"
sfdisk -q "$img" <<'EOF'
label: gpt
size=1GiB, type=C12A7328-F81F-11D2-BA4B-00A0C93EC93B, name="EFI system partition"
size=16MiB, type=E3C9E316-0B5C-4DB8-817D-F92DF00215AE, name="Microsoft reserved partition"
size=24GiB, type=EBD0A0A2-B9E5-4433-87C0-68B6B72699C7, name="Basic data partition"
EOF
start=$(sfdisk -d "$img" | grep -m1 'start=' | sed -E 's/.*start= *([0-9]+).*/\1/')
esp=$(mktemp); trap 'rm -f "$esp"' EXIT
truncate -s 1G "$esp"; mkfs.fat -F 32 -n SYSTEM "$esp" >/dev/null
mmd -i "$esp" ::/EFI ::/EFI/Microsoft ::/EFI/Microsoft/Boot
dd if="$esp" of="$img" bs=512 seek="$start" conv=notrunc,sparse status=none
sfdisk -F "$img" | head -3
echo "test disk: $img"
