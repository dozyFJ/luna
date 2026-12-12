"""LUNA shared title bar for our GTK 3 apps (Files, Settings, Cleanup).

Hyprland draws no window frames, so our apps draw their own header:
    [icon  Title · subtitle]            [extra widgets] [⋮ menu] [▢] [✕]
Double-click the header to maximize. The ⋮ menu holds the app's options.

    import lunaui
    lunaui.titlebar(win, "Очистка", icon="user-trash-full",
                    menu=[("Проверить снова", win.rescan), None, ("О программе", about)])
"""
import threading
import time
import json, os, subprocess
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib

CSS = b"""
headerbar.luna-head {
    background: @surface; background-image: none; color: @on_surface;
    border: none; box-shadow: none;
    min-height: 46px; padding: 0 6px 0 14px;
}
headerbar.luna-head .luna-title { font-weight: 700; font-size: 14px; color: @on_surface; }
headerbar.luna-head:backdrop { background: @surface; }
headerbar.luna-head .luna-sub { opacity: 0.62; font-size: 12px; margin-left: 8px; }
headerbar.luna-head .luna-wbtn, headerbar.luna-head .luna-menu {
    min-width: 34px; min-height: 30px; padding: 0;
    border-radius: 15px; border: none; box-shadow: none; color: @on_surface;
    background: transparent; background-image: none;
    font-family: "Symbols Nerd Font", "Nunito", sans-serif; font-size: 15px;
}
headerbar.luna-head .luna-wbtn:hover, headerbar.luna-head .luna-menu:hover,
headerbar.luna-head .luna-menu:checked { background: alpha(currentColor, 0.10); }
headerbar.luna-head .luna-wbtn.close:hover { background: #e5484d; color: #ffffff; }
"""

# LUNA windows are glass: the window itself lets the wallpaper through, what you read lies on a denser sheet.
# The colours come from the palette (`luna theme`); without them everything stays solid.
GLASS_BASE = b"""
@define-color glass_win @surface; @define-color glass_pane @surface_container; @define-color glass_edge rgba(255,255,255,0);
"""
GLASS_CSS = b"""
.luna-glass { background-color: @glass_win; background-image: none; }
.luna-glass headerbar.luna-head, .luna-glass headerbar.luna-head:backdrop { background: @glass_win; background-image: none;
    box-shadow: inset 0 1px 0 0 @glass_edge; }
.luna-glass .content { background-color: @glass_pane; box-shadow: inset 0 1px 0 0 @glass_edge; }
"""

SNAP_CSS = b"""
popover.luna-snap { background-color: @surface_container_high; border-radius: 18px; padding: 4px;
    border: 1px solid alpha(@outline_variant, 0.7); box-shadow: none; }
.luna-snap-panel { padding: 10px; }
.luna-snap-panel .snap-title { font-weight: 700; font-size: 13px; color: @on_surface; margin: 0 2px 2px 2px; }
.luna-snap-panel .snap-hint { font-size: 11.5px; color: @on_surface_variant; margin: 0 2px; }
.luna-snap-panel .snap-layout { background-color: alpha(@on_surface, 0.06); border-radius: 10px; padding: 4px; }
.luna-snap-panel .snap-zone { min-width: 0; min-height: 0; padding: 0; border: none; box-shadow: none;
    border-radius: 6px; background-image: none; background-color: alpha(@on_surface, 0.16); }
.luna-snap-panel .snap-zone:hover { background-color: @primary; }
.luna-snap-panel .snap-act { border-radius: 16px; padding: 6px 14px; border: none; box-shadow: none;
    background-image: none; background-color: alpha(@on_surface, 0.08); color: @on_surface; }
.luna-snap-panel .snap-act:hover { background-color: alpha(@primary, 0.18); }
"""

# standard widgets in the palette's accent, whatever the GTK theme thinks
WIDGETS_CSS = b"""
window, dialog { color: @on_surface; }
button.lc-flat, button.la-flat, button.ap-flat { background-color: alpha(@on_surface, 0.09); background-image: none;
    color: @on_surface; border: none; box-shadow: none; text-shadow: none; }
button.lc-flat:hover, button.la-flat:hover, button.ap-flat:hover { background-color: alpha(@primary, 0.20); }
button.lc-primary:hover, button.la-primary:hover, button.ap-go:hover { background-color: mix(@primary, @on_surface, 0.18); }
switch:checked { background-color: @primary; background-image: none; border-color: @primary; }
switch:checked slider { background-color: @on_primary; background-image: none; }
check:checked, radio:checked, check:indeterminate { background-color: @primary; background-image: none;
    border-color: @primary; color: @on_primary; }
progressbar > trough { background-color: alpha(@on_surface, 0.14); background-image: none; border: none; }
progressbar > trough > progress, scale > trough > highlight { background-color: @primary; background-image: none;
    border-color: @primary; }
entry:focus, spinbutton:focus { border-color: @primary; box-shadow: inset 0 0 0 1px @primary; }
selection, entry selection, textview text selection { background-color: @primary; color: @on_primary; }
button.suggested-action { background-color: @primary; background-image: none; color: @on_primary; }
*:link, button.link { color: @primary; }
spinner { color: @primary; }
"""
BASE_COLORS = (b"@define-color background #0F1417; @define-color surface #0F1417; @define-color surface_container #1B2023;"
               b"@define-color surface_container_high #262B2E; @define-color on_surface #DFE3E7; @define-color on_surface_variant #BDC8CF;"
               b"@define-color primary #90DCFF; @define-color on_primary #003546; @define-color primary_container #004D66;"
               b"@define-color on_primary_container #C2E8FF; @define-color outline_variant #3F484C; @define-color error #FFB4AB;")


def theme(css):
    """The app's own CSS on top of LUNA's palette. Follows the palette while the app is open."""
    from gi.repository import Gio
    path = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "waybar", "colors.css")
    p = Gtk.CssProvider()

    def load():
        try:
            with open(path, "rb") as f:
                colors = f.read()
        except OSError:
            colors = b""
        for c in (colors, b""):                  # half-written colours: the built-in ones until the next change
            try:
                p.load_from_data(BASE_COLORS + c + WIDGETS_CSS + css)
                break
            except GLib.Error as e:
                print("css:", e)
        return False
    load()
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p, Gtk.STYLE_PROVIDER_PRIORITY_USER)
    theme.mon = Gio.File.new_for_path(path).monitor_file(Gio.FileMonitorFlags.NONE, None)
    theme.mon.connect("changed", lambda *_: GLib.timeout_add(250, load))


class Flow(Gtk.Container):
    """A row of buttons that goes on to the next line when the window is narrow. Used like a Gtk.Box.
    (Gtk.FlowBox puts everything in one column unless it fills the width, and then cannot align right.)"""
    __gtype_name__ = "LunaFlow"
    GAP = 8

    def __init__(self, end=False, **kw):
        super().__init__(**kw)
        self.set_has_window(False)
        self.kids, self.end = [], end

    def pack_start(self, w, *_):
        self.add(w)

    def do_add(self, w):
        self.kids.append(w); w.set_parent(self)

    def do_remove(self, w):
        if w in self.kids:
            self.kids.remove(w); w.unparent(); self.queue_resize()

    def do_forall(self, internals, callback, *data):
        for w in list(getattr(self, "kids", [])):
            callback(w, *data)

    def do_get_request_mode(self):
        return Gtk.SizeRequestMode.HEIGHT_FOR_WIDTH

    def sizes(self):
        return [(w, w.get_preferred_width(), w.get_preferred_height()[1]) for w in self.kids if w.get_visible()]

    def lines(self, width):
        out, x = [[]], 0
        for w, (mn, nat), h in self.sizes():
            nat = max(mn, min(nat, width))
            if out[-1] and x + nat > width:
                out.append([]); x = 0
            out[-1].append((w, nat, h)); x += nat + self.GAP
        return out

    def do_get_preferred_width(self):
        s = [n for _, n, _ in self.sizes()]
        return max([m for m, _ in s] or [0]), sum(n for _, n in s) + self.GAP * max(len(s) - 1, 0)

    def do_get_preferred_height_for_width(self, width):
        ls = self.lines(width)
        h = sum(max([k[2] for k in l] or [0]) for l in ls) + 6 * (len(ls) - 1)
        return h, h

    def do_get_preferred_height(self):
        return self.do_get_preferred_height_for_width(self.do_get_preferred_width()[1])

    def do_size_allocate(self, a):
        self.set_allocation(a)
        y = a.y
        for l in self.lines(a.width):
            h = max([k[2] for k in l] or [0])
            x = a.x + (a.width - sum(k[1] for k in l) - self.GAP * (len(l) - 1) if self.end else 0)
            for w, nat, _ in l:
                r = Gdk.Rectangle(); r.x, r.y, r.width, r.height = x, y, nat, h
                w.size_allocate(r); x += nat + self.GAP
            y += h + 6


GLYPH = {"menu": "\U000F01D9", "max": "\U000F05AF", "restore": "\U000F05B2", "close": "\U000F05AD"}
_css_done = [False]


def _load_css():
    if _css_done[0]:
        return
    p = Gtk.CssProvider()
    p.load_from_data(GLASS_BASE + CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p,
                                             Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
    q = Gtk.CssProvider()                # the layout panel looks the same in every app: above the app's CSS
    q.load_from_data(GLASS_CSS + SNAP_CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), q, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
    _css_done[0] = True


def _btn(glyph, tip, cls, cb):
    b = Gtk.Button(label=glyph, tooltip_text=tip, relief=Gtk.ReliefStyle.NONE, can_focus=False)
    b.get_style_context().add_class(cls)
    b.connect("clicked", lambda *_: cb())
    return b


def titlebar(win, title, icon=None, sub=None, menu=None, extra=None, follow_title=False):
    """Put a LUNA header on win. menu: list of (label, callback) or None for a separator.
    extra: widgets packed before the menu button. follow_title: show the window title (kept in sync).
    Returns the header (with .set_sub())."""
    _load_css()
    win.get_style_context().add_class("luna-glass")
    hb = Gtk.HeaderBar(show_close_button=False)
    hb.get_style_context().add_class("luna-head")
    hb.set_custom_title(Gtk.Box())       # the title sits on the left, not centred twice
    left = Gtk.Box(spacing=10)
    if icon:
        left.pack_start(Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.LARGE_TOOLBAR), False, False, 0)
    t = Gtk.Label(label=title, xalign=0, ellipsize=3)          # 3 = END: a narrow tile shortens the title
    t.get_style_context().add_class("luna-title")
    left.pack_start(t, False, False, 0)
    s = Gtk.Label(label=sub or "", xalign=0, ellipsize=3)
    s.get_style_context().add_class("luna-sub")
    left.pack_start(s, False, False, 0)
    hb.pack_start(left)
    hb.set_sub = lambda text: s.set_text(text or "")
    if follow_title:   # e.g. Files: "Документы — Файлы"
        win.connect("notify::title", lambda *_: t.set_text(win.get_title() or title))

    # packed from the right edge inwards
    closeb = _btn(GLYPH["close"], "Закрыть", "luna-wbtn", win.close)
    closeb.get_style_context().add_class("close")
    hb.pack_end(closeb)
    maxb = _btn(GLYPH["max"], None, "luna-wbtn", lambda: (_toggle_max(win), sync_max()))
    hb.pack_end(maxb)

    def sync_max():
        GLib.timeout_add(250, lambda: (set_max(_client(win).get("fullscreen", 0) == 1), False)[1])

    def set_max(on):
        maxb.set_label(GLYPH["restore"] if on else GLYPH["max"])

    def on_state(w, ev):
        set_max(bool(ev.new_window_state & Gdk.WindowState.MAXIMIZED) or _client(win).get("fullscreen", 0) == 1)
    win.connect("window-state-event", on_state)
    _hover_snap(maxb, win, sync_max)

    if menu:
        mb = Gtk.MenuButton(tooltip_text="Параметры", relief=Gtk.ReliefStyle.NONE, can_focus=False)
        mb.get_style_context().add_class("luna-menu")
        mb.add(Gtk.Label(label=GLYPH["menu"]))
        m = Gtk.Menu()
        for item in menu:
            if item is None:
                m.append(Gtk.SeparatorMenuItem())
                continue
            label, cb = item
            mi = Gtk.MenuItem(label=label)
            mi.connect("activate", lambda _m, f=cb: f())
            m.append(mi)
        m.show_all()
        mb.set_popup(m)
        hb.pack_end(mb)
    for wdg in reversed(extra or []):
        hb.pack_end(wdg)

    # double-click on the empty header area maximizes (GTK does this for headers)
    win.set_titlebar(hb)
    hb.show_all()
    return hb


def _toggle_max(win):
    addr = _client(win).get("address")
    if addr:
        maximize(addr)
    else:                                # not Hyprland: let GTK ask the compositor
        gw = win.get_window()
        win.unmaximize() if gw and gw.get_state() & Gdk.WindowState.MAXIMIZED else win.maximize()


# ── window layouts («Расположение», Super+Z) ──
# zones are fractions of the screen's free area: (x, y, w, h)
LAYOUTS = [
    [(0, 0, .5, 1), (.5, 0, .5, 1)],
    [(0, 0, 2 / 3, 1), (2 / 3, 0, 1 / 3, 1)],
    [(0, 0, 1 / 3, 1), (1 / 3, 0, 1 / 3, 1), (2 / 3, 0, 1 / 3, 1)],
    [(0, 0, .5, 1), (.5, 0, .5, .5), (.5, .5, .5, .5)],
    [(0, 0, .5, .5), (.5, 0, .5, .5), (0, .5, .5, .5), (.5, .5, .5, .5)],
    [(0, 0, 1 / 4, 1), (1 / 4, 0, 1 / 2, 1), (3 / 4, 0, 1 / 4, 1)],
]
GAP_OUT, GAP_IN, BORDER = 12, 5, 2       # as in hyprland.lua


def hypr_json(what):
    try:
        return json.loads(subprocess.run(["hyprctl", what, "-j"], capture_output=True, text=True,
                                         timeout=2).stdout or "null")
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def dispatch(lua):
    """hyprctl dispatch; True when Hyprland answered ok."""
    try:
        r = subprocess.run(["hyprctl", "dispatch", lua], capture_output=True, text=True, timeout=2)
        return r.stdout.strip() == "ok"
    except (OSError, subprocess.SubprocessError):
        return False


def maximize(addr=None):
    """Toggle «Развернуть» for window addr (the active one when the address is refused)."""
    if not (addr and dispatch(f'hl.dsp.window.fullscreen({{ mode = "maximized", window = "address:{addr}" }})')):
        dispatch('hl.dsp.window.fullscreen({ mode = "maximized" })')


def _client(win):
    """Hyprland's record of this GTK window ({} when not found)."""
    mine = [c for c in hypr_json("clients") or [] if c.get("pid") == os.getpid()]
    return ([c for c in mine if c.get("title") == win.get_title()] or mine or [{}])[0]


def zone_rect(m, zone):
    """(x, y, w, h) on the desktop of `zone` on Hyprland's monitor record `m`, with gaps like the tiles."""
    sc = m.get("scale") or 1
    mw, mh = m["width"] / sc, m["height"] / sc
    if m.get("transform", 0) % 2:
        mw, mh = mh, mw
    rl, rt, rr, rb = (m.get("reserved") or [0, 0, 0, 0])[:4]
    ax, ay = m["x"] + rl + GAP_OUT, m["y"] + rt + GAP_OUT
    aw, ah = mw - rl - rr - 2 * GAP_OUT, mh - rt - rb - 2 * GAP_OUT
    fx, fy, fw, fh = zone
    x1, y1 = ax + fx * aw, ay + fy * ah
    x2, y2 = ax + (fx + fw) * aw, ay + (fy + fh) * ah
    x1 += (GAP_IN if fx > 0.001 else 0) + BORDER
    y1 += (GAP_IN if fy > 0.001 else 0) + BORDER
    x2 -= (GAP_IN if fx + fw < 0.999 else 0) + BORDER
    y2 -= (GAP_IN if fy + fh < 0.999 else 0) + BORDER
    return int(x1), int(y1), int(x2 - x1), int(y2 - y1)


def snap(addr, zone):
    """Put window `addr` into zone (x, y, w, h fractions) of its screen, floating, gaps like the tiles."""
    c = next((c for c in hypr_json("clients") or [] if c.get("address") == addr), None)
    if not c:
        return
    mons = hypr_json("monitors") or []
    m = next((m for m in mons if m.get("id") == c.get("monitor")), mons[0] if mons else None)
    if not m:
        return
    x, y, zw, zh = zone_rect(m, zone)
    w = f'window = "address:{addr}"'
    if c.get("fullscreen", 0) == 1:
        maximize(addr)
    elif c.get("fullscreen", 0):
        dispatch(f"hl.dsp.window.fullscreen({{ {w} }})")
    dispatch(f'hl.dsp.window.float({{ action = "enable", {w} }})')
    def place():
        dispatch(f"hl.dsp.window.resize({{ x = {zw}, y = {zh}, {w} }})")
        dispatch(f"hl.dsp.window.move({{ x = {x}, y = {y}, {w} }})")

    def again():
        # an app folds its bars only after it got narrower, and until then Hyprland keeps it at its old minimum
        for n in range(3):
            time.sleep(0.5)
            now = next((c for c in hypr_json("clients") or [] if c.get("address") == addr), None)
            if not now or not now.get("floating") or now.get("at") != was[0]:
                return                                 # closed, tiled or moved on meanwhile
            if n == 0:                                 # the app may still draw itself wider: ask it once more
                dispatch(f"hl.dsp.window.resize({{ x = {zw - 2}, y = {zh}, {w} }})"); time.sleep(0.1)
            elif abs(now["size"][0] - zw) <= 2 and abs(now["size"][1] - zh) <= 2:
                return
            place()
    place()
    was = [next((c.get("at") for c in hypr_json("clients") or [] if c.get("address") == addr), None)]
    threading.Thread(target=again).start()


def unsnap(addr):
    """Back into the tiles."""
    c = next((c for c in hypr_json("clients") or [] if c.get("address") == addr), {})
    w = f'window = "address:{addr}"'
    if c.get("fullscreen", 0) == 1:
        maximize(addr)
    dispatch(f'hl.dsp.window.float({{ action = "disable", {w} }})')


def snap_panel(get_addr, done=None):
    """The layout picker: hover a zone, click it. get_addr() -> the window to move; done() after a pick."""
    _load_css()
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    box.get_style_context().add_class("luna-snap-panel")
    t = Gtk.Label(label="Расположение", xalign=0); t.get_style_context().add_class("snap-title")
    box.pack_start(t, False, False, 0)
    grid = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=3, min_children_per_line=3,
                       column_spacing=10, row_spacing=10, homogeneous=True)
    W, H = 104, 64

    def pick(fn):
        a = get_addr()
        if done:
            done()
        if a:
            GLib.timeout_add(60, lambda: (fn(a), False)[1])   # after the panel has gone

    for lay in LAYOUTS:
        fr = Gtk.Box(); fr.get_style_context().add_class("snap-layout")
        fx = Gtk.Fixed(); fx.set_size_request(W, H)
        for z in lay:
            b = Gtk.Button(can_focus=False, relief=Gtk.ReliefStyle.NONE)
            b.get_style_context().add_class("snap-zone")
            g = 2
            b.set_size_request(int(z[2] * W) - 2 * g, int(z[3] * H) - 2 * g)
            b.connect("clicked", lambda _b, zz=z: pick(lambda a: snap(a, zz)))
            fx.put(b, int(z[0] * W) + g, int(z[1] * H) + g)
        fr.pack_start(fx, False, False, 0)
        grid.add(fr)
    for ch in grid.get_children():
        ch.set_can_focus(False)
    box.pack_start(grid, False, False, 0)
    acts = Gtk.Box(spacing=8)
    for text, fn in (("Развернуть", maximize),
                     ("Обратно в мозаику", unsnap)):
        b = Gtk.Button(label=text, can_focus=False); b.get_style_context().add_class("snap-act")
        b.connect("clicked", lambda _b, f=fn: pick(f))
        acts.pack_start(b, False, False, 0)
    box.pack_start(acts, False, False, 0)
    hint = Gtk.Label(label="Super + Z — это меню для любого окна", xalign=0); hint.get_style_context().add_class("snap-hint")
    box.pack_start(hint, False, False, 0)
    box.show_all()
    return box


def _hover_snap(btn, win, after=None):
    """Rest the pointer on ▢ (or right-click it): the layout panel drops down."""
    timer, pop = [None], [None]

    def open_panel(*_):
        timer[0] = None
        if pop[0] and pop[0].get_visible():
            return False
        c = _client(win)
        if c.get("address") and (win.get_allocated_width() < 470 or win.get_allocated_height() < 380):
            # a GTK 3 popover can't take clicks outside a small window: show the panel on the overlay
            x, y = btn.translate_coordinates(win, btn.get_allocated_width() // 2, btn.get_allocated_height())
            ax, ay = c.get("at", [0, 0])
            subprocess.Popen(["luna-snap", "--address", c["address"], "--at", f"{ax + x},{ay + y}"],
                             start_new_session=True)
            if after:
                GLib.timeout_add(900, lambda: (after(), False)[1])
            return False
        p = Gtk.Popover(relative_to=btn, position=Gtk.PositionType.BOTTOM)
        p.get_style_context().add_class("luna-snap")
        p.add(snap_panel(lambda: _client(win).get("address"), lambda: (p.popdown(), after and after())))
        pop[0] = p
        p.popup()
        return False

    def enter(*_):
        if timer[0] is None:
            timer[0] = GLib.timeout_add(550, open_panel)

    def leave(*_):
        if timer[0] is not None:
            GLib.source_remove(timer[0]); timer[0] = None

    btn.connect("enter-notify-event", lambda *a: (enter(), False)[1])
    btn.connect("leave-notify-event", lambda *a: (leave(), False)[1])
    btn.connect("button-press-event", lambda w, ev: ev.button == 3 and (open_panel(), True)[1])
    btn.connect("clicked", lambda *a: leave())          # a click maximizes; no panel after it


def track_width(win, cb):
    """Call cb(width) when the window's width may have changed.
    GTK never allocates less than the window's minimum, so a split-screen tile narrower
    than that would only show a cut-off window: ask Hyprland how wide the tile really is."""
    pending, late, tried = [None], [None], [None]

    def check(is_late=False):
        if is_late:
            late[0] = None
        else:
            pending[0] = None
        w = win.get_allocated_width()
        tile = None
        try:
            out = subprocess.run(["hyprctl", "clients", "-j"], capture_output=True, text=True, timeout=1).stdout
            mine = [c for c in json.loads(out or "[]") if c.get("pid") == os.getpid()]
            mine = [c for c in mine if c.get("title") == win.get_title()] or mine
            if mine:
                tile = [int(v) for v in mine[0]["size"]]
                w = min(w, tile[0])
        except (OSError, ValueError, KeyError, subprocess.SubprocessError):
            pass
        cb(w)
        if tile and win.get_allocated_width() > tile[0] and tried[0] != (tile, win.get_allocated_width(), is_late):
            tried[0] = (tile, win.get_allocated_width(), is_late)       # ask once: a real minimum width stays
            # the content just got narrower: GTK keeps the old, too wide size until asked
            GLib.idle_add(lambda: (win.resize(*tile), False)[1])
        return False

    def poke(*_):
        if pending[0] is None:
            pending[0] = GLib.timeout_add(150, check)
        if late[0] is None:                      # and once more when a move / snap has settled
            late[0] = GLib.timeout_add(900, check, True)
        return False
    win.connect("size-allocate", poke)
    win.connect("configure-event", poke)
