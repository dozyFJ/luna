#!/usr/bin/env bash
# Boot the image in QEMU (aarch64 virt + UEFI) and wait for a login prompt on the serial console.
set -uo pipefail
cd "$(dirname "$0")"
img=out/luna-arch-mobile.img; log=work/boot.log
: > "$log"
qemu-system-aarch64 -M virt -cpu cortex-a72 -m 2048 -smp 2 -nographic \
  -bios /usr/share/qemu-efi-aarch64/QEMU_EFI.fd \
  -drive file="$img",format=raw,if=virtio \
  -netdev user,id=n -device virtio-net-pci,netdev=n \
  -serial file:"$log" -monitor none -display none &
pid=$!
for i in $(seq 1 ${QEMU_WAIT:-80}); do
  sleep 6
  grep -q 'login:' "$log" && { echo "BOOT OK after ~$((i*6))s"; kill $pid; tail -25 "$log"; exit 0; }
  kill -0 $pid 2>/dev/null || break
done
kill $pid 2>/dev/null
echo "BOOT FAILED (no login prompt)"; tail -60 "$log"; exit 1
