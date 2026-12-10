# Luna Arch Mobile

Luna on a phone: Arch Linux ARM userspace + the mainline kernel for the Xiaomi Mi 9T Pro / Redmi K20 Pro
(`raphael`, SM8150), with the Luna look. First target device: raphael.

Status: **scaffold, not yet tested on hardware.**

## Pieces

| File | What it does |
|---|---|
| `packages.txt` | packages installed into the rootfs |
| `build-rootfs.sh` | Arch Linux ARM base tarball -> customised rootfs (`out/luna-arch-mobile-rootfs.tar.gz`) |
| `build-boot.sh` | kernel + DTB from the postmarketOS kernel package (kernel only, no postmarketOS userspace) -> `out/boot-raphael.img` |
| `.github/workflows/arch-mobile.yml` | builds both on GitHub Actions (x86 runner + qemu-user) |

## Trying it (needs an unlocked bootloader)

```sh
fastboot boot boot-raphael.img        # RAM only, nothing is written
```

The rootfs is expected on the `userdata` partition (`root=PARTLABEL=userdata`), which erases Android there.
Firmware (modem, Wi-Fi, GPU) is not redistributable: copy it from your own phone into `/lib/firmware`.
