#!/usr/bin/env bash
# Build the LUNA ISO into ./out
#   ./build.sh                 fast dev build (zstd)
#   LUNA_RELEASE=1 ./build.sh  release build (xz, smaller, slower)
#
# LUNA's own files go into the ISO as the luna-core package (so they can be updated from
# GitHub later), not as loose airootfs files: the package is built into ./repo first, and
# mkarchiso runs on a copy of this profile without those files.
set -euo pipefail
cd "$(dirname "$0")"
here=$PWD

# also works as root (wsl -u root): makepkg then runs as the folder's owner, sudo is skipped
SUDO=sudo
as_owner() { "$@"; }
if [[ $EUID == 0 ]]; then
    SUDO=
    owner=$(stat -c %U .)
    as_owner() { runuser -u "$owner" -- "$@"; }
fi
as_owner tools/build-repo.sh
# Secure Boot: Microsoft-signed shim + the LUNA media key (see tools/mkarchiso-secureboot.sh)
as_owner tools/fetch-shim.sh
as_owner tools/make-sb-key.sh
for t in sbsign sbverify; do
    command -v $t >/dev/null || { echo "build.sh: $t missing (pacman -S sbsigntools)" >&2; exit 1; }
done

prof=$(mktemp -d /tmp/luna-profile.XXXXXX)
trap 'rm -rf "$prof"' EXIT
cp -a airootfs efiboot grub syslinux bootstrap_packages packages.x86_64 packages.aarch64 "$prof"/
find "$prof/airootfs" -name __pycache__ -prune -exec rm -rf {} +

# drop the files luna-core owns
(
    cd "$prof/airootfs"; shopt -s nullglob
    while IFS= read -r p; do
        [[ -z $p || $p == \#* ]] && continue
        for f in $p; do rm -rf -- "$f"; done
    done < "$here/pkg/luna-core/files.txt"
)
# ...and their file_permissions entries (mkarchiso stops on paths whose folder is gone)
while IFS= read -r line; do
    if [[ $line =~ \[\"(/[^\"]+)\"\]= ]] && [[ ! -e $prof/airootfs${BASH_REMATCH[1]} ]]; then continue; fi
    printf '%s\n' "$line"
done < profiledef.sh > "$prof/profiledef.sh"

# the installed system gets LUNA updates from GitHub Releases ...
{ cat pacman.conf; cat <<'EOF'

# LUNA's own packages (luna-core), published as GitHub releases
[luna]
SigLevel = Optional TrustAll
Server = https://github.com/dozyFJ/luna/releases/latest/download
EOF
} > "$prof/airootfs/etc/pacman.conf"
# ... while the build takes luna-core from ./repo
{ cat pacman.conf; printf '\n[luna]\nSigLevel = Optional TrustAll\nServer = file://%s/repo\n' "$here"; } > "$prof/pacman.conf"

# shim + MokManager + media certificate for the installer (it sets up Secure Boot on the disk)
install -Dm644 -t "$prof/airootfs/usr/lib/luna/secureboot" secureboot/shim/shimx64.efi secureboot/shim/mmx64.efi
install -Dm644 secureboot/keys/luna-iso.cer "$prof/airootfs/usr/lib/luna/secureboot/luna-media.cer"

# mkarchiso with the Secure Boot steps (signed kernel and systemd-boot, shim as BOOTX64.EFI)
mk="$prof.mkarchiso"
sed '/^_build$/i source "$LUNA_SB_HOOK"' "$(command -v mkarchiso)" > "$mk"
grep -q 'LUNA_SB_HOOK' "$mk" || { echo "build.sh: cannot hook mkarchiso" >&2; exit 1; }
trap 'rm -rf "$prof" "$mk"' EXIT

$SUDO rm -rf work
$SUDO env LUNA_RELEASE="${LUNA_RELEASE:-0}" LUNA_SB_HOOK="$here/tools/mkarchiso-secureboot.sh" \
    LUNA_SB_KEY="$here/secureboot/keys/luna-iso.key" LUNA_SB_CRT="$here/secureboot/keys/luna-iso.crt" \
    LUNA_SB_CER="$here/secureboot/keys/luna-iso.cer" LUNA_SHIM_DIR="$here/secureboot/shim" \
    bash "$mk" -v -w work -o out "$prof"
# check the chain on the finished ISO's EFI partition
iso=$(ls -t out/*.iso | head -n1)
tools/check-secureboot.sh "$iso"
$SUDO chown -R "$(stat -c %u:%g .)" out
ls -lh out
