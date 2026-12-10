#!/usr/bin/env bash
# Build boot.img for raphael: kernel + DTB from the postmarketOS kernel package, our own initramfs.
# Needs: curl, python3, mkbootimg, bsdtar (libarchive-tools), zstd, gzip.
set -euo pipefail
cd "$(dirname "$0")"
dev=${1:-xiaomi-raphael}
base=
for c in master edge main v25.12; do
  if curl -fsIL "https://mirror.postmarketos.org/postmarketos/$c/aarch64/APKINDEX.tar.gz" >/dev/null; then
    base=https://mirror.postmarketos.org/postmarketos/$c/aarch64; break
  fi
done
[[ -n $base ]] || { echo "no postmarketOS mirror layout matched" >&2; exit 1; }
echo "mirror: $base"
w=$PWD/work/boot; out=$PWD/out
rm -rf "$w"; mkdir -p "$w" "$out"; cd "$w"

curl -fL -o APKINDEX.tar.gz "$base/APKINDEX.tar.gz"
bsdtar -xzf APKINDEX.tar.gz APKINDEX
apk_of() { python3 - "$1" <<'PY'
import sys
want=sys.argv[1]
for blk in open('APKINDEX',encoding='utf-8',errors='replace').read().split('\n\n'):
    d={}
    for l in blk.splitlines():
        if len(l)>2 and l[1]==':': d[l[0]]=l[2:]
    if d.get('P')==want:
        print(f"{want}-{d['V']}.apk"); break
PY
}
for pkg in "linux-$dev" "device-$dev"; do
  f=$(apk_of "$pkg"); [[ -n $f ]] || { echo "package $pkg not found in postmarketOS index" >&2; exit 1; }
  curl -fL -o "$pkg.apk" "$base/$f"; mkdir -p "$pkg"; bsdtar -xf "$pkg.apk" -C "$pkg" 2>/dev/null || true
done

kdir=linux-$dev
kernel=$(ls "$kdir"/boot/vmlinuz* | head -1)
dtb=$(find "$kdir" -name 'sm8150*raphael*.dtb' | head -1)
ver=$(ls "$kdir/lib/modules" | head -1)
echo "kernel=$kernel dtb=$dtb version=$ver"

# deviceinfo carries the boot image layout (offsets, page size, header version)
di=$(find "device-$dev" -name deviceinfo | head -1)
get() { grep -E "^deviceinfo_$1=" "$di" | head -1 | cut -d= -f2- | tr -d '"'; }
echo "--- deviceinfo ---"; grep -E 'offset|pagesize|header|cmdline|dtb|base' "$di" || true

# initramfs is produced from the rootfs (mkinitcpio) in CI; allow passing one in
initrd=${INITRAMFS:-$out/initramfs-luna.img}
[[ -f $initrd ]] || { echo "no initramfs at $initrd (set INITRAMFS=)" >&2; exit 2; }

# DTB is appended to the kernel (classic Qualcomm layout) unless header v2 dtb is declared
gzip -9 -c "$kernel" > Image.gz 2>/dev/null || cp "$kernel" Image.gz
cat Image.gz "$dtb" > Image.gz-dtb
mkbootimg --kernel Image.gz-dtb --ramdisk "$initrd" \
  --base "$(get flash_offset_base || echo 0x00000000)" \
  --kernel_offset "$(get flash_offset_kernel || echo 0x00008000)" \
  --ramdisk_offset "$(get flash_offset_ramdisk || echo 0x01000000)" \
  --tags_offset "$(get flash_offset_tags || echo 0x00000100)" \
  --pagesize "$(get flash_pagesize || echo 4096)" \
  --cmdline "root=PARTLABEL=userdata rw console=tty0 loglevel=7 $(get kernel_cmdline || true)" \
  -o "$out/boot-$dev.img"
cp -r "$kdir/lib/modules" "$out/modules" 2>/dev/null || true
ls -lh "$out"
