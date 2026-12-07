#!/bin/bash
# LUNA media key: signs systemd-boot and the kernel on the ISO (Secure Boot via shim).
# The private key stays in secureboot/keys/ (not in git) — back it up: a new key means
# every computer has to enroll it again before it boots newer ISOs.
set -euo pipefail
d="$(cd "$(dirname "$0")/.." && pwd)/secureboot/keys"
[ -s "$d/luna-iso.key" ] && [ -s "$d/luna-iso.crt" ] && [ -s "$d/luna-iso.cer" ] && exit 0
install -d -m 0700 "$d"
umask 077
openssl req -new -x509 -newkey rsa:2048 -nodes -sha256 -days 36500 \
    -subj "/CN=LUNA Linux media Secure Boot key/" \
    -keyout "$d/luna-iso.key" -out "$d/luna-iso.crt" 2>/dev/null
openssl x509 -in "$d/luna-iso.crt" -outform DER -out "$d/luna-iso.cer"
chmod 644 "$d/luna-iso.crt" "$d/luna-iso.cer"
echo "==> new LUNA media key in $d (back up luna-iso.key)"
