#!/usr/bin/env bash
# Turn work/rootfs into a bootable GPT disk image (EFI + ext4). Runs on x86_64 as root.
# Needs: parted dosfstools e2fsprogs qemu-user-static (grub comes from the rootfs)
set -euo pipefail
cd "$(dirname "$0")"
here=$PWD; root=$here/work/rootfs; out=$here/out; img=$out/luna-arch-mobile.img
mnt=$here/work/mnt
mkdir -p "$out" "$mnt"
rm -f "$img"; truncate -s "${IMG_SIZE:-7G}" "$img"
parted -s "$img" mklabel gpt mkpart ESP fat32 1MiB 513MiB set 1 esp on mkpart root ext4 513MiB 100%
loop=$(losetup --find --show --partscan "$img")
cleanup() { umount -R "$mnt" 2>/dev/null || true; losetup -d "$loop" 2>/dev/null || true; }
trap cleanup EXIT
mkfs.vfat -F32 -n LUNAEFI "${loop}p1" >/dev/null
mkfs.ext4 -q -L luna-root "${loop}p2"
mount "${loop}p2" "$mnt"; mkdir -p "$mnt/boot/efi"; mount "${loop}p1" "$mnt/boot/efi"

cp -a "$root"/. "$mnt"/
ru=$(blkid -s UUID -o value "${loop}p2"); eu=$(blkid -s UUID -o value "${loop}p1")
printf 'UUID=%s / ext4 defaults 0 1\nUUID=%s /boot/efi vfat defaults 0 2\n' "$ru" "$eu" > "$mnt/etc/fstab"

# grub-install runs inside the aarch64 chroot (qemu-user) so no arm64 grub is needed on the host
cp /usr/bin/qemu-aarch64-static "$mnt/usr/bin/" 2>/dev/null || cp /usr/bin/qemu-aarch64 "$mnt/usr/bin/"
for m in proc sys dev; do mount --bind "/$m" "$mnt/$m"; done
chroot "$mnt" grub-install --target=arm64-efi --efi-directory=/boot/efi --boot-directory=/boot \
  --removable --no-nvram --modules="part_gpt ext2 fat"
for m in dev sys proc; do umount "$mnt/$m"; done
rm -f "$mnt/usr/bin/qemu-aarch64"*
mkdir -p "$mnt/boot/grub"
cat > "$mnt/boot/grub/grub.cfg" <<CFG
set timeout=2
menuentry "Luna Arch Mobile" {
    search --no-floppy --fs-uuid --set=root $ru
    linux /boot/Image root=UUID=$ru rw console=ttyAMA0,115200 console=tty0 loglevel=4
    initrd /boot/initramfs-linux.img
}
CFG
ls -lh "$mnt/boot" "$mnt/boot/efi/EFI/BOOT"
df -h "$mnt" | tail -1
sync
cleanup; trap - EXIT
ls -lh "$img"
