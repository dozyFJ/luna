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

-- fast mode (`luna perf on`): no blur / shadows, shorter animations
local function readline(p)
    local f = io.open(p, "r"); if not f then return nil end
    local s = f:read("l"); f:close(); return s
end
local lite = readline(home .. "/.config/luna/perf") == "on"
local k = lite and 0.6 or 1          -- animation time factor

local terminal = "kitty -1 --session ~/.config/kitty/luna.session"   -- single instance: new windows open instantly
local launcher = "fuzzel"
local files    = "luna-files"
local browser  = "firefox"

-- the taskbar (Waybar) reserves its own ~68 px at the bottom
-- display scale from Settings (~/.config/luna/scale: 0.8, 1, 1.25, 1.5, 1.75, 2)
local scale = tonumber((readline(home .. "/.config/luna/scale") or ""):match("^%d+%.?%d*$") or "1") or 1
if scale < 0.5 or scale > 3 then scale = 1 end
-- resolution / refresh rate per screen from Settings (~/.config/luna/monitors: "NAME WxH@RATE")
local modes = {}
do
    local f = io.open(home .. "/.config/luna/monitors", "r")
    if f then
        for line in f:lines() do
            local name, mode = line:match("^(%S+)%s+(%d+x%d+@[%d.]+)$")
            if name then modes[name] = mode end
        end
        f:close()
    end
end
hl.monitor({ output = "", mode = "preferred", position = "auto", scale = scale })
for name, mode in pairs(modes) do
    hl.monitor({ output = name, mode = mode, position = "auto", scale = scale })
end

-- laptop panel (eDP/LVDS/DSI): when an external screen is plugged in, LUNA uses only
-- the external one, so nothing gets centred on a broken / closed laptop screen.
-- Keep both on with: echo on > ~/.config/luna/internal-screen
local function is_internal(name) return name:match("^eDP") or name:match("^LVDS") or name:match("^DSI") end
local function pick_screens()
    if readline(home .. "/.config/luna/internal-screen") == "on" then return end
    local ok, mons = pcall(hl.get_monitors, { all = true })
    if not ok or not mons then return end
    local external = false
    for _, m in ipairs(mons) do
        if not is_internal(m.name) then external = true end
    end
    for _, m in ipairs(mons) do
        if is_internal(m.name) then
            if external and m.enabled then
                hl.monitor({ output = m.name, disabled = true })
            elseif not external and not m.enabled then
                hl.monitor({ output = m.name, mode = modes[m.name] or "preferred", position = "auto", scale = scale })
            end
        end
    end
end
hl.on("hyprland.start", pick_screens)
hl.on("monitor.added", pick_screens)
hl.on("monitor.removed", pick_screens)

hl.env("XCURSOR_SIZE", "24")
hl.env("HYPRCURSOR_SIZE", "24")
hl.env("QT_QPA_PLATFORM", "wayland;xcb")
hl.env("GDK_BACKEND", "wayland,x11")
hl.env("XDG_CURRENT_DESKTOP", "Hyprland")
hl.env("XDG_SESSION_TYPE", "wayland")

-- what you see first starts at once; helpers start a few seconds later so they
-- don't fight the wallpaper, bar and shell for the CPU on slow machines
local later = function(sec, cmd) hl.exec_cmd("sh -c 'sleep " .. sec .. "; exec " .. cmd .. "'") end
hl.on("hyprland.start", function()
    hl.exec_cmd("awww-daemon")
    hl.exec_cmd("waybar")
    hl.exec_cmd("sh -c 'exec luna-shell daemon 2>>\"$XDG_RUNTIME_DIR/luna-shell.log\"'")
    hl.exec_cmd("mako")
    hl.exec_cmd("luna idle start")              -- idle lock must be on from the start
    hl.exec_cmd("systemctl --user start hyprpolkitagent")
    later(3, "hyprsunset")
    later(3, "luna taskwatch")
    later(4, "luna theme-daemon")
    later(4, "luna edges")
    later(5, "luna-shell avatar")        -- ~/.face for lock screen, if missing
    later(6, "luna sound startup")
    later(8, "luna welcome")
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
        inactive_opacity = lite and 1.0 or 0.97,

        blur = {
            enabled = not lite,
            size = 7,
            passes = 3,          -- frosted glass behind the bar, Start and panels (AOS look)
            new_optimizations = true,
            ignore_opacity = true,
        },

        shadow = {
            enabled = not lite,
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
        force_default_wallpaper = 0,        background_color = c.background,
    },

    input = {
        kb_layout  = (readline(home .. "/.config/luna/kb") or ""):match("^[a-z,]+$") or "us,ru",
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
-- "pop": a tiny overshoot, so apps and menus spring open instead of just fading in
hl.curve("pop",             { type = "bezier", points = { {0.12, 0.9}, {0.2, 1.06} } })

-- short and light: few properties animate, each well under a quarter second
hl.animation({ leaf = "global",      enabled = true, speed = 2.5 * k, bezier = "standard" })
hl.animation({ leaf = "windowsIn",   enabled = true, speed = 2.0 * k, bezier = "pop",             style = "popin 85%" })
hl.animation({ leaf = "windowsOut",  enabled = true, speed = 1.2 * k, bezier = "emphasizedAccel", style = "popin 90%" })
hl.animation({ leaf = "windowsMove", enabled = true, speed = 2.0 * k, bezier = "emphasized" })
hl.animation({ leaf = "fade",        enabled = true, speed = 1.2 * k, bezier = "standard" })
hl.animation({ leaf = "layersIn",    enabled = true, speed = 1.6 * k, bezier = "pop",             style = "popin 90%" })
hl.animation({ leaf = "layersOut",   enabled = true, speed = 1.0 * k, bezier = "emphasizedAccel", style = "popin 95%" })
hl.animation({ leaf = "workspaces",  enabled = true, speed = 2.2 * k, bezier = "emphasized",      style = "slide" })
hl.animation({ leaf = "border",      enabled = true, speed = 1.5 * k, bezier = "standard" })
hl.animation({ leaf = "borderangle", enabled = false })

hl.gesture({ fingers = 3, direction = "horizontal", action = "workspace" })

-- blur behind the bar and launcher
hl.layer_rule({ name = "luna-blur-bar",      match = { namespace = "^waybar$" },        blur = true, ignore_alpha = 0.3 })
hl.layer_rule({ name = "luna-blur-launcher", match = { namespace = "^launcher$" },      blur = true })
hl.layer_rule({ name = "luna-blur-nwg",      match = { namespace = "^nwg-.*" },         blur = true })
hl.layer_rule({ name = "luna-blur-notify",   match = { namespace = "^notifications$" }, blur = true, ignore_alpha = 0.3 })
-- notification island drops in from the top edge
hl.layer_rule({ name = "luna-notify-slide",  match = { namespace = "^notifications$" }, animation = "slide top" })
hl.layer_rule({ name = "luna-blur-shell",    match = { namespace = "^luna-(sidebar|cc|start|desks)$" }, blur = true })
-- left panel and desktops slider (right) slide on their own: just fade the backdrop
hl.layer_rule({ name = "luna-slide-panels",  match = { namespace = "^luna-(sidebar|cc|desks)$" }, animation = "fade" })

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
    key(m .. " + D",      hl.dsp.exec_cmd("luna-shell toggle start"))   -- Start menu
    key(m .. " + T",      hl.dsp.exec_cmd("luna theme toggle"))
end

key(mod .. " + Space", hl.dsp.exec_cmd(launcher))           -- quick search (fuzzel)
-- tap Win alone: Start menu (like Windows)
key("SUPER + SUPER_L", hl.dsp.exec_cmd("luna-shell toggle start"), { release = true })
key(mod .. " + E",     hl.dsp.exec_cmd(files))
key(mod .. " + B",     hl.dsp.exec_cmd(browser))
key(mod .. " + Q",     hl.dsp.window.close())
key(mod .. " + F",     hl.dsp.window.fullscreen())
key(mod .. " + V",     hl.dsp.window.float({ action = "toggle" }))
key(mod .. " + Z",     hl.dsp.exec_cmd("luna-snap"))             -- window layouts (like Windows)
key("ALT + Z",        hl.dsp.exec_cmd("luna-snap"))
key(mod .. " + P",     hl.dsp.window.pseudo())
key(mod .. " + J",     hl.dsp.layout("togglesplit"))
key(mod .. " + L",     hl.dsp.exec_cmd("hyprlock"))
key(mod .. " + M",     hl.dsp.exec_cmd("luna desk"))             -- show desktop / bring windows back
key(mod .. " + SHIFT + M", hl.dsp.exec_cmd("hyprctl dispatch 'hl.dsp.exit()'"))
key("Print", hl.dsp.exec_cmd('grim -g "$(slurp)" - | wl-copy'))

-- ── Close windows (Windows habit + VM-friendly) ──
key("ALT + F4", hl.dsp.window.close())
key("ALT + Q",  hl.dsp.window.close())
key("ALT + F11", hl.dsp.window.fullscreen())

-- ── Workspaces: arrows left/right (+ screen edges, see `luna edges`) ──
local ws = function(a) return hl.dsp.exec_cmd("luna ws " .. a) end
key(mod .. " + Tab",            hl.dsp.exec_cmd("luna-shell toggle desks"))  -- desktops grid
key("ALT + left",               ws("prev"))
key("ALT + right",              ws("next"))
key(mod .. " + CTRL + left",    ws("prev"))
key(mod .. " + CTRL + right",   ws("next"))
key("ALT + Prior",              ws("move-prev"))   -- PageUp: take window along
key("ALT + Next",               ws("move-next"))   -- PageDown
key(mod .. " + mouse_down",     ws("next"))
key(mod .. " + mouse_up",       ws("prev"))
for i = 1, 9 do
    key(mod .. " + " .. i,         ws(i))
    key(mod .. " + SHIFT + " .. i, ws("move " .. i))
end

-- ── Tiles (auto split like Windows Snap: 1 → full, 2 → halves, 3 → ½ + ¼ + ¼ …) ──
-- focus
key(mod .. " + left",  hl.dsp.focus({ direction = "left" }))
key(mod .. " + right", hl.dsp.focus({ direction = "right" }))
key(mod .. " + up",    hl.dsp.focus({ direction = "up" }))
key(mod .. " + down",  hl.dsp.focus({ direction = "down" }))
key("ALT + up",        hl.dsp.focus({ direction = "up" }))
key("ALT + down",      hl.dsp.focus({ direction = "down" }))
key("ALT + Tab",       hl.dsp.window.cycle_next())
-- snap / move tile
for _, m in ipairs({ mod .. " + SHIFT", "CTRL + ALT" }) do
    key(m .. " + left",  hl.dsp.window.move({ direction = "left" }))
    key(m .. " + right", hl.dsp.window.move({ direction = "right" }))
    key(m .. " + up",    hl.dsp.window.move({ direction = "up" }))
    key(m .. " + down",  hl.dsp.window.move({ direction = "down" }))
end
-- resize tile
local rep = { repeating = true }
for _, m in ipairs({ mod .. " + ALT", "CTRL + ALT + SHIFT" }) do
    key(m .. " + left",  hl.dsp.window.resize({ x = -40, y = 0,   relative = true }), rep)
    key(m .. " + right", hl.dsp.window.resize({ x = 40,  y = 0,   relative = true }), rep)
    key(m .. " + up",    hl.dsp.window.resize({ x = 0,   y = -40, relative = true }), rep)
    key(m .. " + down",  hl.dsp.window.resize({ x = 0,   y = 40,  relative = true }), rep)
end
key("CTRL + ALT + S", hl.dsp.layout("togglesplit"))   -- rotate split ─ / │
key("CTRL + ALT + V", hl.dsp.window.float({ action = "toggle" }))
key("CTRL + ALT + T", hl.dsp.exec_cmd("luna theme pick"))      -- theme picker
key("CTRL + ALT + P", hl.dsp.exec_cmd("luna perf toggle"))     -- fast / pretty mode
-- side panel (calendar, events, notifications) and control centre
key(mod .. " + N",      hl.dsp.exec_cmd("luna-shell toggle sidebar"))
key(mod .. " + A",      hl.dsp.exec_cmd("luna-shell toggle cc"))
key("CTRL + ALT + N",   hl.dsp.exec_cmd("luna-shell toggle sidebar"))
key("CTRL + ALT + C",   hl.dsp.exec_cmd("luna-shell toggle cc"))
key(mod .. " + SHIFT + T", hl.dsp.exec_cmd("luna theme pick"))

-- mouse: drag tile to re-order / snap, right-drag to resize
for _, m in ipairs({ mod, "ALT" }) do
    key(m .. " + mouse:272", hl.dsp.window.drag(),   { mouse = true })
    key(m .. " + mouse:273", hl.dsp.window.resize(), { mouse = true })
end

local media = { locked = true, repeating = true }
key("XF86AudioRaiseVolume",  hl.dsp.exec_cmd("luna-shell vol up"), media)
key("XF86AudioLowerVolume",  hl.dsp.exec_cmd("luna-shell vol down"), media)
key("XF86AudioMute",         hl.dsp.exec_cmd("luna-shell vol mute"), media)
key("XF86MonBrightnessUp",   hl.dsp.exec_cmd("luna-shell bri up"), media)
key("XF86MonBrightnessDown", hl.dsp.exec_cmd("luna-shell bri down"), media)
