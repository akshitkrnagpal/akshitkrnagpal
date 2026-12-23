# /// script
# requires-python = ">=3.10"
# dependencies = ["uharfbuzz"]
# ///
"""Draws the README project cards. Run: uv run cards/build.py

GitHub shows SVGs as plain images: no scripts, no web fonts, one link each.
So text is drawn as outlines, icons are inlined and motion is CSS only.
The markup itself is each scene's resting state; animation is added on top
when the viewer hasn't asked for reduced motion.
"""

import base64, math, re
from pathlib import Path
import uharfbuzz as hb

HERE = Path(__file__).parent
OUT = HERE.parent / "assets" / "cards"
W, WIDE, H = 416, 836, 120
PAD = 3  # transparent gutter, so cards sit apart when GitHub sets them inline


def _face(name):
    return hb.Face(hb.Blob.from_file_path(str(HERE / "fonts" / name)))


FACES = {
    "sans": _face("SofiaSans.ttf"),
    "cond": _face("SofiaSansExtraCondensed-800.ttf"),
    "mono": _face("IBMPlexMono-Medium.ttf"),
}


def n(v):
    return f"{v:.2f}".rstrip("0").rstrip(".") or "0"


def short(hundredths):
    s = n(hundredths / 100).replace("0.", ".", 1) if abs(hundredths) < 100 else n(hundredths / 100)
    return s if s[0] == "-" else " " + s


def text(x, y, s, size=14, fill="#000", font="sans", wght=500, anchor="start", cls="", track=0):
    f = hb.Font(FACES[font])
    if font == "sans":
        f.set_variations({"wght": wght})
    buf = hb.Buffer()
    buf.add_str(s)
    buf.guess_segment_properties()
    hb.shape(f, buf, {"kern": True, "liga": False})
    k = size / FACES[font].upem
    width = sum(p.x_advance * k + track for p in buf.glyph_positions) - track
    pen = x - {"start": 0, "middle": width / 2, "end": width}[anchor]
    d = []
    for g, p in zip(buf.glyph_infos, buf.glyph_positions):
        ox, oy = pen + p.x_offset * k, y - p.y_offset * k
        at = [0, 0]  # pen position in hundredths, so relative steps never drift

        def step(cmd, *pts, at=at, ox=ox, oy=oy):
            abs_pts = [(round((ox + a * k) * 100), round((oy - b * k) * 100)) for a, b in zip(pts[::2], pts[1::2])]
            nums = "".join(short(v) for q in abs_pts for v in (q[0] - at[0], q[1] - at[1]))
            at[:] = abs_pts[-1]
            d.append(cmd + nums.lstrip())

        fn = hb.DrawFuncs()
        fn.set_move_to_func(lambda a, b, _: (at.__setitem__(slice(None), [0, 0]), step("M", a, b)))
        fn.set_line_to_func(lambda a, b, _: step("l", a, b))
        fn.set_quadratic_to_func(lambda a, b, c, e, _: step("q", a, b, c, e))
        fn.set_cubic_to_func(lambda a, b, c, e, g, h, _: step("c", a, b, c, e, g, h))
        fn.set_close_path_func(lambda _: d.append("z"))
        f.draw_glyph(g.codepoint, fn, None)
        pen += p.x_advance * k + track
    c = f' class="{cls}"' if cls else ""
    return f'<path{c} fill="{fill}" d="{"".join(d)}"/>'


def rect(x, y, w, h, r=0, fill="#fff", extra=""):
    return f'<rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}" rx="{n(r)}" fill="{fill}" {extra}/>'


def circle(x, y, r, fill, extra=""):
    return f'<circle cx="{n(x)}" cy="{n(y)}" r="{n(r)}" fill="{fill}" {extra}/>'


def g(inner, cls="", x=0, y=0):
    """Position with the attribute, animate with the class, so neither overrides the other."""
    if cls:
        inner = f'<g class="{cls}">{inner}</g>'
    return f'<g transform="translate({n(x)} {n(y)})">{inner}</g>' if x or y else inner


def hidden(inner, cls, x=0, y=0):
    """A group that only shows while animating."""
    return g(inner, cls, x, y).replace(f'<g class="{cls}"', f'<g opacity="0" class="{cls}"', 1)


def line(d, stroke, w=2, extra=""):
    return f'<path d="{d}" fill="none" stroke="{stroke}" stroke-width="{n(w)}" stroke-linecap="round" stroke-linejoin="round" {extra}/>'


def tick(x, y, s, stroke, w=2):
    return line(f"M{n(x - s)} {n(y)}l{n(s * 0.75)} {n(s * 0.75)}l{n(s * 1.3)} {n(-s * 1.5)}", stroke, w)


def icon(name, x, y, size, ring="#0002"):
    data = base64.b64encode((HERE / "icons" / f"{name}.png").read_bytes()).decode()
    r = size * 0.24
    return (
        f'<clipPath id="ic"><rect x="{x}" y="{y}" width="{size}" height="{size}" rx="{n(r)}"/></clipPath>'
        f'<image href="data:image/png;base64,{data}" x="{x}" y="{y}" width="{size}" height="{size}" clip-path="url(#ic)"/>'
        f'<rect x="{x + 0.5}" y="{y + 0.5}" width="{size - 1}" height="{size - 1}" rx="{n(r)}" fill="none" stroke="{ring}"/>'
    )


def card(slug, title, lines, bg, ink, scene, css, start, w=W, soft=None, defs="", edge="#0000001f", ring="#0002", file=None):
    """Text on the left, scene on the right.

    `start` is how many seconds into its loop the card begins, so the page opens
    on finished scenes instead of empty ones and the cards don't reset together.
    """
    top = 16 if len(lines) == 2 else 26
    body = scene + icon(slug, 18, top, 36, ring) + text(64, top + 28, title, 31, ink, "cond")
    for i, copy in enumerate(lines):
        body += text(18, top + 60 + i * 18.5, copy, 14.5, soft or ink)
    css = re.sub(r"\s+", " ", css)
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w + 2 * PAD}" height="{H + 2 * PAD}" viewBox="{-PAD} {-PAD} {w + 2 * PAD} {H + 2 * PAD}" role="img" aria-label="{title}: {" ".join(lines)}">'
        f"<style>@media (prefers-reduced-motion:no-preference){{*{{animation-delay:-{start}s!important}}{css}}}</style>"
        f'<defs><clipPath id="card"><rect width="{w}" height="{H}" rx="18"/></clipPath>{defs}</defs>'
        f'<g clip-path="url(#card)"><rect width="{w}" height="{H}" fill="{bg}"/>{body}</g>'
        f'<rect x=".5" y=".5" width="{w - 1}" height="{H - 1}" rx="17.5" fill="none" stroke="{edge}"/></svg>'
    )
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{file or slug}.svg").write_text(svg)


SHADOW = (
    '<filter id="sh" x="-20%" y="-20%" width="140%" height="160%"><feDropShadow dx="0" dy="6" stdDeviation="8" flood-color="{}" flood-opacity="{}"/></filter>'
)
CURSOR = '<path d="M0 0V17.5L4.3 13.6L7 19.8L10 18.5L7.3 12.5H13Z" fill="#111" stroke="#fff" stroke-width="1.5" stroke-linejoin="round"/>'


def toolstile(wide):
    ink, bg, dark, green, amber, red = "#1636B8", "#1F43DB", "#0C2189", "#7DF0B0", "#FFC24B", "#FF6A5B"
    if wide:
        gate, left, right, ms, start_x = 574, 566, 584, 12, 420
        tools = ("list_issues", "merge_pull_request", "execute_sql")
        cw = 80
    else:
        gate, left, right, ms, start_x = 305, 297, 313, 11, 204
        tools = ("list_issues", "merge_pr", "execute_sql")
        cw = 78
    ys = (13, 47, 81)

    def chip(l, w, f, c):
        return rect(0, 0, w, 26, 8, f) + text(w / 2, 17.8, l, 13, c, wght=700, anchor="middle")

    s = "".join(line(f"M{start_x if not wide else 412} {y + 13}H{W if not wide else 740}", "#5E7BF2", 2, 'stroke-dasharray="1 7"') for y in ys)
    W_ = [16 + len(t) * ms * 0.6 for t in tools]
    for k, (t, kind, y) in enumerate(zip(tools, ("ok", "ask", "no"), ys)):
        s += rect(gate - 4, y - 3, 8, 32, 4, dark)
        s += g(
            rect(gate - 2, y - 1, 4, 28, 2, red if kind == "no" else green) + (hidden(rect(gate - 2, y - 1, 4, 28, 2, amber), "wait") if kind == "ask" else ""),
            f"bar-{kind}",
        )
        s += g(rect(0, 0, W_[k], 26, 8, "#fff") + text(8, 17, t, ms, ink, "mono"), f"p-{kind}", left - W_[k] if kind == "no" else right, y)
        if wide:
            s += g(chip(("Cursor", "Claude Code", "Codex")[k], 92, dark, "#fff"), "", 320, y) + g(
                chip(("Linear", "GitHub", "Supabase")[k], 78, dark, "#fff" if kind != "no" else "#8FA3F5"), "", 740, y
            )
    s += g(chip("Allowed", cw, green, "#063B22"), "allow", left - cw, ys[0]) + g(chip("Approved", cw, green, "#063B22"), "yes", left - cw, ys[1])
    s += hidden(chip("Approve?", cw, amber, "#3A2500"), "askb", right, ys[1]) + g(chip("Blocked", cw, red, "#3D0701"), "blk", right, ys[2])
    s += hidden(CURSOR, "cur", right + cw - 22, ys[1] + 13)
    d = [(right if i < 2 else left - W_[2]) - start_x for i in range(3)]
    w8 = right - (left - W_[1])
    css = f"""
    .p-ok{{animation:ok 8s cubic-bezier(.45,0,.35,1) infinite}}.p-ask{{animation:ask 8s cubic-bezier(.45,0,.35,1) infinite}}.p-no{{animation:no 8s infinite}}
    .allow{{animation:allow 8s infinite}}.askb{{animation:askb 8s infinite}}.yes{{animation:yes 8s infinite}}.blk{{animation:blk 8s infinite}}
    .bar-ok,.bar-ask{{transform-box:fill-box;transform-origin:top;animation:8s infinite}}.bar-ok{{animation-name:bok}}.bar-ask{{animation-name:bask}}.wait{{animation:wait 8s infinite}}
    .cur{{animation:cur 8s cubic-bezier(.4,0,.2,1) infinite}}
    @keyframes ok{{0%{{transform:translateX(-{d[0]}px);opacity:0}}4%{{transform:translateX(-{d[0]}px);opacity:1}}18%,94%{{transform:none;opacity:1}}100%{{transform:none;opacity:0}}}}
    @keyframes ask{{0%,8%{{transform:translateX(-{d[1]}px);opacity:0}}12%{{transform:translateX(-{d[1]}px);opacity:1}}20%,55%{{transform:translateX(-{w8}px);opacity:1}}66%,94%{{transform:none;opacity:1}}100%{{transform:none;opacity:0}}}}
    @keyframes no{{0%,14%{{transform:translateX(-{d[2]}px);opacity:0}}18%{{transform:translateX(-{d[2]}px);opacity:1}}26%{{transform:translateX(5px)}}29%,94%{{transform:none;opacity:1}}100%{{transform:none;opacity:0}}}}
    @keyframes bok{{0%,5%{{transform:none}}8%,17%{{transform:scaleY(.1)}}22%,100%{{transform:none}}}}
    @keyframes bask{{0%,53%{{transform:none}}56%,65%{{transform:scaleY(.1)}}70%,100%{{transform:none}}}}
    @keyframes wait{{0%,51%{{opacity:1}}53%,96%{{opacity:0}}100%{{opacity:1}}}}
    @keyframes allow{{0%,20%{{opacity:0}}24%,94%{{opacity:1}}100%{{opacity:0}}}}
    @keyframes yes{{0%,65%{{opacity:0}}69%,94%{{opacity:1}}100%{{opacity:0}}}}
    @keyframes askb{{0%,22%{{opacity:0}}26%,50%{{opacity:1}}53%,100%{{opacity:0}}}}
    @keyframes blk{{0%,28%{{opacity:0}}32%,94%{{opacity:1}}100%{{opacity:0}}}}
    @keyframes cur{{0%,28%{{opacity:0;transform:translate(26px,40px)}}32%{{opacity:1;transform:translate(26px,40px)}}43%,46%{{opacity:1;transform:none}}48%{{opacity:1;transform:scale(.86)}}50%{{opacity:1;transform:none}}56%,100%{{opacity:0;transform:none}}}}
    """
    card(
        "toolstile",
        "Toolstile",
        ["Access control for coding agents' MCP tools"] if wide else ["Access control for coding", "agents' MCP tools"],
        bg,
        "#fff",
        s,
        css,
        5.6,
        w=WIDE if wide else W,
        soft="#DCE4FF",
        file=None if wide else "toolstile-compact",
    )


def offerkit():
    deep, mint = "#0B4A3C", "#A9E8CF"
    r = rect(0, -20, 106, 170, 6, "#fff", 'filter="url(#sh)"') + text(12, 27, "Cart", 13, "#4A6159") + text(94, 27, "$50", 13, deep, "mono", anchor="end")
    r += g(text(12, 47, "10% off", 13, "#0E7A5C", wght=650) + text(94, 47, "-$5", 13, "#0E7A5C", "mono", anchor="end"), "disc")
    r += line("M12 58H94", "#C8D8D2", 1.5, 'stroke-dasharray="3 5"') + text(12, 94, "Total", 14, deep, wght=700)
    r += g(text(94, 97, "$45", 34, deep, "cond", anchor="end"), "new") + hidden(text(94, 97, "$50", 34, deep, "cond", anchor="end"), "old")
    s = g(r, "", 298, 0)
    t = (
        '<path d="M9 0H84A6 6 0 0 0 96 0H99A9 9 0 0 1 108 9V49A9 9 0 0 1 99 58H96A6 6 0 0 0 84 58H9A9 9 0 0 1 0 49V9A9 9 0 0 1 9 0Z" fill="#0E8C69"/>'
        + line("M90 12V48", mint, 2, 'stroke-dasharray="1 6"')
        + text(12, 39, "10% off", 27, "#fff", "cond")
    )
    s += f'<g transform="translate(186 36) rotate(-8 54 29) scale(.96)">{g(t, "tick")}</g>'
    css = """
    .tick{transform-box:fill-box;transform-origin:center;animation:tick 6.5s cubic-bezier(.3,0,.2,1) infinite}
    .disc{animation:disc 6.5s infinite}.old{animation:old 6.5s infinite}.new{transform-box:fill-box;transform-origin:right bottom;animation:new 6.5s infinite}
    @keyframes tick{0%{opacity:0;transform:translate(-14px,96px) rotate(-14deg)}12%,24%{opacity:1;transform:none}30%{transform:translate(14px,-3px) rotate(4deg)}37%,92%{opacity:1;transform:none}100%{opacity:0;transform:translate(-14px,96px) rotate(-14deg)}}
    @keyframes disc{0%,30%{opacity:0;transform:translateX(-8px)}35%,95%{opacity:1;transform:none}100%{opacity:0}}
    @keyframes old{0%,37%{opacity:1}39%,97%{opacity:0}100%{opacity:1}}
    @keyframes new{0%,37%{opacity:0;transform:scale(1.3)}43%,95%{opacity:1;transform:none}98%,100%{opacity:0}}"""
    card(
        "offerkit",
        "OfferKit",
        ["Self-hostable coupons,", "loyalty and referrals"],
        mint,
        "#06362B",
        s,
        css,
        2.9,
        soft="#0F4B3D",
        defs=SHADOW.format("#0b4a3c", ".2"),
    )


def porch():
    warm = "#FFC46B"
    cx = 310
    defs = f'<radialGradient id="glow" cx="{cx}" cy="38" r="130" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="{warm}" stop-opacity=".6"/><stop offset=".45" stop-color="{warm}" stop-opacity=".16"/><stop offset="1" stop-color="{warm}" stop-opacity="0"/></radialGradient><clipPath id="slot"><rect x="{cx + 7}" y="92" width="50" height="19"/></clipPath>'
    s = (
        g(f'<rect width="{W}" height="{H}" fill="url(#glow)"/>', "lamp")
        + line(f"M{cx - 88} 54L{cx} 16L{cx + 88} 54", "#F4F1EC", 7)
        + circle(cx, 37, 4.5, "#FFE2B0")
    )
    s += (
        rect(cx - 78, 54, 156, 32, 16, "#F4F1EC")
        + circle(cx - 62, 70, 4.5, "#1F9D61")
        + text(cx + 8, 74.8, "web.localhost", 14.5, "#1C1B1A", "mono", anchor="middle")
    )
    s += text(cx + 2, 106, "on port", 13, "#C9C3BA", anchor="end")
    s += (
        '<g clip-path="url(#slot)">'
        + g("".join(text(cx + 8, 106 + i * 19, p, 13, warm, "mono") for i, p in enumerate(["3000", "5173", "8080", "4321", "3000"])), "roll")
        + "</g>"
    )
    css = ".roll{animation:roll 10s cubic-bezier(.7,0,.2,1) infinite}.lamp{animation:lamp 10s ease-in-out infinite}@keyframes roll{0%,20%{transform:none}25%,45%{transform:translateY(-19px)}50%,70%{transform:translateY(-38px)}75%,95%{transform:translateY(-57px)}100%{transform:translateY(-76px)}}@keyframes lamp{0%,100%{opacity:.75}50%{opacity:1}}"
    card(
        "porch",
        "Porch",
        ["Stable named URLs", "for local dev servers"],
        "#1D1B19",
        "#F4F1EC",
        s,
        css,
        0,
        soft="#C9C3BA",
        defs=defs,
        edge="#ffffff24",
        ring="#fff3",
    )


def unmissed():
    navy, orange = "#0E1428", "#FF8A1F"
    b = (HERE / "icons" / "unmissed.svg").read_text()
    art = b[b.index('<g transform="translate(199.00') : b.rindex("</g></svg>")]
    art = art.replace('fill="#F5F1E8" class="beak"', f'fill="{navy}"')
    art = re.sub(r'<circle cx="949.9"[^>]*/>', "", art)
    k = 0.25
    ox, oy = -12, -40
    s = f'<g transform="translate({W} 0) scale(-1 1) translate({ox} {oy}) scale({k}) translate(-430 -400)">{art}</g>'
    bx, by = W - (ox + (949.9 - 430) * k), oy + (963.5 - 400) * k
    s += g(circle(0, 0, 14, orange), "ball", bx, by)

    def pill(y, inner, cls, hid=False):
        return (hidden if hid else g)(inner, cls, 196, y)

    s += pill(25, circle(6, 8, 4.5, "#168A52") + text(17, 12.5, "App is back", 13.5, navy, wght=650), "on") + pill(
        25, circle(6, 8, 4.5, "#D43B2A") + text(17, 12.5, "App is down", 13.5, navy, wght=650), "off", True
    )
    s += pill(
        50,
        rect(0, 0, 88, 28, 9, "#fff") + circle(16, 14, 7.5, "#168A52") + tick(15.7, 14.2, 3, "#fff", 1.8) + text(29, 18.6, "3 sent", 13.5, navy, wght=650),
        "sent",
    )
    for i in (1, 2, 3):
        s += pill(
            50,
            rect(0, 0, 88, 28, 9, "#fff")
            + circle(16, 14, 7.5, "#FFE3C4")
            + rect(13.2, 10.8, 2, 6.4, 1, "#B65300")
            + rect(16.9, 10.8, 2, 6.4, 1, "#B65300")
            + text(29, 18.6, f"{i} held", 13.5, navy, wght=650),
            f"h h{i}",
            True,
        )
    up = "translate(-14px,-130px)"
    css = f""".off{{animation:off 8s infinite}}.on{{animation:on 8s infinite}}.sent{{animation:sent 8s infinite}}.h{{animation:8s infinite}}.h1{{animation-name:h1}}.h2{{animation-name:h2}}.h3{{animation-name:h3}}.ball{{animation:ball 8s cubic-bezier(.3,0,.3,1) infinite}}
    @keyframes off{{0%,56%{{opacity:1}}58%,98%{{opacity:0}}100%{{opacity:1}}}}@keyframes on{{0%,56%{{opacity:0}}58%,98%{{opacity:1}}100%{{opacity:0}}}}
    @keyframes h1{{0%,8%{{opacity:0}}10%,21%{{opacity:1}}22%,100%{{opacity:0}}}}@keyframes h2{{0%,21%{{opacity:0}}22%,33%{{opacity:1}}34%,100%{{opacity:0}}}}@keyframes h3{{0%,33%{{opacity:0}}34%,63%{{opacity:1}}64%,100%{{opacity:0}}}}
    @keyframes sent{{0%,63%{{opacity:0}}64%,97%{{opacity:1}}100%{{opacity:0}}}}
    @keyframes ball{{0%{{transform:{up}}}7%,10%{{transform:none}}10.1%{{transform:{up}}}19%,22%{{transform:none}}22.1%{{transform:{up}}}31%,99.9%{{transform:none}}100%{{transform:{up}}}}}"""
    card("unmissed", "Unmissed", ["The open-source", "webhook inbox"], "#F5EBD8", navy, s, css, 5.7, soft="#3B4058")


def edgepush():
    cx, cy = 228, 60
    s = "".join(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#000" stroke-opacity="{o}" stroke-width="1.5"/>' for r, o in ((32, 0.3), (46, 0.16)))
    s += "".join(hidden('<circle r="30" fill="none" stroke="#000" stroke-width="2"/>', f"ring g{i}", cx, cy) for i in range(2))
    a, b = f"M{cx} {cy}C262 60 258 34 288 34", f"M{cx} {cy}C262 60 258 86 288 86"
    s += (
        line(a, "#000", 2)
        + line(b, "#000", 2)
        + "".join(hidden(circle(0, 0, 4.5, "#fff"), f"pk k{i}") for i in range(2))
        + g(circle(cx, cy, 17, "#000"), "core")
    )
    for y, who in ((11, "iOS"), (63, "Android")):
        s += rect(288, y, 150, 46, 12, "#000") + g(
            rect(294, y + 6, 150, 34, 7, "#fff")
            + text(303, y + 20.5, "New order #4271", 12.5, "#000", wght=700)
            + text(303, y + 34, f"Sent to {who}", 11.5, "#4A4A4A"),
            "nt",
        )
    css = f""".ring{{animation:ring 5s ease-out infinite}}.g1{{animation-delay:-1.85s!important}}.core{{transform-box:fill-box;transform-origin:center;animation:core 5s infinite}}
    .pk{{animation:5s cubic-bezier(.4,0,.6,1) infinite pk;offset-rotate:0deg}}.k0{{offset-path:path("{a}")}}.k1{{offset-path:path("{b}")}}.nt{{animation:nt 5s cubic-bezier(.2,.9,.3,1) infinite}}
    @keyframes pk{{0%,8%{{offset-distance:0%;opacity:0}}9%{{opacity:1}}30%{{offset-distance:100%;opacity:1}}31%,100%{{offset-distance:100%;opacity:0}}}}
    @keyframes ring{{0%,10%{{transform:scale(.6);opacity:.7}}50%,100%{{transform:scale(1.6);opacity:0}}}}@keyframes core{{0%,6%{{transform:none}}11%{{transform:scale(1.18)}}20%,100%{{transform:none}}}}
    @keyframes nt{{0%,29%{{opacity:0;transform:translateX(20px)}}38%,93%{{opacity:1;transform:none}}100%{{opacity:0;transform:none}}}}"""
    card("edgepush", "EdgePush", ["Open-source Expo Push", "on Cloudflare Workers"], "#FF6B1A", "#000", s, css, 2.2, soft="#2B0E00", ring="#0000")


def promptlens():
    ink, coral, green = "#3A120A", "#E5402A", "#2F9E6B"
    fails = {3, 12, 13, 16, 17, 23, 26, 27, 28, 36, 37, 47}
    both = {0, 29, 41}
    x0, y0, d = 222, 24, 18.4
    s = ""
    for i in range(50):
        c, r = i % 10, i // 10
        x, y = x0 + c * d, y0 + r * 18
        s += (
            circle(x, y, 5.5, "none", 'stroke="#B98A7D" stroke-width="2"')
            if i in both
            else circle(x, y, 6.5, green) + (g(circle(x, y, 6.5, coral), f"f c{c}") if i in fails else "")
        )
    s += g(circle(0, 0, 31, "#fff", f'fill-opacity=".14" stroke="{ink}" stroke-width="6"') + line("M23 23L41 41", ink, 9), "lens", 340, 54)
    css = ".f{animation:6.5s infinite}.lens{animation:lens 6.5s cubic-bezier(.45,0,.4,1) infinite}@keyframes lens{0%{opacity:0;transform:translate(-120px,4px)}6%{opacity:1}42%{transform:translate(110px,-4px)}58%,90%{opacity:1;transform:none}96%{opacity:0;transform:none}100%{opacity:0;transform:translate(-120px,4px)}}"
    for c in sorted({i % 10 for i in fails}):
        p = (x0 + c * d - 220) / 230
        t = 42 * (0.5 - math.sin(math.asin(1 - 2 * p) / 3))
        css += f".c{c}{{animation-name:c{c}}}@keyframes c{c}{{0%,{n(t)}%{{opacity:0}}{n(t + 2)}%,92%{{opacity:1}}97%,100%{{opacity:0}}}}"
    card("promptlens", "PromptLens", ["Evals and observability", "for LLMs and agents"], "#FFDDD0", ink, s, css, 3.8, soft="#6B3226")


def hookbell():
    ink, d = "#0D0B24", 52
    s = ""
    for i, (t, b, c, sym) in enumerate(
        [
            ("New signup", "jess@startup.io", "#1FA85B", "+"),
            ("Payment received", "$49.00 from Acme", "#1668E3", "$"),
            ("Plan canceled", "tom@saasco.io", "#D43B2A", "-"),
        ]
    ):
        age = 2 - i
        e = rect(0, 0, 200, 46, 13, "#fff", 'filter="url(#sh)"') + rect(9, 9, 28, 28, 8, c)
        e += (
            text(23, 29, "$", 17, "#fff", wght=750, anchor="middle")
            if sym == "$"
            else line("M17.5 23H28.5" + ("M23 17.5V28.5" if sym == "+" else ""), "#fff", 2.6)
        )
        e += text(47, 20.5, t, 14, ink, wght=720) + text(47, 36.5, b, 13, "#4B4966")
        s += (hidden if age == 2 else g)(e, f"n n{i}", 200, 11 + age * d)
    css = f""".n{{animation:9s cubic-bezier(.2,.9,.25,1) infinite}}.n0{{animation-name:n0}}.n1{{animation-name:n1}}.n2{{animation-name:n2}}
    @keyframes n0{{0%,4%{{opacity:0;transform:translateY(-{2 * d + 28}px)}}9%,36%{{opacity:1;transform:translateY(-{2 * d}px)}}41%,62%{{opacity:1;transform:translateY(-{d}px)}}67%,100%{{opacity:0;transform:none}}}}
    @keyframes n1{{0%,36%{{opacity:0;transform:translateY(-{d + 28}px)}}41%,62%{{opacity:1;transform:translateY(-{d}px)}}67%,95%{{opacity:1;transform:none}}100%{{opacity:0;transform:none}}}}
    @keyframes n2{{0%,62%{{opacity:0;transform:translateY(-28px)}}67%,95%{{opacity:1;transform:none}}100%{{opacity:0;transform:none}}}}"""
    card(
        "hookbell",
        "HookBell",
        ["Push notifications", "for your webhooks"],
        "#8C86FF",
        ink,
        s,
        css,
        6.1,
        soft="#241F55",
        defs=SHADOW.format("#1a1550", ".28"),
        ring="#0000",
    )


toolstile(wide=True)
toolstile(wide=False)
for draw in (offerkit, porch, unmissed, edgepush, promptlens, hookbell):
    draw()
for f in sorted(OUT.glob("*.svg")):
    print(f"{f.stat().st_size / 1024:6.1f} KB  {f.name}")
