"""Generate stylized product images for the jewelry demo catalog."""
import cairosvg
from pathlib import Path

OUT = Path("/home/claude/product-images")
OUT.mkdir(exist_ok=True)

# metal gradients: (light, mid, dark)
METALS = {
    "platinum": ("#f4f6f8", "#c9d0d8", "#8d97a3"),
    "yellow_gold": ("#f9e7b3", "#e3b95c", "#a97c22"),
    "pink_gold": ("#f8dcd0", "#e5a88e", "#b06e52"),
}
# stone gradients: (light, mid, dark)
STONES = {
    "emerald": ("#a8f0c9", "#27ae60", "#0e6b3a"),
    "ruby": ("#ffb3c0", "#d90f45", "#7d0a2b"),
    "sapphire": ("#a9c6ff", "#1f5bd8", "#122f78"),
    "amethyst": ("#dcc0ff", "#8e44ad", "#4a1a66"),
    "diamond": ("#ffffff", "#dfe9f2", "#9fb4c8"),
    "pearl": ("#fffdf7", "#f1e9dd", "#c9bda9"),
}

def defs(metal=None, stone=None):
    d = ['<radialGradient id="bg" cx="50%" cy="42%" r="75%">'
         '<stop offset="0%" stop-color="#ffffff"/><stop offset="100%" stop-color="#eceae5"/></radialGradient>']
    if metal:
        l, m, dk = METALS[metal]
        d.append(f'<linearGradient id="metal" x1="0%" y1="0%" x2="100%" y2="100%">'
                 f'<stop offset="0%" stop-color="{l}"/><stop offset="45%" stop-color="{m}"/>'
                 f'<stop offset="100%" stop-color="{dk}"/></linearGradient>')
        d.append(f'<linearGradient id="metalv" x1="0%" y1="0%" x2="0%" y2="100%">'
                 f'<stop offset="0%" stop-color="{l}"/><stop offset="55%" stop-color="{m}"/>'
                 f'<stop offset="100%" stop-color="{dk}"/></linearGradient>')
    if stone:
        l, m, dk = STONES[stone]
        d.append(f'<radialGradient id="stone" cx="38%" cy="30%" r="80%">'
                 f'<stop offset="0%" stop-color="{l}"/><stop offset="55%" stop-color="{m}"/>'
                 f'<stop offset="100%" stop-color="{dk}"/></radialGradient>')
    return "<defs>" + "".join(d) + "</defs>"

BG = ('<rect width="800" height="800" fill="url(#bg)"/>'
      '<ellipse cx="400" cy="640" rx="230" ry="34" fill="#000" opacity="0.08"/>')

def svg(body, metal=None, stone=None):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 800">'
            f'{defs(metal, stone)}{BG}{body}</svg>')

def facet_stone(cx, cy, r, kind="round"):
    """Faceted stone: outline + inner facet lines + highlight."""
    if kind == "drop":
        pts = f"{cx},{cy-r*1.25} {cx+r*0.85},{cy-r*0.2} {cx+r*0.55},{cy+r*0.8} {cx-r*0.55},{cy+r*0.8} {cx-r*0.85},{cy-r*0.2}"
        body = f'<polygon points="{pts}" fill="url(#stone)" stroke="#ffffff55" stroke-width="3"/>'
        lines = (f'<path d="M {cx},{cy-r*1.25} L {cx},{cy+r*0.8} M {cx-r*0.85},{cy-r*0.2} L {cx+r*0.85},{cy-r*0.2}" '
                 f'stroke="#ffffff66" stroke-width="2.5" fill="none"/>')
    else:
        body = f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="url(#stone)" stroke="#ffffff55" stroke-width="3"/>'
        lines = "".join(
            f'<path d="M {cx},{cy} l {dx*r},{dy*r}" stroke="#ffffff55" stroke-width="2"/>'
            for dx, dy in [(0,-1),(0.7,-0.7),(1,0),(0.7,0.7),(0,1),(-0.7,0.7),(-1,0),(-0.7,-0.7)]
        )
        lines += f'<circle cx="{cx}" cy="{cy}" r="{r*0.45}" fill="none" stroke="#ffffff66" stroke-width="2"/>'
    hi = f'<ellipse cx="{cx-r*0.3}" cy="{cy-r*0.4}" rx="{r*0.28}" ry="{r*0.18}" fill="#ffffff" opacity="0.75" transform="rotate(-30 {cx-r*0.3} {cy-r*0.4})"/>'
    return body + lines + hi

def prongs(cx, cy, r):
    p = ""
    for dx, dy in [(-0.72,-0.72),(0.72,-0.72),(-0.72,0.72),(0.72,0.72)]:
        p += f'<circle cx="{cx+dx*r}" cy="{cy+dy*r}" r="{r*0.16}" fill="url(#metal)"/>'
    return p

def chain_v(cx, top, bottom, spread):
    """V-shaped fine chain from top corners to a point."""
    left = f'<path d="M {cx-spread},{top} Q {cx-spread*0.35},{(top+bottom)/2} {cx},{bottom}" fill="none" stroke="url(#metalv)" stroke-width="7" stroke-linecap="round"/>'
    right = f'<path d="M {cx+spread},{top} Q {cx+spread*0.35},{(top+bottom)/2} {cx},{bottom}" fill="none" stroke="url(#metalv)" stroke-width="7" stroke-linecap="round"/>'
    dots = ""
    import math
    for path_sign in (-1, 1):
        for t in [i/14 for i in range(15)]:
            x = (1-t)**2*(cx+path_sign*spread) + 2*(1-t)*t*(cx+path_sign*spread*0.35) + t*t*cx
            y = (1-t)**2*top + 2*(1-t)*t*((top+bottom)/2) + t*t*bottom
            dots += f'<circle cx="{x:.0f}" cy="{y:.0f}" r="3.2" fill="#ffffff" opacity="0.5"/>'
    return left + right + dots

def pendant(stone, metal, stone_kind="drop"):
    body = chain_v(400, 60, 380, 260)
    body += f'<rect x="386" y="372" width="28" height="40" rx="12" fill="url(#metal)"/>'  # bail
    body += facet_stone(400, 490, 85, stone_kind)
    if stone_kind == "round":
        body += prongs(400, 490, 85)
    return svg(body, metal, stone)

def chain_only(metal, style):
    import math
    body = ""
    # draped loop
    cx, top, bottom, spread = 400, 90, 560, 250
    body += f'<path d="M {cx-spread},{top} C {cx-spread},{bottom} {cx+spread},{bottom} {cx+spread},{top}" fill="none" stroke="url(#metalv)" stroke-width="9" stroke-linecap="round"/>'
    # link texture along the curve
    for t in [i/40 for i in range(41)]:
        x = (1-t)**3*(cx-spread) + 3*(1-t)**2*t*(cx-spread) + 3*(1-t)*t*t*(cx+spread) + t**3*(cx+spread)
        y = (1-t)**3*top + 3*(1-t)**2*t*bottom + 3*(1-t)*t*t*bottom + t**3*top
        if style == "azuki":
            body += f'<ellipse cx="{x:.0f}" cy="{y:.0f}" rx="7" ry="4.5" fill="none" stroke="#ffffffaa" stroke-width="1.6" transform="rotate({t*360:.0f} {x:.0f} {y:.0f})"/>'
        else:  # venetian: box links
            body += f'<rect x="{x-5:.0f}" y="{y-5:.0f}" width="10" height="10" fill="none" stroke="#ffffffaa" stroke-width="1.6" transform="rotate({t*180:.0f} {x:.0f} {y:.0f})"/>'
    # clasp
    body += f'<circle cx="{cx-spread}" cy="{top}" r="18" fill="none" stroke="url(#metal)" stroke-width="8"/>'
    body += f'<rect x="{cx+spread-8}" y="{top-24}" width="16" height="34" rx="8" fill="url(#metal)"/>'
    return svg(body, metal)

def ring(metal, stone=None, heart=False):
    body = (f'<ellipse cx="400" cy="440" rx="170" ry="185" fill="none" stroke="url(#metal)" stroke-width="34"/>'
            f'<ellipse cx="400" cy="440" rx="170" ry="185" fill="none" stroke="#ffffff" stroke-width="6" opacity="0.35"/>')
    if heart:
        body += ('<path d="M 400,232 c -16,-30 -62,-30 -62,6 c 0,26 34,44 62,66 c 28,-22 62,-40 62,-66 c 0,-36 -46,-36 -62,-6 z" '
                 'fill="url(#stone)" stroke="#ffffff66" stroke-width="3"/>'
                 '<ellipse cx="382" cy="252" rx="12" ry="8" fill="#ffffff" opacity="0.7" transform="rotate(-25 382 252)"/>')
    elif stone:
        body += facet_stone(400, 252, 58, "round") + prongs(400, 252, 58)
    return svg(body, metal, stone or ("diamond" if heart else None))

def earrings(metal, stone):
    body = ""
    for cx in (300, 500):
        body += f'<circle cx="{cx}" cy="430" r="72" fill="url(#stone)"/>'
        body += f'<ellipse cx="{cx-24}" cy="402" rx="22" ry="14" fill="#ffffff" opacity="0.8" transform="rotate(-28 {cx-24} 402)"/>'
        body += f'<circle cx="{cx}" cy="430" r="72" fill="none" stroke="#00000012" stroke-width="2"/>'
        body += f'<rect x="{cx-7}" y="330" width="14" height="36" rx="6" fill="url(#metal)"/>'
        body += f'<circle cx="{cx}" cy="326" r="12" fill="url(#metal)"/>'
    return svg(body, metal, stone)

def giftwrap():
    l, m, dk = "#c9b8e8", "#8e6fc4", "#5d4390"
    body = (f'<linearGradient id="box" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0%" stop-color="{m}"/><stop offset="100%" stop-color="{dk}"/></linearGradient>'
            '<rect x="220" y="330" width="360" height="280" rx="10" fill="url(#box)"/>'
            f'<rect x="200" y="290" width="400" height="70" rx="10" fill="{m}"/>'
            f'<rect x="378" y="290" width="44" height="320" fill="{l}"/>'
            f'<rect x="200" y="290" width="400" height="70" rx="10" fill="none" stroke="#00000014" stroke-width="2"/>'
            f'<path d="M 400,290 c -30,-60 -110,-64 -112,-16 c -2,42 70,34 112,16 z" fill="{l}" stroke="{m}" stroke-width="4"/>'
            f'<path d="M 400,290 c 30,-60 110,-64 112,-16 c 2,42 -70,34 -112,16 z" fill="{l}" stroke="{m}" stroke-width="4"/>'
            f'<circle cx="400" cy="288" r="16" fill="{dk}"/>')
    return svg(body)

def snake_pendant():
    """Hero: platinum snake coiled around an emerald drop."""
    body = chain_v(400, 60, 360, 260)
    body += '<rect x="386" y="352" width="28" height="38" rx="12" fill="url(#metal)"/>'
    body += facet_stone(400, 480, 82, "drop")
    # snake body coiling across the stone
    body += ('<path d="M 316,430 C 250,470 300,560 400,548 C 505,536 540,470 480,432" '
             'fill="none" stroke="url(#metal)" stroke-width="26" stroke-linecap="round"/>')
    body += ('<path d="M 316,430 C 250,470 300,560 400,548 C 505,536 540,470 480,432" '
             'fill="none" stroke="#ffffff" stroke-width="5" opacity="0.4"/>')
    # head
    body += ('<ellipse cx="482" cy="424" rx="26" ry="18" fill="url(#metal)" transform="rotate(-30 482 424)"/>'
             '<circle cx="490" cy="416" r="4" fill="#0e6b3a"/>')
    # tail tip
    body += '<circle cx="316" cy="430" r="9" fill="url(#metal)"/>'
    return svg(body, "platinum", "emerald")

IMAGES = {
    1:  ("snake-pendant-platinum-emerald", snake_pendant()),
    2:  ("birthstone-pendant-ruby",        pendant("ruby", "yellow_gold", "round")),
    3:  ("birthstone-pendant-sapphire",    pendant("sapphire", "platinum", "round")),
    4:  ("birthstone-pendant-amethyst",    pendant("amethyst", "yellow_gold", "round")),
    5:  ("k18-azuki-chain",                chain_only("yellow_gold", "azuki")),
    6:  ("venetian-chain",                 chain_only("yellow_gold", "venetian")),
    7:  ("solitaire-diamond-ring-platinum", ring("platinum", stone="diamond")),
    8:  ("heart-ring-pinkgold",            ring("pink_gold", heart=True)),
    9:  ("pearl-earrings-yellowgold",      earrings("yellow_gold", "pearl")),
    10: ("gift-wrapping",                  giftwrap()),
}

for pid, (slug, markup) in IMAGES.items():
    png = OUT / f"{slug}.png"
    cairosvg.svg2png(bytestring=markup.encode(), write_to=str(png), output_width=800, output_height=800)
    print(pid, png.name)
