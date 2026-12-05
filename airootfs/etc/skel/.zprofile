# Start the LUNA desktop on tty1. If Hyprland fails you stay in this shell.
if [ -z "$WAYLAND_DISPLAY" ] && [ "$(tty)" = /dev/tty1 ]; then
    luna perf init >/dev/null 2>&1
    luna theme apply --no-reload >/dev/null 2>&1

    # wait (max 5 s) until the boot splash has let go of the GPU
    for _ in {1..50}; do pgrep -x plymouthd >/dev/null || break; sleep 0.1; done

    # Hyprland needs our VT in front (else: "CBackend::create() failed").
    # A session that ends within 30 s was a failed start, not a logout: retry.
    for try in 1 2 3; do
        for _ in {1..300}; do [ "$(cat /sys/class/tty/tty0/active 2>/dev/null)" = tty1 ] && break; sleep 0.1; done
        t0=$SECONDS
        if command -v start-hyprland >/dev/null; then start-hyprland; else Hyprland; fi
        (( SECONDS - t0 > 30 )) && break
        sleep 1
    done
    echo
    echo "Hyprland exited. Log: /run/user/$UID/hypr/*/hyprland.log"
fi
