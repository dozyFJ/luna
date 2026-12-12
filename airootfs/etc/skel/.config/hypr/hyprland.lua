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
-- glass (Settings › Персонализация › Стекло): 0 none, 1 light, 2 strong
local glass = 1
do
    local f = io.open(home .. "/.config/luna/luna.conf", "r")
    if f then
        for line in f:lines() do glass = tonumber(line:match("^GLASS=([012])%s*$")) or glass end
        f:close()
    end
    if lite then glass = 0 end
end

local terminal = "kitty -1 --session ~/.config/kitty/luna.session"   -- single instance: new windows open instantly
local launcher = "fuzzel"
local files    = "luna-files"
local browser  = "firefox"

-- the taskbar (Waybar) reserves its own ~68 px at the bottom
-- Screens (Settings › Система › Экран), all in ~/.config/luna:
--   scale     "auto" (or no file) = from the screen's size and resolution; or 0.8 … 2
--   monitors  "NAME WxH@RATE" per screen; a screen not listed uses its own best mode
--   primary   the main screen's name: LUNA starts there, the others stand to its right
local scale = tonumber((readline(home .. "/.config/luna/scale") or ""):match("^%d+%.?%d*$") or "")
if scale and (scale < 0.5 or scale > 3) then scale = 1 end
local primary = (readline(home .. "/.config/luna/primary") or ""):match("^[%w%-_.]+$")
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

-- 100 % on a usual desktop screen, more on small sharp ones; only steps that divide the picture evenly
local function auto_scale(m)
    local w, h = tonumber(m.width) or 0, tonumber(m.height) or 0
    local mw, mh = (modes[m.name] or ""):match("^(%d+)x(%d+)@")      -- the mode about to be used
    if mw then w, h = tonumber(mw), tonumber(mh) end
    local mm = tonumber(m.physical_width) or 0
    if w < 1 or h < 1 then return 1 end
    local want = 1
    if mm >= 100 and mm <= 2500 then want = w / (mm / 25.4) / 110 elseif h >= 2160 then want = 1.5 end
    local best = 1
    for _, s in ipairs({ 1.25, 1.5, 1.75, 2, 2.5, 3 }) do
        if (w / s) % 1 == 0 and (h / s) % 1 == 0 and w / s >= 1000 and h / s >= 600
            and math.abs(s - want) < math.abs(best - want) then best = s end
    end
    return best
end

-- laptop panel (eDP/LVDS/DSI): when an external screen is plugged in, LUNA uses only
-- the external one, so nothing gets centred on a broken / closed laptop screen.
-- Keep both on: Settings › Экран › «Экран ноутбука» (~/.config/luna/internal-screen: on)
local function is_internal(name) return name:match("^eDP") or name:match("^LVDS") or name:match("^DSI") end
local keep_internal = readline(home .. "/.config/luna/internal-screen") == "on"
local told = {}
local function set_screen(name, off, s)
    local pos = name == primary and "0x0" or "auto"
    local key = off and "off" or tostring(s)
    if told[name] == key then return end        -- nothing new: don't set the screen up again
    told[name] = key
    if off then
        hl.monitor({ output = name, disabled = true })
    else
        hl.monitor({ output = name, mode = modes[name] or "preferred", position = pos, scale = s })
    end
end
local function pick_screens()
    local ok, mons = pcall(hl.get_monitors, { all = true })
    if not ok or type(mons) ~= "table" then return end
    local external = false
    for _, m in ipairs(mons) do
        if not is_internal(m.name) then external = true end
    end
    for _, m in ipairs(mons) do
        set_screen(m.name, is_internal(m.name) and external and not keep_internal, scale or auto_scale(m))
    end
end
hl.monitor({ output = "", mode = "preferred", position = "auto", scale = scale or 1 })
for name, mode in pairs(modes) do
    hl.monitor({ output = name, mode = mode, position = name == primary and "0x0" or "auto", scale = scale or 1 })
end
if primary then
    if not modes[primary] then
        hl.monitor({ output = primary, mode = "preferred", position = "0x0", scale = scale or 1 })
    end
    hl.config({ cursor = { default_monitor = primary } })
    hl.workspace_rule({ workspace = "1", monitor = primary, default = true })
end
pick_screens()                                  -- on a reload the screens are already known
hl.timer(pick_screens, { timeout = 900, type = "oneshot" })   -- again once a changed mode is in use
hl.on("hyprland.start", pick_screens)
hl.on("monitor.added", pick_screens)
hl.on("monitor.removed", function(m)
    if m and m.name and told[m.name] ~= "off" then told[m.name] = nil end
    pick_screens()
end)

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
    hl.exec_cmd("luna bar-run")
    hl.exec_cmd("sh -c 'exec luna-shell daemon 2>>\"$XDG_RUNTIME_DIR/luna-shell.log\"'")
    hl.exec_cmd("luna-desktop")                 -- icons and the menu on the desktop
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

-- Liquid glass: what is behind is blurred, more colourful, and bends at the edge like in a thick pane.
-- Apart from the rest and in pcall: a Hyprland without it keeps the plain blur.
if glass > 0 then
    pcall(hl.config, { decoration = { blur = {
        variant = "acrylic",
        vibrancy = glass == 2 and 0.40 or 0.28,
        acrylic = {
            refraction = glass == 2 and 34 or 20,       -- px, how far the edge shifts the picture
            bulb       = glass == 2 and 34 or 24,       -- px, width of the curved edge
            clarity    = glass == 2 and 0.45 or 0.22,   -- how much of the sharp picture comes through
            aberration = glass == 2 and 0.10 or 0.05,   -- coloured fringe
            tint       = "rgba(ffffff0a)",
        },
    } } })
end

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
-- mako's own popup (when the strip of luna-shell is off) drops in from the top edge
hl.layer_rule({ name = "luna-notify-slide",  match = { namespace = "^notifications$" }, animation = "slide top" })
hl.layer_rule({ name = "luna-blur-shell",    match = { namespace = "^luna-(sidebar|cc|start|desks|preview|island)$" }, blur = true, ignore_alpha = 0.3 })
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
-- small questions stay small: installing a program, opening an .exe
hl.window_rule({ name = "luna-float-app",    match = { class = "^luna-app$" }, float = true, center = true })
hl.window_rule({ name = "luna-float-compat", match = { class = "^luna-compat$", title = "^(Программа Windows|Нужен Wine|Создать ярлыки|Настройки программы|Файл не найден|Есть версия для Linux|Программа завершилась.*)$" },
                 float = true, center = true })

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

-- dragging a window: tell luna-shell, it shows the layouts at the top of the screen (like Windows).
-- Apps that draw their own header ask Hyprland to move them; the terminal's header is only text,
-- so it is carried from here.
-- A drag = the window moves exactly with the pointer while the button is down. No processes are started.
do
    local file = (os.getenv("XDG_RUNTIME_DIR") or "/tmp") .. "/luna-drag"
    local HEADER = 46
    local last, on, ticks, timer, grab, pulled = nil, false, 0, nil, nil, nil
    local mover = nil
    local function say(s)
        local f = io.open(file, "w")
        if f then f:write(s); f:close() end
    end
    local function xy(v) if not v then return 0, 0 end return v.x or v[1] or 0, v.y or v[2] or 0 end
    local function win(what, args)
        args.window = "address:" .. pulled.a
        pcall(function() hl.dispatch(hl.dsp.window[what](args)) end)
    end
    local function carry()                          -- the window follows the pointer
        local p = hl.get_cursor_pos()
        if not pulled or not p then mover:set_enabled(false); return end
        local px, py = xy(p)
        if px ~= pulled.px or py ~= pulled.py then
            pulled.px, pulled.py = px, py
            win("move", { x = math.floor(px - pulled.dx), y = math.floor(py - pulled.dy) })
        end
    end
    local function pull(w, sw, sh, px, py)          -- out of the tiles, a bit smaller when it was wide
        local x, y = xy(w.at)
        local m = hl.get_monitor_at_cursor()
        local mw = m and m.width / (m.scale or 1) or sw
        local mh = m and m.height / (m.scale or 1) or sh
        local nw, nh = math.floor(math.min(sw, mw * 0.6)), math.floor(math.min(sh, mh * 0.7))
        pulled = { a = w.address, dx = (grab.x - x) * nw / sw, dy = grab.y - y }
        win("float", { action = "enable" }); win("resize", { x = nw, y = nh })
        on = true; say(w.address); timer:set_enabled(false)
        if mover then mover:set_enabled(true) else mover = hl.timer(carry, { timeout = 16, type = "repeat" }) end
        carry()
    end
    local function look()
        ticks = ticks + 1
        local w, p = hl.get_active_window(), hl.get_cursor_pos()
        if on or ticks > 600 or not w or not p then timer:set_enabled(false); return end
        local x, y = xy(w.at); local sw, sh = xy(w.size); local px, py = xy(p)
        local ours = w.class == "kitty"
        if ticks == 1 and ours and not w.floating and (tonumber(w.fullscreen) or 0) == 0
            and grab and grab.x > x + 8 and grab.x < x + sw - 8 and grab.y > y + 4 and grab.y < y + HEADER then
            grab.a = w.address
        end
        if grab and grab.a == w.address and not pulled and math.abs(px - grab.x) + math.abs(py - grab.y) > 24 then
            pull(w, sw, sh, px, py)
            return
        end
        if last and last.a == w.address and last.sw == sw and last.sh == sh then
            local mx, my = px - last.px, py - last.py
            if math.abs(mx) + math.abs(my) >= 4
                and math.abs(x - last.x - mx) <= 3 and math.abs(y - last.y - my) <= 3 then
                on = true; say(w.address); timer:set_enabled(false); return
            end
        end
        last = { a = w.address, x = x, y = y, sw = sw, sh = sh, px = px, py = py }
    end
    hl.bind("mouse:272", function()
        last, on, ticks, pulled, grab = nil, false, 0, nil, nil
        local p = hl.get_cursor_pos()
        if p then grab = { x = p.x or p[1], y = p.y or p[2] } end
        if timer then timer:set_enabled(true) else timer = hl.timer(look, { timeout = 70, type = "repeat" }) end
    end, { non_consuming = true, ignore_mods = true })
    hl.bind("mouse:272", function()
        if timer then timer:set_enabled(false) end
        if on then on = false; say("") end
        if pulled then                              -- back into the tiles where it was let go; luna-shell then
            mover:set_enabled(false)                -- puts it into the chosen zone, if any
            win("float", { action = "disable" }); pulled = nil
        end
    end, { non_consuming = true, ignore_mods = true, release = true })
end

local media = { locked = true, repeating = true }
key("XF86AudioRaiseVolume",  hl.dsp.exec_cmd("luna-shell vol up"), media)
key("XF86AudioLowerVolume",  hl.dsp.exec_cmd("luna-shell vol down"), media)
key("XF86AudioMute",         hl.dsp.exec_cmd("luna-shell vol mute"), media)
key("XF86MonBrightnessUp",   hl.dsp.exec_cmd("luna-shell bri up"), media)
key("XF86MonBrightnessDown", hl.dsp.exec_cmd("luna-shell bri down"), media)
