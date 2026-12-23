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
W, WIDE, H = 416, 836, 264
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
    return line(f"M{n(x-s)} {n(y)}l{n(s*.75)} {n(s*.75)}l{n(s*1.3)} {n(-s*1.5)}", stroke, w)


def icon(name, x, y, size, ring="#0002"):
    data = base64.b64encode((HERE / "icons" / f"{name}.png").read_bytes()).decode()
    r = size * 0.24
    return (
        f'<clipPath id="ic"><rect x="{x}" y="{y}" width="{size}" height="{size}" rx="{n(r)}"/></clipPath>'
        f'<image href="data:image/png;base64,{data}" x="{x}" y="{y}" width="{size}" height="{size}" clip-path="url(#ic)"/>'
        f'<rect x="{x+.5}" y="{y+.5}" width="{size-1}" height="{size-1}" rx="{n(r)}" fill="none" stroke="{ring}"/>'
    )


# Seconds into its loop each card starts, so the page opens on finished scenes
# instead of empty ones and the cards don't all reset together.
START = {"unmissed": 5.7, "toolstile": 5.6, "porch": 0, "portlessbar": 3, "offerkit": 2.9,
         "edgepush": 2.2, "hookbell": 6.1, "promptlens": 3.8, "zenseo": 3.6}


def card(slug, title, desc, bg, ink, scene, css="", w=W, edge="#0000001f", soft=None, defs="", ring="#0002", file=None):
    body = (
        scene
        + icon(slug, 22, 199, 44, ring)
        + text(79, 222.5, title, 34, ink, "cond")
        + text(79, 241, desc, 15.5, soft or ink, "sans", 500)
    )
    OUT.mkdir(parents=True, exist_ok=True)
    motion = f"<style>@media (prefers-reduced-motion:no-preference){{*{{animation-delay:-{START[slug]}s!important}}{re.sub(r'\s+', ' ', css)}}}</style>" if css else ""
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w+2*PAD}" height="{H+2*PAD}" viewBox="{-PAD} {-PAD} {w+2*PAD} {H+2*PAD}" role="img" aria-label="{title}: {desc}">'
        f'{motion}<defs><clipPath id="card"><rect width="{w}" height="{H}" rx="20"/></clipPath>{defs}</defs>'
        f'<g clip-path="url(#card)"><rect width="{w}" height="{H}" fill="{bg}"/>{body}</g>'
        f'<rect x=".5" y=".5" width="{w-1}" height="{H-1}" rx="19.5" fill="none" stroke="{edge}"/></svg>'
    )
    (OUT / f"{file or slug}.svg").write_text(svg)


SHADOW = '<filter id="sh" x="-20%" y="-20%" width="140%" height="160%"><feDropShadow dx="0" dy="6" stdDeviation="8" flood-color="{}" flood-opacity="{}"/></filter>'


def unmissed():
    navy, orange = "#0E1428", "#FF8A1F"
    bird = (HERE / "icons" / "unmissed.svg").read_text()
    art = bird[bird.index('<g transform="translate(199.00'):bird.rindex("</g></svg>")]
    art = art.replace('fill="#F5F1E8" class="beak"', f'fill="{navy}"')
    # The last circle is the event in the beak. Redraw it so it can move on its own.
    art = re.sub(r'<circle cx="949.9"[^>]*/>', "", art)
    s = f'<g transform="translate(-20 -26) scale(.345) translate(-430 -400)">{art}</g>'
    s += g(circle(0, 0, 21, orange), "ball", 159.4, 168.4)
    rows = ""
    for i, name in enumerate(("invoice.paid", "charge.succeeded", "customer.created")):
        y = 62 + i * 36
        rows += g(
            rect(0, 0, 192, 30, 9, "#fff")
            + text(12, 19.5, name, 12, navy, "mono")
            + g(circle(175, 15, 8.5, "#FFE3C4") + rect(171.7, 11.3, 2.4, 7.4, 1.2, "#B65300") + rect(175.9, 11.3, 2.4, 7.4, 1.2, "#B65300"), "held")
            + g(circle(175, 15, 8.5, "#168A52") + tick(174.7, 15.2, 3.4, "#fff", 1.9), f"sent s{i}"),
            f"row r{i}", 206, y)
    s += rows
    s += g(circle(214, 41, 4.5, "#168A52") + text(225, 45.5, "Your app is back", 14, navy, wght=650), "on")
    s += hidden(circle(214, 41, 4.5, "#D43B2A") + text(225, 45.5, "Your app is down", 14, navy, wght=650), "off")
    css = """
    .off{animation:off 8s infinite}.on{animation:on 8s infinite}
    .row{animation:8s cubic-bezier(.2,.9,.3,1) infinite}
    .r0{animation-name:r0}.r1{animation-name:r1}.r2{animation-name:r2}
    .sent{transform-box:fill-box;transform-origin:center;animation:8s infinite}
    .s0{animation-name:s0}.s1{animation-name:s1}.s2{animation-name:s2}
    .ball{animation:ball 8s cubic-bezier(.3,0,.3,1) infinite}
    @keyframes off{0%,52%{opacity:1}54%,96%{opacity:0}100%{opacity:1}}
    @keyframes on{0%,52%{opacity:0}54%,96%{opacity:1}100%{opacity:0}}
    @keyframes r0{0%,6%{opacity:0;transform:translate(-46px,60px) scale(.3)}12%,96%{opacity:1;transform:none}100%{opacity:0;transform:none}}
    @keyframes r1{0%,18%{opacity:0;transform:translate(-46px,30px) scale(.3)}24%,96%{opacity:1;transform:none}100%{opacity:0;transform:none}}
    @keyframes r2{0%,30%{opacity:0;transform:translate(-46px,0) scale(.3)}36%,96%{opacity:1;transform:none}100%{opacity:0;transform:none}}
    @keyframes s0{0%,57%{opacity:0;transform:scale(.4)}60%,100%{opacity:1;transform:none}}
    @keyframes s1{0%,62%{opacity:0;transform:scale(.4)}65%,100%{opacity:1;transform:none}}
    @keyframes s2{0%,67%{opacity:0;transform:scale(.4)}70%,100%{opacity:1;transform:none}}
    @keyframes ball{0%{transform:translate(20px,-210px)}5%,8%{transform:none}8.1%{transform:translate(20px,-210px)}17%,20%{transform:none}20.1%{transform:translate(20px,-210px)}29%,32%{transform:none}32.1%{transform:translate(20px,-210px)}41%,99.9%{transform:none}100%{transform:translate(20px,-210px)}}
    """
    card("unmissed", "Unmissed", "The open-source webhook inbox", "#F5EBD8", navy, s, css, soft="#3B4058")


def toolstile():
    ink, bg, dark, green, amber, red = "#1636B8", "#1F43DB", "#0C2189", "#7DF0B0", "#FFC24B", "#FF6A5B"
    gate, left, right = 418, 404, 446
    # Each agent asks for one tool; its rule decides whether the call gets through.
    lanes = [("Cursor", "list_issues", "Linear", "ok", 20), ("Claude Code", "merge_pull_request", "GitHub", "ask", 68), ("Codex", "execute_sql", "Supabase", "no", 116)]

    def chip(label, w, fill, color):
        return rect(0, 0, w, 36, 11, fill) + text(w / 2, 23.5, label, 15.5, color, wght=700, anchor="middle")

    s = "".join(line(f"M134 {y+18}H718", "#5E7BF2", 2, 'stroke-dasharray="1 7"') for *_, y in lanes)
    for agent, tool, app, kind, y in lanes:
        s += rect(gate - 5, y - 5, 10, 46, 5, dark)
        s += g(rect(gate - 3, y - 2, 6, 40, 3, red if kind == "no" else green) + (hidden(rect(gate - 3, y - 2, 6, 40, 3, amber), "wait") if kind == "ask" else ""), f"bar-{kind}")
        w = 24 + len(tool) * 8.4
        s += g(rect(0, 0, w, 36, 11, "#fff") + text(12, 23, tool, 14, ink, "mono"), f"p-{kind}", left - w if kind == "no" else right, y)
        s += g(chip(agent, 112, dark, "#fff"), "", 22, y)
        s += g(chip(app, 96, dark, "#fff" if kind != "no" else "#8FA3F5"), "", 718, y)
    s += g(chip("Allowed", 84, green, "#063B22"), "allow", left - 84, 20)
    s += g(chip("Approved", 92, green, "#063B22"), "yes", left - 92, 68)
    s += hidden(chip("Waiting", 84, amber, "#3A2500"), "askb", right, 68)
    s += g(chip("Blocked", 84, red, "#3D0701"), "blk", right, 116)
    # The approval prompt
    sheet = rect(0, 0, 368, 70, 16, "#fff", 'filter="url(#sh)"') + text(18, 30, "Merge pull request #54?", 16.5, "#0B1B5E", wght=720)
    sheet += g(text(18, 51, "Claude Code can go ahead", 14.5, "#48537F"), "done")
    sheet += hidden(text(18, 51, "Claude Code is waiting", 14.5, "#48537F"), "btns")
    sheet += g(circle(259, 35, 10, "#168A52") + tick(258.7, 35.3, 4, "#fff", 2.2) + text(275, 40, "Approved", 15.5, "#126B41", wght=700), "done")
    sheet += hidden(
        rect(212, 19, 56, 32, 10, "#E4E9FB") + text(240, 40, "Deny", 15, ink, wght=700, anchor="middle")
        + g(rect(276, 19, 78, 32, 10, "#168A52") + text(315, 40, "Approve", 15, "#fff", wght=700, anchor="middle"), "press"), "btns")
    s += g(sheet, "sheet", right, 174)
    s += hidden('<path d="M0 0V17.500L4.300 13.600L7 19.800L10 18.500L7.300 12.500H13Z" fill="#111" stroke="#fff" stroke-width="1.500" stroke-linejoin="round"/>', "cur", 764, 214)
    css = """
    .p-ok{animation:ok 8s cubic-bezier(.45,0,.35,1) infinite}
    .p-ask{animation:ask 8s cubic-bezier(.45,0,.35,1) infinite}
    .p-no{animation:no 8s cubic-bezier(.3,0,.3,1) infinite}
    .allow{animation:allow 8s infinite}.askb{animation:askb 8s infinite}.yes{animation:yes 8s infinite}
    .blk{transform-box:fill-box;transform-origin:left;animation:blk 8s infinite}
    .bar-ok,.bar-ask{transform-box:fill-box;transform-origin:top;animation:8s cubic-bezier(.4,0,.2,1) infinite}
    .bar-ok{animation-name:bok}.bar-ask{animation-name:bask}.wait{animation:wait 8s infinite}
    .sheet{animation:sheet 8s cubic-bezier(.2,.9,.25,1) infinite}.btns{animation:btns 8s infinite}.done{animation:done 8s infinite}
    .press{transform-box:fill-box;transform-origin:center;animation:press 8s infinite}.cur{animation:cur 8s cubic-bezier(.4,0,.2,1) infinite}
    @keyframes ok{0%{transform:translateX(-302px);opacity:0}4%{transform:translateX(-302px);opacity:1}20%,94%{transform:none;opacity:1}100%{transform:none;opacity:0}}
    @keyframes ask{0%,8%{transform:translateX(-302px);opacity:0}12%{transform:translateX(-302px);opacity:1}22%,55%{transform:translateX(-217px);opacity:1}67%,94%{transform:none;opacity:1}100%{transform:none;opacity:0}}
    @keyframes no{0%,14%{transform:translateX(-144px);opacity:0}18%{transform:translateX(-144px);opacity:1}28%{transform:translateX(7px)}31%,94%{transform:none;opacity:1}100%{transform:none;opacity:0}}
    @keyframes bok{0%,5%{transform:none}8%,18%{transform:scaleY(.1)}23%,100%{transform:none}}
    @keyframes bask{0%,53%{transform:none}56%,65%{transform:scaleY(.1)}70%,100%{transform:none}}
    @keyframes wait{0%,51%{opacity:1}53%,96%{opacity:0}100%{opacity:1}}
    @keyframes allow{0%,20%{opacity:0}24%,94%{opacity:1}100%{opacity:0}}
    @keyframes yes{0%,65%{opacity:0}69%,94%{opacity:1}100%{opacity:0}}
    @keyframes askb{0%,22%{opacity:0;transform:translateX(-8px)}26%,50%{opacity:1;transform:none}53%,100%{opacity:0;transform:none}}
    @keyframes blk{0%,28%{opacity:0;transform:scale(.6)}32%,94%{opacity:1;transform:none}100%{opacity:0}}
    @keyframes sheet{0%,25%{opacity:0;transform:translateY(40px)}32%,94%{opacity:1;transform:none}100%{opacity:0;transform:none}}
    @keyframes btns{0%,50%{opacity:1}52%,99%{opacity:0}100%{opacity:1}}
    @keyframes done{0%,50%{opacity:0}53%,99%{opacity:1}100%{opacity:0}}
    @keyframes press{0%,47%{transform:none}48.500%{transform:scale(.92)}50%,100%{transform:none}}
    @keyframes cur{0%,30%{opacity:0;transform:translate(50px,44px)}34%{opacity:1;transform:translate(50px,44px)}45%,47%{opacity:1;transform:none}48.500%{opacity:1;transform:scale(.88)}50%,54%{opacity:1;transform:none}60%,100%{opacity:0;transform:translate(24px,30px)}}
    """
    card("toolstile", "Toolstile", "Access control for coding agents' MCP tools", bg, "#fff", s, css, w=WIDE, soft="#DCE4FF", defs=SHADOW.format("#081a6b", ".35"))


def toolstile_compact():
    ink, bg = "#1636B8", "#1F43DB"
    s = ""
    lanes = [("list_issues", "ok", 28), ("merge_pull_request", "ask", 74), ("execute_sql", "no", 120)]
    for _, kind, y in lanes:
        s += line(f"M0 {y+16}H416", "#5E7BF2", 2, 'stroke-dasharray="1 7"')
    for name, kind, y in lanes:
        w = 20 + len(name) * 7.25
        s += g(rect(0, 0, w, 32, 10, "#fff") + text(10, 20.5, name, 12, ink, "mono"), f"p-{kind}", 246 if kind != "no" else 204 - w, y)
    # gate posts, one per lane
    for _, kind, y in lanes:
        s += rect(218, y - 7, 10, 46, 5, "#0C2189")
        s += g(rect(220, y - 4, 6, 40, 3, "#FF6A5B" if kind == "no" else "#7DF0B0") + (hidden(rect(220, y - 4, 6, 40, 3, "#FFC24B"), "wait") if kind == "ask" else ""), f"bar-{kind}")
    s += g(rect(0, 0, 92, 32, 10, "#7DF0B0") + text(46, 21, "Approved", 14.5, "#063B22", wght=700, anchor="middle"), "yes", 112, 74)
    s += hidden(rect(0, 0, 92, 32, 10, "#FFC24B") + text(46, 21, "Approve?", 14.5, "#3A2500", wght=700, anchor="middle"), "askb", 246, 74)
    s += g(rect(0, 0, 80, 32, 10, "#FF6A5B") + text(40, 21, "Blocked", 14.5, "#3D0701", wght=700, anchor="middle"), "blk", 246, 120)
    css = """
    .p-ok{animation:ok 8s cubic-bezier(.45,0,.35,1) infinite}
    .p-ask{animation:ask 8s cubic-bezier(.45,0,.35,1) infinite}
    .p-no{animation:no 8s cubic-bezier(.3,0,.3,1) infinite}
    .askb{animation:askb 8s infinite}.yes{animation:yes 8s infinite}
    .blk{transform-box:fill-box;transform-origin:left;animation:blk 8s infinite}
    .bar-ok,.bar-ask{transform-box:fill-box;transform-origin:top;animation:7s cubic-bezier(.4,0,.2,1) infinite}
    .bar-ok{animation-name:bok}.bar-ask{animation-name:bask}.wait{animation:wait 8s infinite}
    @keyframes bok{0%,6%{transform:none}9%,20%{transform:scaleY(.1)}25%,100%{transform:none}}
    @keyframes bask{0%,53%{transform:none}56%,66%{transform:scaleY(.1)}71%,100%{transform:none}}
    @keyframes wait{0%,51%{opacity:1}53%,96%{opacity:0}100%{opacity:1}}
    @keyframes ok{0%{transform:translateX(-400px);opacity:1}22%,94%{transform:none;opacity:1}100%{transform:none;opacity:0}}
    @keyframes ask{0%,8%{transform:translateX(-430px);opacity:1}26%,54%{transform:translateX(-196px);opacity:1}68%,94%{transform:none;opacity:1}100%{transform:none;opacity:0}}
    @keyframes no{0%,16%{transform:translateX(-240px);opacity:1}32%{transform:translateX(8px)}36%,94%{transform:none;opacity:1}100%{transform:none;opacity:0}}
    @keyframes askb{0%,27%{opacity:0;transform:translateX(-8px)}31%,50%{opacity:1;transform:none}53%,100%{opacity:0;transform:none}}
    @keyframes yes{0%,64%{opacity:0}70%,94%{opacity:1}100%{opacity:0}}
    @keyframes blk{0%,33%{opacity:0;transform:scale(.6)}37%,94%{opacity:1;transform:none}100%{opacity:0}}
    """
    card("toolstile", "Toolstile", "Access control for coding agents' MCP tools", bg, "#fff", s, css, soft="#DCE4FF", file="toolstile-compact")


def porch():
    warm = "#FFC46B"
    defs = (
        f'<radialGradient id="glow" cx="208" cy="58" r="190" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="{warm}" stop-opacity=".6"/><stop offset=".45" stop-color="{warm}" stop-opacity=".16"/><stop offset="1" stop-color="{warm}" stop-opacity="0"/></radialGradient>'
        '<clipPath id="slot"><rect x="241" y="143" width="60" height="24"/></clipPath>'
    )
    s = g(f'<rect width="{W}" height="{H}" fill="url(#glow)"/>', "lamp")
    s += line("M62 92L208 24L354 92", "#F4F1EC", 11)
    s += circle(208, 58, 7, "#FFE2B0")
    s += rect(84, 88, 248, 46, 23, "#F4F1EC")
    s += circle(107, 111, 6, "#1F9D61")
    s += text(217, 117.5, "web.localhost", 20, "#1C1B1A", "mono", anchor="middle")
    s += text(233, 160, "running on port", 14.5, "#C9C3BA", anchor="end")
    ports = ["3000", "5173", "8080", "4321", "3000"]
    s += '<g clip-path="url(#slot)">' + g("".join(text(241, 160 + i * 24, p, 14.5, warm, "mono") for i, p in enumerate(ports)), "roll") + "</g>"
    css = """
    .roll{animation:roll 10s cubic-bezier(.7,0,.2,1) infinite}
    .lamp{animation:lamp 10s ease-in-out infinite}
    @keyframes roll{0%,20%{transform:none}25%,45%{transform:translateY(-24px)}50%,70%{transform:translateY(-48px)}75%,95%{transform:translateY(-72px)}100%{transform:translateY(-96px)}}
    @keyframes lamp{0%,100%{opacity:.75}50%{opacity:1}}
    """
    card("porch", "Porch", "Stable named URLs for local dev servers", "#1D1B19", "#F4F1EC", s, css, edge="#ffffff24", soft="#C9C3BA", defs=defs, ring="#fff3")


def portlessbar():
    ink = "#111"
    s = rect(0, 0, W, 30, 0, "#F6F7F8") + rect(0, 30, W, 1, 0, "#0000001a")
    s += text(18, 20, "Safari", 13.5, ink, wght=750)
    for x, t in ((68, "File"), (101, "Edit"), (135, "View")):
        s += text(x, 20, t, 13.5, ink)
    s += g(rect(214, 4, 34, 22, 6, "#111"), "sel")
    s += text(231, 19.5, "p_", 14, "#fff", "mono", anchor="middle", cls="glyph")
    # wifi and battery
    s += line("M268 14.5a10 10 0 0 1 14 0M271 17.8a5.6 5.6 0 0 1 8 0", ink, 1.8) + circle(275, 21, 1.5, ink)
    s += f'<rect x="294" y="10" width="21" height="10.500" rx="3" fill="none" stroke="{ink}" stroke-width="1.300"/>' + rect(296, 12, 14, 6.5, 1.5, ink) + rect(316.5, 13.2, 1.8, 4, .9, ink)
    s += text(400, 20, "Thu 14:06", 13.5, ink, anchor="end")
    menu = rect(0, 0, 222, 138, 13, "#fff", 'filter="url(#sh)"')
    menu += text(15, 24, "On this device", 13, "#6A6D73", wght=600)
    menu += rect(180, 11, 28, 17, 8.5, "#1FA85B") + circle(199.500, 19.5, 6.5, "#fff")
    menu += g(rect(6, 36, 210, 32, 8, "#1668E3"), "hl")
    for i, h in enumerate(("web.localhost", "api.localhost", "docs.localhost")):
        y = 57 + i * 33
        menu += text(15, y, h, 13, ink, "mono")
    menu += g(text(15, 57, "web.localhost", 13, "#fff", "mono"), "w0")
    menu += hidden(text(15, 90, "api.localhost", 13, "#fff", "mono"), "w1")
    s += g(menu, "menu", 97, 37)
    s += g('<path d="M0 0V17.500L4.300 13.600L7 19.800L10 18.500L7.300 12.500H13Z" fill="#111" stroke="#fff" stroke-width="1.500" stroke-linejoin="round"/>', "cur", 256, 92)
    css = """
    .menu{transform-origin:134px 0;animation:menu 8s infinite}
    .sel{animation:sel 8s infinite}.hl{animation:hl 8s infinite}.w0{animation:w0 8s infinite}.w1{animation:w1 8s infinite}
    .cur{animation:cur 8s cubic-bezier(.5,0,.2,1) infinite}
    @keyframes cur{0%{transform:translate(90px,60px)}14%,22%{transform:translate(-24px,-74px)}36%,50%{transform:none}58%,76%{transform:translate(4px,32px)}78%{transform:translate(4px,32px) scale(.86)}80%,86%{transform:translate(4px,32px)}100%{transform:translate(90px,60px)}}
    @keyframes menu{0%,17%{opacity:0;transform:scale(.96)}19%,81%{opacity:1;transform:none}84%,100%{opacity:0;transform:none}}
    @keyframes sel{0%,17%{opacity:.82}18%,82%{opacity:1}84%,100%{opacity:.82}}
    @keyframes hl{0%,30%{opacity:0;transform:none}31%,54%{opacity:1;transform:none}55%,81%{opacity:1;transform:translateY(33px)}82%,100%{opacity:0}}
    @keyframes w0{0%,30%{opacity:0}31%,54%{opacity:1}55%,100%{opacity:0}}
    @keyframes w1{0%,54%{opacity:0}55%,81%{opacity:1}82%,100%{opacity:0}}
    """
    card("portlessbar", "PortlessBar", "Mac menu bar for your Portless dev servers", "#C9D3DC", ink, s, css, soft="#39424B", defs=SHADOW.format("#1b2a38", ".28"))


def offerkit():
    deep, mint = "#0B4A3C", "#A9E8CF"
    # receipt
    r = '<path d="M0 0H176V152L165 144L154 152L143 144L132 152L121 144L110 152L99 144L88 152L77 144L66 152L55 144L44 152L33 144L22 152L11 144L0 152Z" fill="#fff" filter="url(#sh)"/>'
    r += text(18, 34, "Subtotal", 14.5, "#4A6159") + text(158, 34, "$50.00", 13, deep, "mono", anchor="end")
    r += g(text(18, 60, "WELCOME10", 13, "#0E7A5C", "mono") + text(158, 60, "-$5.00", 13, "#0E7A5C", "mono", anchor="end"), "disc")
    r += line("M18 78H158", "#C8D8D2", 1.5, 'stroke-dasharray="3 5"')
    r += text(18, 116, "Total", 17, deep, wght=700)
    r += g(text(158, 118, "$45", 38, deep, "cond", anchor="end"), "new")
    r += hidden(text(158, 118, "$50", 38, deep, "cond", anchor="end"), "old")
    s = g(r, "", 218, 22)
    t = '<path d="M12 0H152A9 9 0 0 0 170 0H176A12 12 0 0 1 188 12V80A12 12 0 0 1 176 92H170A9 9 0 0 0 152 92H12A12 12 0 0 1 0 80V12A12 12 0 0 1 12 0Z" fill="#0E8C69"/>'
    t += line("M161 16V78", mint, 2, 'stroke-dasharray="1 7"')
    t += text(18, 46, "10% off", 40, "#fff", "cond") + text(18, 72, "WELCOME10", 15, mint, "mono")
    s += f'<g transform="translate(22 52) rotate(-7 94 46)">{g(t, "tick")}</g>'
    css = """
    .tick{transform-box:fill-box;transform-origin:center;animation:tick 6.500s cubic-bezier(.3,0,.2,1) infinite}
    .disc{animation:disc 6.500s infinite}.old{animation:old 6.500s infinite}.new{transform-box:fill-box;transform-origin:right bottom;animation:new 6.500s infinite}
    @keyframes tick{0%{transform:translate(-230px,20px) rotate(-14deg)}14%,24%{transform:none}30%{transform:translate(34px,-4px) rotate(3deg)}37%,92%{transform:none}100%{transform:translate(-230px,20px) rotate(-14deg)}}
    @keyframes disc{0%,30%{opacity:0;transform:translateX(-10px)}35%,95%{opacity:1;transform:none}100%{opacity:0}}
    @keyframes old{0%,37%{opacity:1}39%,97%{opacity:0}100%{opacity:1}}
    @keyframes new{0%,37%{opacity:0;transform:scale(1.350)}43%,95%{opacity:1;transform:none}98%,100%{opacity:0}}
    """
    card("offerkit", "OfferKit", "Self-hostable coupons, loyalty and referrals", mint, "#06362B", s, css, soft="#0F4B3D", defs=SHADOW.format("#0b4a3c", ".2"))


def edgepush():
    bg, ink = "#FF6B1A", "#000"
    cx, cy = 176, 92
    s = "".join(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#000" stroke-opacity="{o}" stroke-width="1.500"/>' for r, o in ((56, .34), (92, .24), (130, .16), (170, .1)))
    s += "".join(hidden('<circle r="40" fill="none" stroke="#000" stroke-width="2"/>', f"ring g{i}", cx, cy) for i in range(2))
    s += line(f"M150 92H{cx}", ink, 2)
    s += rect(20, 74, 134, 36, 10, ink) + text(87, 96.5, "POST /v1/send", 13, "#FF9A5F", "mono", anchor="middle")
    s += line(f"M{cx} {cy}C230 92 230 52 268 52", ink, 2) + line(f"M{cx} {cy}C230 92 230 132 268 132", ink, 2)
    s += "".join(hidden(circle(0, 0, 5.5, "#fff"), f"pk k{i}") for i in range(2))
    s += g(circle(cx, cy, 24, ink), "core")
    for i, (y, who) in enumerate(((20, "iOS"), (100, "Android"))):
        s += rect(268, y, 180, 64, 16, ink)
        s += g(rect(276, y + 8, 180, 48, 10, "#fff")
               + text(288, y + 28, "New order #4271", 14, ink, wght=700) + text(288, y + 45, f"Sent to {who}", 13, "#4A4A4A"), f"nt t{i}")
    css = f"""
    .ring{{animation:ring 5s ease-out infinite}}.g1{{animation-delay:-1.850s!important}}
    .core{{transform-box:fill-box;transform-origin:center;animation:core 5s infinite}}
    .pk{{animation:5s cubic-bezier(.4,0,.6,1) infinite pk;offset-rotate:0deg}}
    .k0{{offset-path:path("M20 92H{cx}C230 92 230 52 268 52")}}
    .k1{{offset-path:path("M20 92H{cx}C230 92 230 132 268 132")}}
    .nt{{animation:nt 5s cubic-bezier(.2,.9,.3,1) infinite}}
    @keyframes pk{{0%,8%{{offset-distance:60%;opacity:0}}9%{{opacity:1}}30%{{offset-distance:100%;opacity:1}}31%,100%{{offset-distance:100%;opacity:0}}}}
    @keyframes ring{{0%,10%{{transform:scale(.6);opacity:.7}}55%,100%{{transform:scale(4.800);opacity:0}}}}
    @keyframes core{{0%,6%{{transform:none}}11%{{transform:scale(1.180)}}20%,100%{{transform:none}}}}
    @keyframes nt{{0%,29%{{opacity:0;transform:translateX(26px)}}38%,93%{{opacity:1;transform:none}}100%{{opacity:0;transform:none}}}}
    """
    card("edgepush", "EdgePush", "Open-source Expo Push on Cloudflare Workers", bg, ink, s, css, soft="#2B0E00", ring="#0000")


def hookbell():
    bg, ink, d = "#8C86FF", "#0D0B24", 64
    notes = [
        ("New signup", "jess@startup.io", "#1FA85B", "+"),
        ("Payment received", "$49.00 from Acme", "#1668E3", "$"),
        ("Plan canceled", "tom@saasco.io", "#D43B2A", "-"),
    ]
    s = ""
    nx, nw, top = 34, 348, 34
    # Each arrival lands in the top slot and pushes the older ones down.
    for i, (title, body, color, sym) in enumerate(notes):
        age = 2 - i
        note = rect(0, 0, nw, 58, 17, "#fff", 'filter="url(#sh)"') + rect(11, 11, 36, 36, 10, color)
        if sym == "$":
            note += text(29, 36.5, "$", 21, "#fff", wght=750, anchor="middle")
        else:
            note += line("M22 29H36" + ("M29 22V36" if sym == "+" else ""), "#fff", 3)
        note += text(60, 25.5, title, 16, ink, wght=720) + text(60, 44.5, body, 14.5, "#4B4966")
        for a in range(age + 1):
            label = text(nw - 15, 25, f"{a * 2}m ago" if a else "now", 12.5, "#6B6987", anchor="end")
            note += (g if a == age else hidden)(label, f"a{i}{a}")
        # There is only room for two; the oldest fades out as it is pushed off.
        s += (hidden if age == 2 else g)(note, f"n n{i}", nx, top + age * d)
    css = f"""
    .n{{animation:9s cubic-bezier(.2,.9,.25,1) infinite}}.n0{{animation-name:n0}}.n1{{animation-name:n1}}.n2{{animation-name:n2}}
    .a00,.a01,.a02,.a10,.a11{{animation:9s infinite}}
    .a00{{animation-name:now0}}.a01{{animation-name:two}}.a02,.a11{{animation-name:late}}.a10{{animation-name:now1}}
    @keyframes now0{{0%,41%{{opacity:1}}42%,100%{{opacity:0}}}}
    @keyframes two{{0%,41%{{opacity:0}}42%,63%{{opacity:1}}64%,100%{{opacity:0}}}}
    @keyframes now1{{0%,63%{{opacity:1}}64%,100%{{opacity:0}}}}
    @keyframes late{{0%,63%{{opacity:0}}64%,100%{{opacity:1}}}}
    @keyframes n0{{0%,10%{{opacity:0;transform:translateY(-{2*d+34}px) scale(.96)}}15%,40%{{opacity:1;transform:translateY(-{2*d}px)}}45%,62%{{opacity:1;transform:translateY(-{d}px)}}67%,95%{{opacity:0;transform:none}}100%{{opacity:0;transform:none}}}}
    @keyframes n1{{0%,40%{{opacity:0;transform:translateY(-{d+34}px) scale(.96)}}45%,62%{{opacity:1;transform:translateY(-{d}px)}}67%,95%{{opacity:1;transform:none}}100%{{opacity:0;transform:none}}}}
    @keyframes n2{{0%,62%{{opacity:0;transform:translateY(-34px) scale(.96)}}67%,95%{{opacity:1;transform:none}}100%{{opacity:0;transform:none}}}}
    """
    card("hookbell", "HookBell", "Push notifications for your webhooks", bg, ink, s, css, soft="#241F55",
         defs=SHADOW.format("#1a1550", ".28"), ring="#0000")


def promptlens():
    bg, ink, coral, green = "#FFDDD0", "#3A120A", "#E5402A", "#2F9E6B"
    s = text(24, 42, "v16 to v17", 13, ink, "mono") + g(text(392, 42, "22 of 100 regressed", 14.5, "#B32A17", wght=700, anchor="end"), "sum")
    # 100 test cases: 72 pass, 22 newly fail, 6 fail in both versions
    fails = {7, 13, 14, 26, 27, 33, 34, 35, 46, 47, 53, 54, 55, 56, 66, 68, 74, 75, 76, 88, 95, 96}
    both = {2, 21, 40, 59, 82, 91}
    assert len(fails) == 22 and len(both) == 6
    x0, y0, dx, dy = 33, 68, 18.42, 21
    for i in range(100):
        c, r = i % 20, i // 20
        x, y = x0 + c * dx, y0 + r * dy
        if i in both:
            s += circle(x, y, 6, "none", 'stroke="#B98A7D" stroke-width="2"')
        elif i in fails:
            s += circle(x, y, 7, green) + g(circle(x, y, 7, coral), f"f c{c}")
        else:
            s += circle(x, y, 7, green)
    lens = circle(0, 0, 45, "#fff", 'fill-opacity=".14" stroke="#3A120A" stroke-width="8"') + line("M33 33L58 58", ink, 12)
    s += g(lens, "lens", 268, 104)
    css = ".f{animation:6.500s infinite}.lens{animation:lens 6.500s cubic-bezier(.45,0,.4,1) infinite}"
    css += ".sum{animation:sum 6.500s infinite}@keyframes sum{0%,42%{opacity:0}48%,92%{opacity:1}97%,100%{opacity:0}}"
    css += "@keyframes lens{0%{transform:translate(-330px,6px)}42%{transform:translate(200px,-8px)}58%,88%{transform:none}100%{transform:translate(-330px,6px)}}"
    for c in sorted({i % 20 for i in fails}):
        # Lens x runs from -62 to 468 over the first 42%; ease approximated by a smoothstep inverse.
        p = (x0 + c * dx + 62) / 530
        t = 42 * (0.5 - math.sin(math.asin(1 - 2 * p) / 3))
        css += f".c{c}{{animation-name:c{c}}}@keyframes c{c}{{0%,{n(t)}%{{opacity:0}}{n(t + 2)}%,92%{{opacity:1}}97%,100%{{opacity:0}}}}"
    card("promptlens", "PromptLens", "Evals and observability for LLMs and agents", bg, ink, s, css, soft="#6B3226")


def zenseo():
    bg, ink = "#111A2E", "#fff"
    s = "".join(circle(x, y, r, "#fff", f'opacity="{o}"') for x, y, r, o in ((30, 60, 1.2, .5), (388, 26, 1.4, .6), (404, 118, 1, .5), (14, 140, 1.4, .4), (60, 14, 1, .5), (330, 12, 1, .4)))
    s += rect(34, 22, 348, 42, 21, "#fff")
    s += f'<circle cx="57" cy="42" r="6.500" fill="none" stroke="#5B6478" stroke-width="2.200"/>' + line("M62 47L66.500 51.500", "#5B6478", 2.2)
    s += text(78, 47.5, "site:yourblog.com", 14, "#111A2E", "mono")
    rows = [("/blog/launch", "Indexed", True), ("/pricing", "Indexed", False), ("/about", "Indexed", False)]
    rs = ""
    for i, (p, tag, new) in enumerate(rows):
        y = i * 40
        fill = "#FFB23E" if new else "#24304D"
        fg = "#2B1700" if new else "#E6EAF5"
        r = rect(0, 0, 348, 34, 10, fill) + text(15, 21.5, p, 13, fg, "mono")
        r += text(333, 22, tag, 14, fg if new else "#AEB8D0", wght=700 if new else 500, anchor="end", cls="ix" if new else "")
        if new:
            r += hidden(text(333, 22, "New page", 14, fg, wght=700, anchor="end"), "nw")
        rs += g(r, "np" if new else "old", 34, 74 + y)
    s += f'<g mask="url(#fade)">{rs}</g>'
    defs = '<linearGradient id="fg" x1="0" y1="150" x2="0" y2="190" gradientUnits="userSpaceOnUse"><stop stop-color="#fff"/><stop offset="1" stop-color="#000"/></linearGradient><mask id="fade" maskUnits="userSpaceOnUse" x="0" y="0" width="416" height="264"><rect width="416" height="264" fill="url(#fg)"/></mask>'
    css = """
    .np{animation:np 7s cubic-bezier(.2,.9,.25,1) infinite}.old{animation:old 7s cubic-bezier(.2,.9,.25,1) infinite}
    .nw{animation:nw 7s infinite}.ix{animation:ix 7s infinite}
    @keyframes np{0%,16%{opacity:0;transform:translateY(110px)}26%,94%{opacity:1;transform:none}100%{opacity:0;transform:none}}
    @keyframes old{0%,16%{transform:translateY(-40px)}26%,95%{transform:none}100%{transform:translateY(-40px)}}
    @keyframes nw{0%,44%{opacity:1}47%,100%{opacity:0}}
    @keyframes ix{0%,45%{opacity:0}49%,100%{opacity:1}}
    """
    card("zenseo", "ZenSEO", "Get new pages indexed by search engines faster", bg, ink, s, css, edge="#ffffff24", soft="#C3CBDF", defs=defs, ring="#fff3")


for draw in (toolstile, toolstile_compact, unmissed, porch, promptlens, hookbell, portlessbar, zenseo, offerkit, edgepush):
    draw()
for f in sorted(OUT.glob("*.svg")):
    print(f"{f.stat().st_size / 1024:6.1f} KB  {f.name}")
