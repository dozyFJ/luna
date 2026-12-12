#!/usr/bin/env bash
# shellcheck disable=SC2034

iso_name="luna"
iso_label="LUNA_$(date --date="@${SOURCE_DATE_EPOCH:-$(date +%s)}" +%Y%m)"
iso_publisher="LUNA Linux"
iso_application="LUNA Linux Live"
iso_version="$(date --date="@${SOURCE_DATE_EPOCH:-$(date +%s)}" +%Y.%m.%d)"
install_dir="luna"
bootmodes=('bios.syslinux'
           'uefi.systemd-boot')
pacman_conf="pacman.conf"
airootfs_image_type="squashfs"
if [[ "${LUNA_RELEASE:-0}" == 1 ]]; then
  airootfs_image_tool_options=('-comp' 'xz' '-Xbcj' 'x86,arm64' '-b' '1M' '-Xdict-size' '1M')
else
  # fast dev builds
  airootfs_image_tool_options=('-comp' 'zstd' '-Xcompression-level' '6' '-b' '1M')
fi
bootstrap_tarball_compression=('zstd' '-c' '-T0' '--auto-threads=logical' '--long' '-19')
kernel_params_x86_64="quiet splash loglevel=3 rd.udev.log_level=3 systemd.show_status=auto nowatchdog"
kernel_params_aarch64="clk_ignore_unused pd_ignore_unused arm64.nopauth"
file_permissions=(
  ["/etc/shadow"]="0:0:400"
  ["/root"]="0:0:750"
  ["/root/.automated_script.sh"]="0:0:755"
  ["/root/.gnupg"]="0:0:700"
  ["/usr/local/bin/choose-mirror"]="0:0:755"
  ["/usr/local/bin/Installation_guide"]="0:0:755"
  ["/usr/local/bin/livecd-sound"]="0:0:755"
  ["/usr/local/bin/luna"]="0:0:755"
  ["/usr/local/bin/luna-live-user"]="0:0:755"
  ["/usr/local/bin/luna-shell"]="0:0:755"
  ["/usr/local/bin/luna-kitty"]="0:0:755"
  ["/usr/local/lib/luna/luna-drivers"]="0:0:755"
  ["/usr/local/lib/luna/luna-get"]="0:0:755"
  ["/usr/local/bin/luna-compat"]="0:0:755"
  ["/usr/local/bin/luna-app"]="0:0:755"
  ["/usr/local/bin/luna-desktop"]="0:0:755"
  ["/usr/local/bin/luna-android"]="0:0:755"
  ["/usr/local/lib/luna/luna-sun"]="0:0:755"
  ["/usr/local/lib/luna/luna-boottime"]="0:0:755"
  ["/usr/local/bin/luna-clean"]="0:0:755"
  ["/usr/local/lib/luna/luna-clean-root"]="0:0:755"
  ["/usr/local/bin/luna-settings"]="0:0:755"
  ["/usr/local/bin/luna-files"]="0:0:755"
  ["/usr/local/bin/luna-setup"]="0:0:755"
  ["/usr/local/bin/luna-greeter"]="0:0:755"
  ["/usr/local/bin/luna-session"]="0:0:755"
  ["/usr/local/lib/luna/luna-setup-apply"]="0:0:755"
  ["/usr/local/lib/luna/greetd-start"]="0:0:755"
  ["/etc/sudoers.d"]="0:0:750"
  ["/etc/sudoers.d/luna-live"]="0:0:440"
  ["/etc/sudoers.d/10-wheel"]="0:0:440"
)
