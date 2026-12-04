# Start the LUNA desktop on tty1. If Hyprland fails you stay in this shell.
if [ -z "$WAYLAND_DISPLAY" ] && [ "$(tty)" = /dev/tty1 ]; then
    luna perf init >/dev/null 2>&1
    luna theme apply --no-reload >/dev/null 2>&1
    start-hyprland || Hyprland
    echo
    echo "Hyprland exited. Log: ~/.local/share/hyprland/ or 'journalctl --user -b'"
fi
