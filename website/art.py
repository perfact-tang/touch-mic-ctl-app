"""Small inline icons and original TouchMic product illustration."""

PATHS = {
 "globe": '<circle cx="12" cy="12" r="9.5"/><ellipse cx="12" cy="12" rx="4.4" ry="9.5"/><path d="M2.5 12h19"/>',
 "down": '<path d="m6 9 6 6 6-6"/>',
 "arrow": '<path d="M4 12h16m-6-6 6 6-6 6"/>',
 "up": '<path d="M12 20V4m-6 6 6-6 6 6"/>',
 "get": '<path d="M12 3v12m-5-5 5 5 5-5M3 15v4a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-4"/>',
 "menu": '<path d="M3 7h18M3 17h18"/>',
 "android": '<path fill="currentColor" stroke="none" fill-rule="evenodd" d="M.7 18a11.4 11.4 0 0 1 22.6 0ZM7 12a1 1 0 1 0 .01 2A1 1 0 1 0 7 12Zm10 0a1 1 0 1 0 .01 2A1 1 0 1 0 17 12Z"/><path d="M7 9 4 4m13 5 3-5" stroke-width="1.3"/>',
 "bt": '<path d="m6 6 12 12-6 4V2l6 4L6 18" stroke-width="2.3"/>',
 "gear": '<path d="m10 2-.5 2.3-2 .9-2.2-1.1-2.6 4.3 1.9 1.7v3.8l-1.9 1.7 2.6 4.3 2.2-1.1 2 .9L10 22h4l.5-2.3 2-.9 2.2 1.1 2.6-4.3-1.9-1.7v-3.8l1.9-1.7-2.6-4.3-2.2 1.1-2-.9L14 2Z" fill="currentColor" stroke="none"/><circle cx="12" cy="12" r="4" fill="#121416" stroke="none"/>',
 "gesture": '<path d="M5 10a5 5 0 1 1 9 0m-6 5V7a1.5 1.5 0 0 1 3 0v5l6 1a3 3 0 0 1 2 3l-1 6h-9l-5-6q-1-3 1-2l3 2"/>',
 "touch": '<path d="M5 12.5V5a1.8 1.8 0 0 1 3.6 0v6-8a1.8 1.8 0 1 1 3.6 0v8-6a1.8 1.8 0 1 1 3.6 0v7-4a1.8 1.8 0 0 1 3.6 0v7a7 7 0 0 1-7 7h-1c-2.5 0-4-1.3-5.6-3.4l-4.2-6a1.9 1.9 0 0 1 3.1-2.1L7 14"/>',
 "mic": '<rect x="9" y="2" width="6" height="13" rx="3"/><path d="M5 10v1.5a7 7 0 0 0 14 0V10m-7 9v3m-4 0h8"/>',
 "mute": '<path d="M10 3a3 3 0 0 1 5 2v5M9 9v3a3 3 0 0 0 4.5 2.6M5 10v2a7 7 0 0 0 12 5m1.5-3a8 8 0 0 0 .5-4m-7 9v3M2 2l20 20" stroke-width="2.3"/>',
 "keyboard": '<rect x="1" y="5" width="22" height="14" rx="3"/><path d="M5 9h.1M8.5 9h.1M12 9h.1M15.5 9h.1M19 9h.1M5 12h.1M8.5 12h.1M12 12h.1M15.5 12h.1M19 12h.1M8 15.5h8"/>',
 "command": '<path d="M8 8H5a3 3 0 1 1 3-3v14a3 3 0 1 1-3-3h14a3 3 0 1 1-3 3V5a3 3 0 1 1 3 3Z"/>',
 "copy": '<rect x="8" y="8" width="13" height="13" rx="2"/><path d="M15 5V4a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h1"/>',
 "paste": '<rect x="8" y="2" width="8" height="4" rx="1"/><path d="M8 4H5a1 1 0 0 0-1 1v15a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1V5a1 1 0 0 0-1-1h-3M8 11h8m-8 4h6"/>',
 "delete": '<path d="M8 5h14v14H8l-6-7ZM12 9l6 6m-6 0 6-6"/>',
 "enter": '<path d="M21 5v9H3m6-6-6 6 6 6"/>',
 "apple": '<path stroke="none" fill="currentColor" d="M17.3 1c.3 2.6-2 5.3-4.8 5.2C12.4 3.6 14.5 1.3 17.3 1ZM20.8 8.6c-3.3 1.8-3.4 6.7.7 8.4-1.1 3-3.3 6.2-5.3 6.1-1.6-.1-2.2-.9-4-.9-1.7 0-2.7 1-4.2 1-2.4 0-5.9-5.5-5.9-10.4 0-4.3 2.8-6.4 5.8-6.4 1.7 0 3.3 1.2 4.3 1.2 1.1 0 2.9-1.3 4.8-1.3 1.6 0 3 .7 3.8 2.3Z"/>',
 "windows": '<path stroke="none" fill="currentColor" d="M1 1h10v10H1zm12 0h10v10H13zM1 13h10v10H1zm12 0h10v10H13z"/>',
 "ubuntu": '<circle cx="12" cy="12" r="7.2" stroke-width="3.2" stroke-dasharray="10.5 4.58" transform="rotate(18 12 12)"/><g stroke="none" fill="currentColor"><circle cx="22" cy="12" r="2"/><circle cx="7" cy="3.34" r="2"/><circle cx="7" cy="20.66" r="2"/></g>',
 "terminal": '<rect x="1" y="3" width="22" height="18" rx="3"/><path d="m5 8 4 4-4 4m7 0h6"/>',
 "signal": '<path d="M4 20v-3m5 3v-7m5 7V9m5 11V4" stroke-width="3"/>',
 "battery": '<rect x="1" y="7" width="20" height="10" rx="2"/><path d="M4 10h14v4H4zm19 1v2" fill="currentColor"/>'
}

def icon(name):
    return f'<svg class="icon {name}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.75" aria-hidden="true">{PATHS[name]}</svg>'

LOGO = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 36 36" class="logo" aria-hidden="true"><path d="M3 15v6M10.5 9v18M18 3v30M25.5 9v18M33 15v6" fill="none" stroke="#bef58b" stroke-width="4.5" stroke-linecap="round"/></svg>'

def phone(t):
    keys = [f'<span>{icon(symbol)}{label}</span>' for symbol,label in zip(("copy", "paste", "delete", "enter"), t["keys"])]
    keys.insert(2, f'<i>{icon("mute")}</i>')
    return f"""
    <div class="art" aria-hidden="true">
      <div class="phone">
        <div class="screen">
          <div class="status">9:41 <i></i>{icon("signal")}{icon("battery")}</div>
          <div class="toolbar">
            {icon("bt")}<div>MacBook Pro {icon("down")}<small>macOS · {t['connected']}</small></div>{icon("gesture")}{icon("gear")}
          </div>
          <div class="pad"><b>+</b><b>+</b><b>+</b><b>+</b>
            <div class="trace first"></div><div class="trace second"></div>
            <small>{t["hint"]}</small>
          </div>
          <div class="shortcuts">{''.join(keys)}</div>
          <div class="home"></div>
        </div>
      </div>
    </div>"""

def wave():
    # A band of curved contours that twist as they cross the page.
    paths = []
    for i in range(70):
        k = i/69
        paths.append(f'<path d="M0 {409-15*k:.1f} C260 {411+160*k:.1f} 365 {302-6*k:.1f} 504 {363+28*k:.1f} C680 {441+69*k:.1f} 731 {552-435*k:.1f} 904 {324-56*k:.1f} S1100 {421+285*k:.1f} 1305 {312+44*k:.1f} S1508 {338-351*k:.1f} 1690 {276-82*k:.1f}"/>')
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1690 740" preserveAspectRatio="none">
      <defs><linearGradient id="line">
        <stop offset="22%" stop-color="#74be43" stop-opacity="0"/>
        <stop offset="34%" stop-color="#75ad48" stop-opacity=".09"/>
        <stop offset="50%" stop-color="#affe72" stop-opacity=".65"/>
        <stop offset="67%" stop-color="#b6f676" stop-opacity=".15"/>
        <stop offset="80%" stop-color="#b6ff80" stop-opacity=".9"/>
        <stop offset="100%" stop-color="#7abd54" stop-opacity=".2"/>
      </linearGradient></defs><g fill="none" stroke="url(#line)" stroke-width=".85">{''.join(paths)}</g></svg>"""
