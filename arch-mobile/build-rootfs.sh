#!/usr/bin/env bash
# Build the Luna Arch Mobile rootfs on an x86_64 host (root, qemu-user-static + binfmt, bsdtar).
set -euo pipefail
cd "$(dirname "$0")"
here=$PWD; root=$here/work/rootfs; out=$here/out
mkdir -p "$here/work" "$out"

tarball=$here/work/ArchLinuxARM-aarch64-latest.tar.gz
[[ -f $tarball ]] || curl -fL -o "$tarball" http://os.archlinuxarm.org/os/ArchLinuxARM-aarch64-latest.tar.gz

rm -rf "$root"; mkdir -p "$root"
bsdtar -xpf "$tarball" -C "$root"
cp /usr/bin/qemu-aarch64-static "$root/usr/bin/" 2>/dev/null || cp /usr/bin/qemu-aarch64 "$root/usr/bin/"

mount --bind "$root" "$root"
for m in proc sys dev dev/pts; do mount --bind "/$m" "$root/$m"; done
trap 'umount -R "$root" 2>/dev/null || true' EXIT
rm -f "$root/etc/resolv.conf"; printf "nameserver 1.1.1.1\nnameserver 8.8.8.8\n" > "$root/etc/resolv.conf"

pk=$(grep -vE '^\s*(#|$)' packages.txt | tr '\n' ' ')
chroot "$root" /bin/bash -euxc "
  grep -q '^DisableSandbox' /etc/pacman.conf || sed -i '/^\[options\]/a DisableSandbox' /etc/pacman.conf
  pacman-key --init && pacman-key --populate archlinuxarm
  pacman -Syu --noconfirm --needed $pk
  echo luna-mobile > /etc/hostname
  systemctl enable NetworkManager sshd greetd bluetooth seatd
  id luna >/dev/null 2>&1 || useradd -m -G wheel,video,input,seat -s /bin/bash luna
  echo 'luna:luna' | chpasswd
  echo 'root:luna' | chpasswd
  # phone/VM friendly: no hardware autodetect (the build host is not the target)
  mkdir -p /etc/mkinitcpio.conf.d
  printf 'MODULES=(virtio_blk virtio_pci virtio_net ext4 vfat)\nHOOKS=(base udev modconf block filesystems keyboard fsck)\n' > /etc/mkinitcpio.conf.d/luna.conf
  mkinitcpio -P
  # the phone only needs Qualcomm firmware
  for f in amd amdgpu nvidia radeon intel mediatek realtek broadcom atheros cirrus ti other; do pacman -Rdd --noconfirm linux-firmware-\$f || true; done
  echo '%wheel ALL=(ALL:ALL) ALL' > /etc/sudoers.d/wheel
  pacman -Scc --noconfirm
"

# Luna look shared with the PC edition: copy the same overlay files that are safe on a phone
cp -a ../airootfs/etc/os-release "$root/etc/os-release" 2>/dev/null || true
sed -i 's/^NAME=.*/NAME="Luna Arch Mobile"/;s/^PRETTY_NAME=.*/PRETTY_NAME="Luna Arch Mobile"/' "$root/etc/os-release" || true
mkdir -p "$root/usr/share/backgrounds" && cp -a ../airootfs/usr/share/backgrounds/. "$root/usr/share/backgrounds/" 2>/dev/null || true

echo "=== dtbs in rootfs for raphael/sm8150 ==="; find "$root/boot" "$root/usr/lib/modules" -name "*raphael*" -o -name "sm8150*.dtb" 2>/dev/null | head -20; ls "$root/boot" | head -20; ls "$root/usr/lib/modules"
rm -f "$root/usr/bin/qemu-aarch64"*
chroot "$root" /bin/bash -c "gpgconf --homedir /etc/pacman.d/gnupg --kill all" 2>/dev/null || true
sleep 1
umount -R -l "$root"; trap - EXIT
bsdtar -czf "$out/luna-arch-mobile-rootfs.tar.gz" -C "$root" --xattrs .
ls -lh "$out"
