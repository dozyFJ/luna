# LUNA Linux

Дистрибутив на базе Arch Linux, собранный через [archiso](https://wiki.archlinux.org/title/Archiso).

## Сборка

```sh
sudo pacman -S archiso
./build.sh            # ISO появится в ./out
```

## Структура

- `profiledef.sh` — имя, метка и версия ISO
- `packages.x86_64` — пакеты live-системы
- `airootfs/` — файлы, которые попадут в корень системы (os-release, motd, hostname)
- `efiboot/`, `grub/`, `syslinux/` — загрузчики
