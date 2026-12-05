# Start the LUNA desktop on tty1. If Hyprland fails you stay in this shell.
if [ -z "$WAYLAND_DISPLAY" ] && [ "$(tty)" = /dev/tty1 ]; then
    luna perf init >/dev/null 2>&1
    luna theme apply --no-reload >/dev/null 2>&1

    # wait (max 5 s) until the boot splash has let go of the GPU
    for _ in {1..50}; do pgrep -x plymouthd >/dev/null || break; sleep 0.1; done

    # a session that dies within a few seconds means the GPU was not ready: retry
    for try in 1 2 3; do
        t0=$SECONDS
        start-hyprland || Hyprland
        (( SECONDS - t0 > 5 )) && break
        sleep 1
    done
    echo
    echo "Hyprland exited. Log: /run/user/$UID/hypr/*/hyprland.log"
fi
