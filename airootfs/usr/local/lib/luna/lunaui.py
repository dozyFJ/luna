"""LUNA shared title bar for our GTK 3 apps (Files, Settings, Cleanup).

Hyprland draws no window frames, so our apps draw their own header:
    [icon  Title · subtitle]            [extra widgets] [⋮ menu] [▢] [✕]
Double-click the header to maximize. The ⋮ menu holds the app's options.

    import lunaui
    lunaui.titlebar(win, "Очистка", icon="user-trash-full",
                    menu=[("Проверить снова", win.rescan), None, ("О программе", about)])
"""
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk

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
    border-radius: 15px; border: none; box-shadow: none;
    background: transparent; background-image: none;
    font-family: "Symbols Nerd Font", "Nunito", sans-serif; font-size: 15px;
}
headerbar.luna-head .luna-wbtn:hover, headerbar.luna-head .luna-menu:hover,
headerbar.luna-head .luna-menu:checked { background: alpha(currentColor, 0.10); }
headerbar.luna-head .luna-wbtn.close:hover { background: #e5484d; color: #ffffff; }
"""

GLYPH = {"menu": "\U000F01D9", "max": "\U000F05AF", "restore": "\U000F05B2", "close": "\U000F05AD"}
_css_done = [False]


def _load_css():
    if _css_done[0]:
        return
    p = Gtk.CssProvider()
    p.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p,
                                             Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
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
    hb = Gtk.HeaderBar(show_close_button=False)
    hb.get_style_context().add_class("luna-head")
    hb.set_custom_title(Gtk.Box())       # the title sits on the left, not centred twice
    left = Gtk.Box(spacing=10)
    if icon:
        left.pack_start(Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.LARGE_TOOLBAR), False, False, 0)
    t = Gtk.Label(label=title, xalign=0)
    t.get_style_context().add_class("luna-title")
    left.pack_start(t, False, False, 0)
    s = Gtk.Label(label=sub or "", xalign=0)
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
    maxb = _btn(GLYPH["max"], "Развернуть", "luna-wbtn", lambda: _toggle_max(win))
    hb.pack_end(maxb)

    def on_state(w, ev):
        on = bool(ev.new_window_state & Gdk.WindowState.MAXIMIZED)
        maxb.set_label(GLYPH["restore"] if on else GLYPH["max"])
        maxb.set_tooltip_text("Свернуть в окно" if on else "Развернуть")
    win.connect("window-state-event", on_state)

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
    gw = win.get_window()
    if gw and gw.get_state() & Gdk.WindowState.MAXIMIZED:
        win.unmaximize()
    else:
        win.maximize()
