"""Draws the three hypothetical climate environments as 1920x1080 SVGs (hero roof top at y=470, centred on x=960)."""
import sys
OUT = sys.argv[1]
W, H, ROOF, GROUND = 1920, 1080, 470, 900

def svg(defs, body):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}"><defs>{defs}</defs>{body}</svg>'

def grad(id, stops, x2=0, y2=1):
    s = "".join(f'<stop offset="{o}" stop-color="{c}" stop-opacity="{a}"/>' for o, c, a in stops)
    return f'<linearGradient id="{id}" x1="0" y1="0" x2="{x2}" y2="{y2}">{s}</linearGradient>'

def radial(id, c, a):
    return f'<radialGradient id="{id}"><stop offset="0" stop-color="{c}" stop-opacity="{a}"/><stop offset="1" stop-color="{c}" stop-opacity="0"/></radialGradient>'

def windows(x0, y0, cols, rows, dx, dy, w, h, fill, glint="#ffffff", ga=0.18):
    out = []
    for r in range(rows):
        for c in range(cols):
            x, y = x0 + c * dx, y0 + r * dy
            out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}"/>'
                       f'<path d="M{x+4} {y+h-4} L{x+w*0.45} {y+4} L{x+w*0.6} {y+4} L{x+12} {y+h-4}Z" fill="{glint}" opacity="{ga}"/>')
    return "".join(out)

def block(x, top, w, fill, win, cols, rows, op=1):
    h = GROUND - top
    dx = w / cols
    return (f'<g opacity="{op}"><rect x="{x}" y="{top}" width="{w}" height="{h}" fill="{fill}"/>'
            + windows(x + dx * 0.3, top + 30, cols, rows, dx, (h - 40) / rows, dx * 0.4, (h - 40) / rows * 0.45, win, ga=0.08) + '</g>')

# ---------- tropical: humid South Asian apartment block ----------
def tropical():
    d = grad("sky", [(0, "#4f6f8c", 1), (0.55, "#b99a7c", 1), (0.82, "#f1c58d", 1)]) + radial("sun", "#ffd79a", 0.75) \
        + grad("haze", [(0.35, "#f6e2c4", 0), (0.85, "#f6e2c4", 0.45), (1, "#f6e2c4", 0.2)]) \
        + grad("wall", [(0, "#efe7d6", 1), (1, "#cfc5b1", 1)], x2=1, y2=0)
    b = [f'<rect width="{W}" height="{H}" fill="url(#sky)"/>',
         '<circle cx="1530" cy="250" r="300" fill="url(#sun)"/><circle cx="1530" cy="250" r="62" fill="#ffe7bd"/>']
    # far city in haze
    for i, (x, t, w) in enumerate([(0, 610, 170), (150, 560, 140), (300, 640, 160), (440, 590, 120), (1300, 600, 150), (1440, 540, 130), (1560, 620, 170), (1720, 570, 200)]):
        b.append(block(x, t, w, "#8e98a0", "#6e7a84", 3, 5, 0.55))
        b.append(f'<rect x="{x + w*0.6}" y="{t-26}" width="26" height="26" fill="#5d666e" opacity="0.55"/>')
    b.append(f'<rect y="520" width="{W}" height="{H-520}" fill="url(#haze)"/>')
    # neighbours
    b.append(block(150, 640, 420, "#b9b09e", "#3d4954", 4, 3))
    b.append(block(1360, 600, 440, "#c2b8a5", "#3d4954", 4, 4))
    # hero: 5 storeys, 600 wide
    x0, x1 = 660, 1260
    b.append(f'<rect x="{x0}" y="{ROOF+14}" width="{x1-x0}" height="{GROUND-ROOF-14}" fill="url(#wall)"/>')
    for k in range(5):
        y = ROOF + 14 + k * 83
        b.append(f'<rect x="{x0-14}" y="{y+70}" width="{x1-x0+28}" height="12" fill="#bdb39f"/>')
        b.append(windows(x0 + 40, y + 16, 4, 1, 142, 0, 92, 50, "#2a3946", ga=0.22))
        b.append(f'<g stroke="#8f8676" stroke-width="3">' + "".join(f'<line x1="{x0+30+j*142}" y1="{y+70}" x2="{x0+30+j*142}" y2="{y+52}"/>' for j in range(5)) + f'<line x1="{x0+30}" y1="{y+52}" x2="{x0+598}" y2="{y+52}"/></g>')
    for sx in (700, 905, 1180):
        b.append(f'<rect x="{sx}" y="{ROOF+20}" width="16" height="{GROUND-ROOF-30}" fill="#5a4d3a" opacity="0.07"/>')
    b.append(f'<rect x="{x0-8}" y="{ROOF}" width="{x1-x0+16}" height="16" fill="#ddd5c4"/>')
    b.append(f'<rect x="740" y="{ROOF-52}" width="110" height="52" fill="#d6cdbb"/><rect x="770" y="{ROOF-38}" width="26" height="38" fill="#2a3946"/>')
    b.append(f'<rect x="1110" y="{ROOF-58}" width="70" height="58" rx="8" fill="#1f2328"/><ellipse cx="1145" cy="{ROOF-58}" rx="35" ry="8" fill="#353b42"/>')
    # palms
    def palm(x, s):
        f = f'<path d="M{x} {GROUND} C {x+8*s} 760, {x-10*s} 690, {x+18*s} 600" stroke="#6b4f3a" stroke-width="14" fill="none"/>'
        tip = (x + 18 * s, 600)
        for dx, dy in [(-150, 40), (-120, -40), (-40, -90), (60, -80), (140, -20), (150, 50), (40, 70)]:
            f += f'<path d="M{tip[0]} {tip[1]} Q {tip[0]+dx*0.5} {tip[1]+dy*0.5-40}, {tip[0]+dx} {tip[1]+dy}" stroke="#2f5d46" stroke-width="16" fill="none" stroke-linecap="round"/>'
        return f
    b.append(palm(560, 1) + palm(1390, -1) + palm(1700, 1))
    b.append(f'<rect y="{GROUND}" width="{W}" height="{H-GROUND}" fill="#3b4638"/><rect y="{GROUND}" width="{W}" height="10" fill="#566151"/>')
    return svg(d, "".join(b))

# ---------- arid: flat-roofed desert block with a wind tower ----------
def arid():
    d = grad("sky", [(0, "#d9c39a", 1), (0.6, "#f4e6c8", 1), (0.85, "#fff3dc", 1)]) + radial("sun", "#fff1c9", 0.9) \
        + grad("wall", [(0, "#e6c38f", 1), (1, "#c99d63", 1)], x2=1, y2=0)
    b = [f'<rect width="{W}" height="{H}" fill="url(#sky)"/>',
         '<circle cx="960" cy="150" r="420" fill="url(#sun)"/><circle cx="960" cy="150" r="74" fill="#fffaf0"/>',
         '<path d="M0 760 C 300 700, 600 740, 900 720 S 1500 690, 1920 740 L1920 1080 L0 1080Z" fill="#e3bd86"/>',
         '<path d="M0 830 C 400 790, 800 840, 1200 810 S 1700 800, 1920 830 L1920 1080 L0 1080Z" fill="#d6a66b"/>']
    for x, t, w in [(80, 700, 180), (300, 730, 140), (1450, 690, 200), (1700, 720, 160)]:
        b.append(f'<rect x="{x}" y="{t}" width="{w}" height="{GROUND-t}" fill="#d2ae7c" opacity="0.8"/>' + windows(x + 25, t + 40, 3, 1, w / 3, 0, 18, 24, "#5c4630", ga=0))
    x0, x1 = 620, 1300
    b.append(f'<rect x="{x0}" y="{ROOF+12}" width="{x1-x0}" height="{GROUND-ROOF-12}" fill="url(#wall)"/>')
    b.append(f'<rect x="{x0-10}" y="{ROOF}" width="{x1-x0+20}" height="14" fill="#f4dcae"/>')
    b.append(f'<rect x="{x0}" y="{ROOF+14}" width="{x1-x0}" height="10" fill="#8a6a44" opacity="0.35"/>')
    for k, y in enumerate((ROOF + 70, ROOF + 280)):
        for j in range(5):
            if k == 1 and j == 2: continue  # the door takes the middle bay
            x = x0 + 70 + j * 125
            b.append(f'<rect x="{x}" y="{y}" width="58" height="84" fill="#4a3826"/><rect x="{x}" y="{y}" width="58" height="12" fill="#2d2116" opacity="0.6"/><rect x="{x+46}" y="{y}" width="12" height="84" fill="#2d2116" opacity="0.5"/>')
    b.append(f'<rect x="925" y="{GROUND-150}" width="88" height="150" fill="#5a4129"/>')
    b.append(f'<rect x="1110" y="{ROOF-120}" width="78" height="120" fill="#dcb27a"/><g fill="#4a3826">' + "".join(f'<rect x="{1118+i*20}" y="{ROOF-108}" width="10" height="44"/>' for i in range(3)) + '</g>')
    b.append(f'<rect x="1104" y="{ROOF-128}" width="90" height="10" fill="#f4dcae"/>')
    b.append(f'<rect y="{GROUND}" width="{W}" height="{H-GROUND}" fill="#c4904f"/><rect y="{GROUND}" width="{W}" height="8" fill="#e0b47a"/>')
    return svg(d, "".join(b))

# ---------- temperate: European brick terrace with pitched slate roofs ----------
def temperate():
    d = grad("sky", [(0, "#6f9cc6", 1), (0.6, "#c9d6d8", 1), (0.85, "#f4d9a6", 1)]) + radial("sun", "#ffe0a8", 0.6)
    b = [f'<rect width="{W}" height="{H}" fill="url(#sky)"/>', '<circle cx="320" cy="260" r="280" fill="url(#sun)"/><circle cx="320" cy="260" r="54" fill="#fff0cf"/>',
         '<g fill="#3f6b4c">' + "".join(f'<circle cx="{x}" cy="{y}" r="{r}"/>' for x, y, r in [(80, 560, 120), (230, 530, 110), (1700, 540, 130), (1860, 570, 110)]) + '</g>']
    eave, ridge = 600, ROOF
    houses = [(-240, "#8f4530"), (60, "#a2533a"), (360, "#94482f"), (660, "#a0503a"), (960, "#8c4430"), (1260, "#9d4f36"), (1560, "#93492f"), (1860, "#a3553b")]
    for i, (x, brick) in enumerate(houses):
        w = 300 if x != 660 else 600
        if x == 960: continue  # the hero spans two plots
        b.append(f'<rect x="{x}" y="{eave}" width="{w}" height="{GROUND-eave}" fill="{brick}"/>')
        b.append(f'<g stroke="#000" stroke-opacity="0.08" stroke-width="2">' + "".join(f'<line x1="{x}" y1="{y}" x2="{x+w}" y2="{y}"/>' for y in range(eave + 14, GROUND, 14)) + '</g>')
        b.append(f'<polygon points="{x-10},{eave} {x+w/2},{ridge if x == 660 else ridge+40} {x+w+10},{eave}" fill="#4d5764"/>')
        b.append(f'<g stroke="#39424d" stroke-width="2">' + "".join(f'<line x1="{x+w*0.2}" y1="{y}" x2="{x+w*0.8}" y2="{y}"/>' for y in range(eave - 20, ridge + 50, -22)) + '</g>')
        for wx in ((x + 40, x + 180) if w == 300 else (x + 60, x + 220, x + 380, x + 500)):
            for wy in (eave + 40, eave + 170):
                b.append(f'<rect x="{wx}" y="{wy}" width="78" height="100" fill="#f4efe6"/><rect x="{wx+8}" y="{wy+8}" width="62" height="84" fill="#2b3946"/><line x1="{wx}" y1="{wy+50}" x2="{wx+78}" y2="{wy+50}" stroke="#f4efe6" stroke-width="6"/>')
        peak = ridge if x == 660 else ridge + 40
        cy = eave - (eave - peak) * 0.5  # roof height three quarters along
        b.append(f'<rect x="{x+w*0.75-17}" y="{cy-56}" width="34" height="76" fill="#7d3a26"/>')
        if x == 660: b.append(f'<rect x="964" y="{GROUND-130}" width="70" height="130" fill="#2f4a3a"/><rect x="960" y="{GROUND-138}" width="78" height="10" fill="#f4efe6"/>')
        elif True: b.append(f'<rect x="{x}" y="{eave}" width="{w}" height="{GROUND-eave}" fill="#0a1628" opacity="0.12"/>')
    b.append(f'<polygon points="880,560 960,500 1040,560" fill="#5a6573"/><rect x="900" y="548" width="120" height="44" fill="#f4efe6"/><rect x="912" y="556" width="96" height="30" fill="#2b3946"/>')
    b.append('<g fill="#4f7a5a"><circle cx="300" cy="720" r="120"/><circle cx="1620" cy="730" r="130"/></g><rect x="292" y="760" width="16" height="140" fill="#5d4a39"/><rect x="1612" y="770" width="16" height="130" fill="#5d4a39"/>')
    b.append(f'<rect y="{GROUND}" width="{W}" height="60" fill="#9a9ea3"/><rect y="{GROUND+60}" width="{W}" height="{H-GROUND-60}" fill="#4b5058"/>')
    return svg(d, "".join(b))

for name, fn in [("tropical", tropical), ("arid", arid), ("temperate", temperate)]:
    open(f"{OUT}/{name}.svg", "w", encoding="utf8").write(fn())
    print("wrote", name)
