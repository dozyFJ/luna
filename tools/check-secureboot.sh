#!/bin/bash
# Check the Secure Boot chain of a LUNA ISO:  ./tools/check-secureboot.sh out/luna-*.iso
#   BOOTX64.EFI = shim signed by Microsoft, grubx64.efi + kernel signed with the LUNA media key
set -uo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
iso="$1"; crt="${2:-$here/secureboot/keys/luna-iso.crt}"
t="$(mktemp -d)"; trap 'rm -rf "$t"' EXIT
xorriso -osirrox on -indev "$iso" -extract /EFI/BOOT "$t/boot" -extract /luna/boot/x86_64 "$t/k" >/dev/null 2>&1 \
    || { echo "check-secureboot: cannot read $iso" >&2; exit 1; }
chmod -R u+w "$t"
ok=0
check() { # name result
    if [ "$2" = 0 ]; then echo "  ok    $1"; else echo "  FAIL  $1"; ok=1; fi
}
sbverify --list "$(ls "$t/boot/"[Bb][Oo][Oo][Tt][Xx]64.[Ee][Ff][Ii] 2>/dev/null | head -n1)" 2>/dev/null | grep -q 'Microsoft Corporation UEFI CA 2011'; check "BOOTX64.EFI = shim (Microsoft UEFI CA)" $?
[ -s "$t/boot/mmx64.efi" ]; check "mmx64.efi (MokManager)" $?
sbverify --cert "$crt" "$t/boot/grubx64.efi" >/dev/null 2>&1; check "grubx64.efi = systemd-boot, LUNA key" $?
for k in "$t/k/"vmlinuz-*; do
    sbverify --cert "$crt" "$k" >/dev/null 2>&1; check "${k##*/}, LUNA key" $?
done
cmp -s "$t/boot/LUNA.cer" "${crt%.crt}.cer"; check "LUNA.cer" $?
[ $ok = 0 ] && echo "Secure Boot chain: OK" || { echo "Secure Boot chain: BROKEN" >&2; exit 1; }
