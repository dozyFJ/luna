-- ─────────────────────────────────────────────
--  LUNA · Hyprland (Lua config, Hyprland ≥ 0.57)
--  Material 3 · ocean accent · fast, light motion
--  Colours come from luna-colors.lua (written by `luna theme`)
-- ─────────────────────────────────────────────

local home = os.getenv("HOME")
local ok, c = pcall(dofile, home .. "/.config/hypr/luna-colors.lua")
if not ok then
    -- fallback: LUNA night
    c = { primary = "rgb(84D2E8)", outline_variant = "rgb(3F484B)",
          background = "rgb(0F1416)", shadow = "rgba(00000066)" }
end

local terminal = "kitty"
local launcher = "fuzzel"
local files    = "thunar"
local browser  = "firefox"

hl.monitor({ output = "", mode = "preferred", position = "auto", scale = 1 })

hl.env("XCURSOR_SIZE", "24")
hl.env("HYPRCURSOR_SIZE", "24")
hl.env("QT_QPA_PLATFORM", "wayland;xcb")
hl.env("GDK_BACKEND", "wayland,x11")
hl.env("XDG_CURRENT_DESKTOP", "Hyprland")
hl.env("XDG_SESSION_TYPE", "wayland")

hl.on("hyprland.start", function()
    hl.exec_cmd("awww-daemon")
    hl.exec_cmd("waybar")
    hl.exec_cmd("mako")
    hl.exec_cmd("hyprsunset")
    hl.exec_cmd("hypridle")
    hl.exec_cmd("systemctl --user start hyprpolkitagent")
    hl.exec_cmd("luna dock")
    hl.exec_cmd("luna drawer-daemon")
    hl.exec_cmd("luna theme-daemon")
    hl.exec_cmd("luna welcome")
end)

-- ── Look ─────────────────────────────────────
hl.config({
    general = {
        gaps_in  = 5,
        gaps_out = 12,
        border_size = 2,
        col = {
            active_border   = c.primary,
            inactive_border = c.outline_variant,
        },
        resize_on_border = true,
        layout = "dwindle",
    },

    decoration = {
        rounding = 16,
        rounding_power = 2,
        active_opacity = 1.0,
        inactive_opacity = 0.97,

        blur = {
            enabled = true,
            size = 6,
            passes = 2,          -- light: cheap on weak GPUs
            new_optimizations = true,
            ignore_opacity = true,
        },

        shadow = {
            enabled = true,
            range = 14,
            render_power = 3,
            color = c.shadow,
        },
    },

    animations = { enabled = true },

    dwindle = {
        preserve_split = true,
    },

    misc = {
        disable_hyprland_logo = true,
        disable_splash_rendering = true,
        force_default_wallpaper = 0,
        background_color = c.background,
    },

    input = {
        kb_layout  = "us,ru",
        kb_options = "grp:alt_shift_toggle",
        follow_mouse = 1,
        touchpad = { natural_scroll = true },
    },
})

-- ── Motion: Material 3 emphasized curves, short durations ──
-- speed is in deciseconds: 2.5 = 250 ms
hl.curve("emphasized",      { type = "bezier", points = { {0.2, 0.0},  {0.0, 1.0}  } })
hl.curve("emphasizedDecel", { type = "bezier", points = { {0.05, 0.7}, {0.1, 1.0}  } })
hl.curve("emphasizedAccel", { type = "bezier", points = { {0.3, 0.0},  {0.8, 0.15} } })
hl.curve("standard",        { type = "bezier", points = { {0.2, 0.0},  {0.0, 1.0}  } })

hl.animation({ leaf = "global",      enabled = true, speed = 3,   bezier = "standard" })
hl.animation({ leaf = "windowsIn",   enabled = true, speed = 2.5, bezier = "emphasizedDecel", style = "popin 90%" })
hl.animation({ leaf = "windowsOut",  enabled = true, speed = 1.5, bezier = "emphasizedAccel", style = "popin 90%" })
hl.animation({ leaf = "windowsMove", enabled = true, speed = 2.5, bezier = "emphasized" })
hl.animation({ leaf = "fade",        enabled = true, speed = 1.5, bezier = "standard" })
hl.animation({ leaf = "layersIn",    enabled = true, speed = 2.0, bezier = "emphasizedDecel", style = "popin 95%" })
hl.animation({ leaf = "layersOut",   enabled = true, speed = 1.2, bezier = "emphasizedAccel", style = "popin 95%" })
hl.animation({ leaf = "workspaces",  enabled = true, speed = 2.5, bezier = "emphasized",      style = "slide" })
hl.animation({ leaf = "border",      enabled = true, speed = 2.0, bezier = "standard" })

hl.gesture({ fingers = 3, direction = "horizontal", action = "workspace" })

-- blur behind the bar and launcher
hl.layer_rule({ name = "luna-blur-bar",      match = { namespace = "^waybar$" },        blur = true })
hl.layer_rule({ name = "luna-blur-launcher", match = { namespace = "^launcher$" },      blur = true })
hl.layer_rule({ name = "luna-blur-nwg",      match = { namespace = "^nwg-.*" },         blur = true })
hl.layer_rule({ name = "luna-blur-notify",   match = { namespace = "^notifications$" }, blur = true })

hl.window_rule({
    name  = "suppress-maximize-events",
    match = { class = ".*" },
    suppress_event = "maximize",
})
hl.window_rule({
    name  = "luna-float-dialogs",
    match = { class = "^(pavucontrol|org.pulseaudio.pavucontrol)$" },
    float = true,
})

-- ── Keys ─────────────────────────────────────
local mod = "SUPER"
local function key(k, d, o) hl.bind(k, d, o) end

for _, m in ipairs({ mod, "ALT" }) do      -- ALT: handy in a VM where Win goes to the host
    key(m .. " + Return", hl.dsp.exec_cmd(terminal))
    key(m .. " + D",      hl.dsp.exec_cmd("luna drawer"))     -- app drawer (grid)
    key(m .. " + T",      hl.dsp.exec_cmd("luna theme toggle"))
end

key(mod .. " + Space", hl.dsp.exec_cmd(launcher))           -- quick search (fuzzel)
key(mod .. " + E",     hl.dsp.exec_cmd(files))
key(mod .. " + B",     hl.dsp.exec_cmd(browser))
key(mod .. " + Q",     hl.dsp.window.close())
key(mod .. " + F",     hl.dsp.window.fullscreen())
key(mod .. " + V",     hl.dsp.window.float({ action = "toggle" }))
key(mod .. " + P",     hl.dsp.window.pseudo())
key(mod .. " + J",     hl.dsp.layout("togglesplit"))
key(mod .. " + L",     hl.dsp.exec_cmd("hyprlock"))
key(mod .. " + SHIFT + M", hl.dsp.exec_cmd("hyprctl dispatch 'hl.dsp.exit()'"))
key("Print", hl.dsp.exec_cmd('grim -g "$(slurp)" - | wl-copy'))

key(mod .. " + left",  hl.dsp.focus({ direction = "left" }))
key(mod .. " + right", hl.dsp.focus({ direction = "right" }))
key(mod .. " + up",    hl.dsp.focus({ direction = "up" }))
key(mod .. " + down",  hl.dsp.focus({ direction = "down" }))

for i = 1, 9 do
    key(mod .. " + " .. i,         hl.dsp.focus({ workspace = i }))
    key(mod .. " + SHIFT + " .. i, hl.dsp.window.move({ workspace = i }))
end
key(mod .. " + mouse_down", hl.dsp.focus({ workspace = "e+1" }))
key(mod .. " + mouse_up",   hl.dsp.focus({ workspace = "e-1" }))

key(mod .. " + mouse:272", hl.dsp.window.drag(),   { mouse = true })
key(mod .. " + mouse:273", hl.dsp.window.resize(), { mouse = true })

local media = { locked = true, repeating = true }
key("XF86AudioRaiseVolume",  hl.dsp.exec_cmd("wpctl set-volume -l 1 @DEFAULT_AUDIO_SINK@ 5%+"), media)
key("XF86AudioLowerVolume",  hl.dsp.exec_cmd("wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%-"), media)
key("XF86AudioMute",         hl.dsp.exec_cmd("wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle"), media)
key("XF86MonBrightnessUp",   hl.dsp.exec_cmd("brightnessctl -e4 -n2 set 5%+"), media)
key("XF86MonBrightnessDown", hl.dsp.exec_cmd("brightnessctl -e4 -n2 set 5%-"), media)
