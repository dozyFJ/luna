# Sourced by build.sh into a copy of mkarchiso, right before it runs _build.
# Secure Boot chain of the ISO: BOOTX64.EFI = shim (signed by Microsoft) -> grubx64.efi = systemd-boot
# -> kernel, the last two signed with the LUNA media key (LUNA_SB_KEY / LUNA_SB_CRT). The firmware trusts
# shim; shim trusts the LUNA key once it is enrolled in MOK (tools/windows/luna-secureboot.ps1 or MokManager).

eval "$(declare -f _copy_boot_out_of_pacstrap_dir | sed '1s/^_copy_boot_out_of_pacstrap_dir/_luna_orig_copy_boot/')"
_copy_boot_out_of_pacstrap_dir() {
    _luna_orig_copy_boot
    local k
    for k in "${boot_dir}/vmlinuz-"*; do
        _msg_info "Secure Boot: signing ${k##*/}"
        sbsign --key "$LUNA_SB_KEY" --cert "$LUNA_SB_CRT" --output "$k" "$k" >/dev/null
    done
}

eval "$(declare -f _make_common_bootmode_uefi.systemd-boot_copy_files \
        | sed '1s/^_make_common_bootmode_uefi.systemd-boot_copy_files/_luna_orig_sdboot_copy/')"
_make_common_bootmode_uefi.systemd-boot_copy_files() {
    _luna_orig_sdboot_copy "$@"
    # mkarchiso passes "x64" (the loader is then EFI/BOOT/BOOTx64.EFI; FAT ignores case, so keep its name)
    [[ "${1,,}" == x64 ]] || return 0
    _msg_info "Secure Boot: shim -> systemd-boot (signed) on the EFI partition"
    sbsign --key "$LUNA_SB_KEY" --cert "$LUNA_SB_CRT" --output "${isofs_dir}/EFI/BOOT/grubx64.efi" \
        "${pacstrap_dir}/usr/lib/systemd/boot/efi/systemd-bootx64.efi" >/dev/null
    install -m 0644 -- "$LUNA_SHIM_DIR/shimx64.efi" "${isofs_dir}/EFI/BOOT/BOOT$1.EFI"
    install -m 0644 -- "$LUNA_SHIM_DIR/mmx64.efi" "${isofs_dir}/EFI/BOOT/mmx64.efi"
    # for "Enroll key from disk" in MokManager
    install -m 0644 -- "$LUNA_SB_CER" "${isofs_dir}/EFI/BOOT/LUNA.cer"
}
