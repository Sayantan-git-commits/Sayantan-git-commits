"""Draws the animated pictures of this profile into assets/ (dark and light versions).

Run from the repository root: python tools/art.py <folder with Inter and Playfair Display fonts>
Needs fontTools and uharfbuzz. Text is turned into outlines, so every viewer sees the same type.
"""
import io
import math
import random
import sys
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

FONTS = Path(sys.argv[1] if len(sys.argv) > 1 else 'fonts')
OUT = Path('assets')

# Dark: a fluorescence microscope (DAPI blue, GFP green, rhodamine pink, a yellow mask outline).
# Light: an H&E slide (pale pink glass, hematoxylin purple nuclei, eosin pink, a green outline).
PALETTES = {
    'dark': dict(bg='#070b16', panel='#0e1528', line='#22304f', ink='#e9edf8', muted='#8f9abd',
                 blue='#5b82ff', green='#3fe0a0', pink='#ff6b9a', hi='#ffd24a', cell_fill=0.10, nuc=0.8),
    'light': dict(bg='#fcf1f5', panel='#ffffff', line='#eccfda', ink='#2a1d52', muted='#76688f',
                  blue='#4b3a8f', green='#0f8a64', pink='#d95c88', hi='#d98a00', cell_fill=0.30, nuc=0.72),
}

STILL = '@media (prefers-reduced-motion: reduce){*{animation:none!important}}'


# ---------- type ----------
_fonts = {}


def _font(file, axes):
    key = (file, tuple(sorted(axes.items())))
    if key not in _fonts:
        tt = TTFont(FONTS / file)
        if 'fvar' in tt:
            pin = {a.axisTag: axes.get(a.axisTag, a.defaultValue) for a in tt['fvar'].axes}
            tt = instancer.instantiateVariableFont(tt, pin)
        data = io.BytesIO()
        tt.save(data)
        tt = TTFont(io.BytesIO(data.getvalue()))
        face = hb.Face(data.getvalue())
        _fonts[key] = (tt, hb.Font(face), face.upem)
    return _fonts[key]


def text(file, axes, words, size, x, y, fill, anchor='start', tracking=0.0, extra=''):
    """An outlined line of text and its width."""
    tt, font, upem = _font(file, axes)
    buf = hb.Buffer()
    buf.add_str(words)
    buf.guess_segment_properties()
    hb.shape(font, buf, {'kern': True, 'liga': True})
    glyphs, order, s = tt.getGlyphSet(), tt.getGlyphOrder(), size / upem
    pen = SVGPathPen(glyphs, ntos=lambda v: f'{v:.1f}'.rstrip('0').rstrip('.'))
    pos = 0.0
    for info, p in zip(buf.glyph_infos, buf.glyph_positions):
        glyphs[order[info.codepoint]].draw(TransformPen(pen, (s, 0, 0, -s, pos + p.x_offset * s, -p.y_offset * s)))
        pos += p.x_advance * s + tracking
    width = pos - tracking
    left = x - width if anchor == 'end' else x - width / 2 if anchor == 'middle' else x
    return f'<path transform="translate({left:.1f} {y:.1f})" fill="{fill}" d="{pen.getCommands()}" {extra}/>', width


# ---------- shapes ----------
def blob(cx, cy, a, b, rnd, points=26, wobble=0.05, square=2.6):
    """A smooth closed outline, like a hand-traced segmentation mask."""
    ph = [rnd.uniform(0, 6.3) for _ in range(3)]
    pts = []
    for i in range(points):
        t = 2 * math.pi * i / points
        c, s = math.cos(t), math.sin(t)
        r = 1 + wobble * (math.sin(2 * t + ph[0]) + 0.6 * math.sin(3 * t + ph[1]) + 0.4 * math.sin(5 * t + ph[2]))
        pts.append((cx + a * r * math.copysign(abs(c) ** (2 / square), c), cy + b * r * math.copysign(abs(s) ** (2 / square), s)))
    return closed_curve(pts), pts


def closed_curve(pts):
    n = len(pts)
    d = f'M{pts[0][0]:.1f} {pts[0][1]:.1f}'
    for i in range(n):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d += f'C{c1[0]:.1f} {c1[1]:.1f} {c2[0]:.1f} {c2[1]:.1f} {p2[0]:.1f} {p2[1]:.1f}'
    return d + 'Z'


def cells(P, rnd, count, w, h, avoid=None, keep=0.12, scale=1.0):
    """A field of drifting cells: membrane, cytoplasm and nucleus."""
    out = []
    kinds = ['green', 'blue', 'pink']
    tries = 0
    while len(out) < count and tries < count * 40:
        tries += 1
        cx, cy = rnd.uniform(-10, w + 10), rnd.uniform(-10, h + 10)
        inside = avoid and avoid[0] < cx < avoid[2] and avoid[1] < cy < avoid[3]
        if inside and rnd.random() > keep:
            continue
        rx = rnd.uniform(13, 32) * scale
        ry = rx * rnd.uniform(0.68, 0.95)
        rot = rnd.uniform(0, 180)
        kind = rnd.choices(kinds, weights=[0.45, 0.35, 0.2])[0]
        col = P[kind] if P is PALETTES['dark'] else P['pink']
        fade = 0.35 if inside else 1.0
        nx, ny = rnd.uniform(-0.2, 0.2) * rx, rnd.uniform(-0.15, 0.15) * ry
        body, _ = blob(0, 0, rx, ry, rnd, points=14, wobble=0.06, square=2)
        out.append(
            f'<g transform="translate({cx:.1f} {cy:.1f}) rotate({rot:.0f})" opacity="{fade}">'
            f'<g class="drift d{len(out) % 4}">'
            f'<path d="{body}" fill="{col}" fill-opacity="{P["cell_fill"]}" stroke="{col}" stroke-opacity=".55" stroke-width="1.2"/>'
            f'<ellipse cx="{nx:.1f}" cy="{ny:.1f}" rx="{rx * 0.42:.1f}" ry="{ry * 0.4:.1f}" fill="{P["blue"]}" fill-opacity="{P["nuc"]}"/>'
            f'<circle cx="{nx + rx * 0.1:.1f}" cy="{ny - ry * 0.08:.1f}" r="{max(1.4, rx * 0.08):.1f}" fill="{P["bg"]}" fill-opacity=".55"/>'
            '</g></g>')
    return ''.join(out)


DRIFT = ''.join(
    f'.d{i}{{animation:drift{i} {14 + i * 3}s ease-in-out infinite alternate}}'
    f'@keyframes drift{i}{{from{{transform:translate(0,0) rotate(0deg)}}to{{transform:translate({dx}px,{dy}px) rotate({r}deg)}}}}'
    for i, (dx, dy, r) in enumerate([(7, -5, 6), (-6, 6, -5), (5, 7, 4), (-8, -4, -7)]))


def svg(w, h, P, style, body, label):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{label}">'
            f'<title>{label}</title>'
            f'<style>.drift{{transform-box:fill-box;transform-origin:center}}{DRIFT}{style}{STILL}</style>'
            f'<defs><clipPath id="frame"><rect width="{w}" height="{h}" rx="18"/></clipPath></defs>'
            f'<g clip-path="url(#frame)"><rect width="{w}" height="{h}" fill="{P["bg"]}"/>{body}</g></svg>')


def graticule(P, w, h, step=24):
    dots = ''.join(f'<circle cx="{x}" cy="{y}" r=".9"/>' for x in range(step // 2, w, step) for y in range(step // 2, h, step))
    return f'<g fill="{P["muted"]}" opacity=".22">{dots}</g>'


# ---------- header ----------
def header(P, mode):
    w, h = 1200, 420
    rnd = random.Random(7)
    name, nw = text('PlayfairDisplay-Italic[wght].ttf', {'wght': 620}, 'Sayantan Chakraborty', 98, 86, 222, P['ink'])
    role, rw = text('Inter[opsz,wght].ttf', {'wght': 430, 'opsz': 24}, 'Machine learning engineer working on computer vision and AI systems', 25, 90, 276, P['muted'])
    box = (48, 104, 86 + max(nw, rw) + 74, 322)
    # Attention patches: a wave of weights sweeping the slide, strongest over the name.
    patches = []
    size = 30
    for row in range(h // size + 1):
        for col in range(w // size + 1):
            if rnd.random() > 0.55:
                continue
            x, y = col * size, row * size
            near = box[0] - 40 < x < box[2] + 40 and box[1] - 40 < y < box[3] + 20
            inside = box[0] < x < box[2] and box[1] < y < box[3]
            k = 'a3' if inside else 'a2' if near else 'a1'
            patches.append(f'<rect class="{k}" x="{x + 1}" y="{y + 1}" width="{size - 2}" height="{size - 2}" rx="3" style="animation-delay:{col * 0.11 + row * 0.035:.2f}s"/>')
    mask, pts = blob((box[0] + box[2]) / 2, (box[1] + box[3]) / 2, (box[2] - box[0]) / 2, (box[3] - box[1]) / 2, rnd, points=30, wobble=0.035, square=3.2)
    handles = ''.join(f'<rect class="handle" x="{x - 4:.1f}" y="{y - 4:.1f}" width="8" height="8" rx="1.5"/>' for x, y in pts[::4])
    scale_label, sw = text('Inter[opsz,wght].ttf', {'wght': 500, 'opsz': 14}, '50 µm', 14, 1130, 362, P['muted'], anchor='end')
    style = (f'.a1,.a2,.a3{{fill:{P["hi"]};opacity:0;animation:attn 9s ease-in-out infinite}}'
             '.a1{--peak:.06}.a2{--peak:.13}.a3{--peak:.2}'
             '@keyframes attn{0%,100%{opacity:0}9%{opacity:var(--peak)}22%{opacity:0}}'
             f'.outline{{fill:none;stroke:{P["hi"] if mode == "dark" else P["green"]};stroke-width:2.4;stroke-dasharray:1;stroke-dashoffset:1;animation:trace 12s ease-in-out infinite}}'
             '@keyframes trace{0%{stroke-dashoffset:1;opacity:1}22%{stroke-dashoffset:0}82%{stroke-dashoffset:0;opacity:1}94%,100%{stroke-dashoffset:0;opacity:0}}'
             f'.fillmask{{fill:{P["hi"] if mode == "dark" else "#ffffff"};opacity:0;animation:fillin 12s ease-in-out infinite}}'
             f'@keyframes fillin{{0%,20%{{opacity:0}}30%,80%{{opacity:{.06 if mode == "dark" else .55}}}94%,100%{{opacity:0}}}}'
             f'.handle{{fill:{P["bg"]};stroke:{P["hi"] if mode == "dark" else P["green"]};stroke-width:1.6;opacity:0;animation:handles 12s ease-in-out infinite}}'
             '@keyframes handles{0%,22%{opacity:0}27%,80%{opacity:1}92%,100%{opacity:0}}'
             '.title{animation:rise 1.4s cubic-bezier(.2,.7,.2,1) both}.sub{animation:rise 1.4s .25s cubic-bezier(.2,.7,.2,1) both}'
             '@keyframes rise{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:none}}'
             f'@media (prefers-reduced-motion: reduce){{.outline{{stroke-dashoffset:0}}.fillmask{{opacity:{.06 if mode == "dark" else .55}}}.handle{{opacity:1}}}}')
    body = (''.join(patches)
            + cells(P, rnd, 44, w, h, avoid=box, keep=0.03)
            + f'<path class="fillmask" d="{mask}"/><path class="outline" pathLength="1" d="{mask}"/>{handles}'
            + f'<g class="title">{name}</g><g class="sub">{role}</g>'
            + f'<g><rect x="1010" y="372" width="120" height="5" rx="1" fill="{P["ink"]}"/>{scale_label}</g>')
    return svg(w, h, P, style, body, 'Sayantan Chakraborty, machine learning engineer working on computer vision and AI systems')


# ---------- project pictures ----------
W, H = 600, 240


def card(x, y, w, h, P, rx=10, extra=''):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{P["panel"]}" stroke="{P["line"]}" stroke-width="1.4" {extra}/>'


def bars(x, y, widths, P, color=None, gap=11, h=6):
    return ''.join(f'<rect x="{x}" y="{y + i * gap}" width="{bw}" height="{h}" rx="3" fill="{color or P["muted"]}" opacity=".55"/>' for i, bw in enumerate(widths))


def context_runtime(P, mode):
    nodes = [(52, 52, 'blue'), (52, 108, 'green'), (52, 164, 'pink')]
    body = graticule(P, W, H)
    lanes = []
    for i, (x, y, c) in enumerate(nodes):
        d = f'M{x + 84} {y + 16} C{x + 170} {y + 16} {230} 122 {268} 122'
        lanes.append(f'<path id="lane{i}" d="{d}" fill="none" stroke="{P["line"]}" stroke-width="1.6"/>')
        body += card(x, y, 84, 34, P, 8) + f'<rect x="{x + 10}" y="{y + 10}" width="14" height="14" rx="4" fill="{P[c]}"/>' + bars(x + 32, y + 10, [38, 26], P, gap=9, h=5)
    body += ''.join(lanes)
    body += f'<path id="out" d="M372 122 C410 122 420 122 452 122" fill="none" stroke="{P["line"]}" stroke-width="1.6"/>'
    # The store: a cylinder of layered context.
    body += (f'<g><path d="M276 84 v76 a44 13 0 0 0 88 0 v-76" fill="{P["panel"]}" stroke="{P["ink"]}" stroke-width="1.6"/>'
             f'<ellipse cx="320" cy="84" rx="44" ry="13" fill="{P["panel"]}" stroke="{P["ink"]}" stroke-width="1.6"/>'
             + ''.join(f'<path class="layer" style="animation-delay:{i * .4}s" d="M276 {108 + i * 20} a44 13 0 0 0 88 0" fill="none" stroke="{P["hi"]}" stroke-width="1.6"/>' for i in range(3))
             + '</g>')
    body += card(452, 96, 98, 52, P, 10) + bars(466, 110, [62, 44, 54], P, gap=10, h=5)
    body += f'<path d="M532 112 l8 8 l-8 8" fill="none" stroke="{P["green"]}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>'
    for i, (_, _, c) in enumerate(nodes):
        for k in range(2):
            body += (f'<rect x="-7" y="-4.5" width="14" height="9" rx="2.5" fill="{P[c]}">'
                     f'<animateMotion dur="3s" begin="{i * .55 + k * 1.5:.2f}s" repeatCount="indefinite" rotate="auto"><mpath xlink:href="#lane{i}"/></animateMotion></rect>')
    body += (f'<rect x="-8" y="-5" width="16" height="10" rx="3" fill="{P["hi"]}">'
             '<animateMotion dur="1.5s" begin="0.8s" repeatCount="indefinite"><mpath xlink:href="#out"/></animateMotion></rect>')
    style = '.layer{opacity:.25;animation:fill 2.4s ease-in-out infinite}@keyframes fill{50%{opacity:1}}'
    return svg(W, H, P, style, body, 'Context from three coding agents flowing into one shared store and handed on')


def unet(P, mode):
    rnd = random.Random(3)
    body = graticule(P, W, H)
    # Input: a skin lesion under hair and bubbles.
    lesion, _ = blob(58, 120, 26, 21, rnd, points=16, wobble=0.12, square=2)
    hair = ''.join(f'<path d="M{rnd.uniform(18, 98):.0f} {rnd.uniform(68, 172):.0f} q{rnd.uniform(-20, 20):.0f} {rnd.uniform(-30, 30):.0f} {rnd.uniform(-40, 40):.0f} {rnd.uniform(20, 50):.0f}" fill="none" stroke="{P["ink"]}" stroke-opacity=".45" stroke-width="1.1"/>' for _ in range(6))
    bubbles = ''.join(f'<circle cx="{rnd.uniform(24, 92):.0f}" cy="{rnd.uniform(74, 166):.0f}" r="{rnd.uniform(2, 5):.1f}" fill="none" stroke="{P["muted"]}" stroke-opacity=".6"/>' for _ in range(6))
    body += (f'<clipPath id="slide"><rect x="16" y="70" width="84" height="100" rx="8"/></clipPath>'
             f'<rect x="16" y="70" width="84" height="100" rx="8" fill="{P["panel"]}"/>'
             f'<g clip-path="url(#slide)"><path d="{lesion}" fill="{P["pink"]}" fill-opacity=".55"/>{hair}{bubbles}</g>'
             f'<rect x="16" y="70" width="84" height="100" rx="8" fill="none" stroke="{P["line"]}" stroke-width="1.4"/>')
    order = 0
    levels = []
    for i in range(5):  # encoder down, bottleneck
        x, yc, hgt = 128 + i * 44, 64 + i * 30, 80 - i * 15
        levels.append((x, yc, hgt))
    blocks = ''
    for i, (x, yc, hgt) in enumerate(levels):
        for k in range(2):
            blocks += f'<rect class="act" style="animation-delay:{order * .22:.2f}s" x="{x + k * 11}" y="{yc - hgt / 2:.1f}" width="8" height="{hgt:.1f}" rx="2" fill="{P["blue"]}"/>'
        order += 1
    dec = []
    for i in range(3, -1, -1):  # decoder up
        x, yc, hgt = 128 + (8 - i) * 44, 64 + i * 30, 80 - i * 15
        dec.append((i, x, yc, hgt))
        for k in range(2):
            blocks += f'<rect class="act" style="animation-delay:{order * .22:.2f}s" x="{x + k * 11}" y="{yc - hgt / 2:.1f}" width="8" height="{hgt:.1f}" rx="2" fill="{P["green"]}"/>'
        order += 1
    skips = ''
    for i, x, yc, _ in dec:
        x0 = levels[i][0] + 19
        mid = (x0 + x) / 2
        skips += f'<path d="M{x0} {yc} H{x}" stroke="{P["muted"]}" stroke-opacity=".6" stroke-dasharray="3 4" stroke-width="1.2"/>'
        skips += f'<circle class="gate" style="animation-delay:{(8 - i) * .22:.2f}s" cx="{mid}" cy="{yc}" r="7" fill="{P["bg"]}" stroke="{P["hi"]}" stroke-width="2"/>'
    path = ' '.join(f'{"M" if j == 0 else "L"}{x + 9:.0f} {yc + hgt / 2 + 6:.0f}' for j, (x, yc, hgt) in enumerate(levels))
    body += skips + blocks
    # Output: the same lesion, cleanly outlined.
    body += f'<rect x="500" y="70" width="84" height="100" rx="8" fill="{P["panel"]}" stroke="{P["line"]}" stroke-width="1.4"/>'
    body += f'<g transform="translate(484 0)"><path class="maskfill" d="{lesion}"/><path class="maskline" pathLength="1" d="{lesion}"/></g>'
    body += f'<path d="M102 120 h18 M480 120 h16" stroke="{P["muted"]}" stroke-width="1.4"/>'
    out = P['hi'] if mode == 'dark' else P['green']
    style = ('.act{opacity:.35;animation:act 4.4s ease-in-out infinite}@keyframes act{0%,100%{opacity:.35}8%{opacity:1}22%{opacity:.35}}'
             '.gate{transform-box:fill-box;transform-origin:center;animation:gate 4.4s ease-in-out infinite}@keyframes gate{0%,100%{transform:scale(1)}8%{transform:scale(1.45)}20%{transform:scale(1)}}'
             f'.maskline{{fill:none;stroke:{out};stroke-width:2.4;stroke-dasharray:1;stroke-dashoffset:1;animation:draw 4.4s ease-in-out infinite}}'
             '@keyframes draw{0%,45%{stroke-dashoffset:1}75%,100%{stroke-dashoffset:0}}'
             f'.maskfill{{fill:{out};opacity:0;animation:mfill 4.4s ease-in-out infinite}}@keyframes mfill{{0%,70%{{opacity:0}}85%,100%{{opacity:.25}}}}'
             '@media (prefers-reduced-motion: reduce){.maskline{stroke-dashoffset:0}.maskfill{opacity:.25}.act{opacity:1}}')
    return svg(W, H, P, style, body, 'An attention U-Net turning a noisy skin image into a clean lesion outline')


def leads(P, mode):
    rnd = random.Random(11)
    body = graticule(P, W, H)
    srcs = [(54, 46, 'blue'), (54, 94, 'green'), (54, 142, 'pink'), (54, 190, 'hi')]
    for i, (x, y, c) in enumerate(srcs):
        body += f'<path id="s{i}" d="M{x + 16} {y} C150 {y} 190 120 232 120" fill="none" stroke="{P["line"]}" stroke-width="1.5"/>'
        body += f'<circle cx="{x}" cy="{y}" r="15" fill="{P["panel"]}" stroke="{P[c]}" stroke-width="2"/><circle cx="{x}" cy="{y}" r="5" fill="{P[c]}"/>'
        for k in range(3):
            body += f'<circle r="3.4" fill="{P[c]}"><animateMotion dur="2.6s" begin="{i * .3 + k * .87:.2f}s" repeatCount="indefinite"><mpath xlink:href="#s{i}"/></animateMotion></circle>'
    body += f'<path d="M232 84 L300 108 V132 L232 156 Z" fill="{P["panel"]}" stroke="{P["ink"]}" stroke-width="1.6" stroke-linejoin="round"/>'
    body += f'<path d="M300 120 H346" stroke="{P["line"]}" stroke-width="1.5"/>'
    heights = [52, 88, 40, 122, 70, 96]
    for i, hgt in enumerate(heights):
        best = hgt == max(heights)
        body += (f'<rect class="bar" style="animation-delay:{i * .18:.2f}s" x="{360 + i * 36}" y="{200 - hgt}" width="24" height="{hgt}" rx="4" '
                 f'fill="{P["hi"] if best else P["blue"]}" fill-opacity="{1 if best else .7}"/>')
    body += f'<path d="M358 201 H572" stroke="{P["line"]}" stroke-width="1.5"/>'
    style = ('.bar{transform-box:fill-box;transform-origin:50% 100%;animation:grow 5s cubic-bezier(.3,.7,.2,1) infinite}'
             '@keyframes grow{0%{transform:scaleY(.08)}30%,85%{transform:scaleY(1)}100%{transform:scaleY(.08)}}')
    return svg(W, H, P, style, body, 'Signals from four channels funnelled into scored leads')


def fact_check(P, mode):
    body = graticule(P, W, H)
    body += card(28, 66, 170, 108, P, 12) + bars(44, 84, [132, 112], P) + f'<rect class="claim" x="44" y="106" width="120" height="7" rx="3.5" fill="{P["pink"]}"/>' + bars(44, 128, [96, 124, 70], P)
    docs = [(262, 34), (262, 100), (262, 166)]
    for i, (x, y) in enumerate(docs):
        good = i == 1
        body += f'<path class="link" d="M198 120 C230 120 230 {y + 20} {x} {y + 20}" fill="none" stroke="{P["muted"]}" stroke-opacity=".7" stroke-width="1.4" stroke-dasharray="4 5"/>'
        body += card(x, y, 96, 42, P, 8, f'class="{"proof" if good else ""}"') + bars(x + 12, y + 11, [62, 48], P, gap=12, h=5)
    body += f'<path d="M358 120 H420" stroke="{P["line"]}" stroke-width="1.5"/>'
    body += f'<circle cx="480" cy="120" r="46" fill="{P["panel"]}" stroke="{P["line"]}" stroke-width="2"/>'
    body += f'<circle class="ring" pathLength="1" cx="480" cy="120" r="46" fill="none" stroke="{P["green"]}" stroke-width="4" transform="rotate(-90 480 120)"/>'
    body += f'<path class="tick" pathLength="1" d="M460 121 L474 135 L502 104" fill="none" stroke="{P["green"]}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>'
    style = ('.link{animation:flow 1.2s linear infinite}@keyframes flow{to{stroke-dashoffset:-18}}'
             f'.proof{{animation:proof 5s ease-in-out infinite}}@keyframes proof{{0%,25%{{stroke:{P["line"]}}}35%,85%{{stroke:{P["green"]};stroke-width:2.6}}100%{{stroke:{P["line"]}}}}}'
             '.ring{stroke-dasharray:1;stroke-dashoffset:1;animation:ring 5s ease-in-out infinite}@keyframes ring{0%,35%{stroke-dashoffset:1}60%,90%{stroke-dashoffset:0}100%{stroke-dashoffset:1}}'
             '.tick{stroke-dasharray:1;stroke-dashoffset:1;animation:tick 5s ease-in-out infinite}@keyframes tick{0%,58%{stroke-dashoffset:1}70%,90%{stroke-dashoffset:0}100%{stroke-dashoffset:1}}'
             '.claim{animation:claim 5s ease-in-out infinite}@keyframes claim{0%,100%{opacity:.5}15%,90%{opacity:1}}'
             '@media (prefers-reduced-motion: reduce){.ring,.tick{stroke-dashoffset:0}}')
    return svg(W, H, P, style, body, 'A claim checked against three sources, one of which confirms it')


def resumes(P, mode):
    body = graticule(P, W, H)
    for i, (rot, dx) in enumerate([(-9, 0), (-2, 18), (6, 36)]):
        top = i == 2
        body += (f'<g class="{"best" if top else ""}"><g transform="translate({46 + dx} 58) rotate({rot} 50 62)">'
                 + card(0, 0, 100, 124, P, 10)
                 + f'<circle cx="22" cy="24" r="10" fill="{P["blue"] if not top else P["green"]}" fill-opacity=".8"/>'
                 + bars(40, 18, [44, 30], P, gap=10, h=5) + bars(14, 50, [72, 60, 68, 46, 56], P, gap=12, h=5)
                 + '</g></g>')
    body += card(440, 58, 120, 124, P, 10) + f'<rect x="454" y="72" width="70" height="8" rx="4" fill="{P["ink"]}" opacity=".7"/>' + bars(454, 94, [92, 80, 88, 60, 76, 52], P, gap=12, h=5)
    body += f'<path class="link" d="M188 120 H254 M346 120 H440" stroke="{P["muted"]}" stroke-opacity=".7" stroke-width="1.4" stroke-dasharray="4 5"/>'
    body += f'<circle cx="300" cy="120" r="44" fill="none" stroke="{P["line"]}" stroke-width="7"/>'
    body += f'<circle class="score" pathLength="1" cx="300" cy="120" r="44" fill="none" stroke="{P["hi"]}" stroke-width="7" stroke-linecap="round" transform="rotate(-90 300 120)"/>'
    body += f'<circle cx="300" cy="120" r="5" fill="{P["hi"]}"/>'
    style = ('.link{animation:flow 1.2s linear infinite}@keyframes flow{to{stroke-dashoffset:-18}}'
             '.score{stroke-dasharray:1;stroke-dashoffset:1;animation:score 5s cubic-bezier(.3,.7,.2,1) infinite}@keyframes score{0%{stroke-dashoffset:1}45%,85%{stroke-dashoffset:.18}100%{stroke-dashoffset:1}}'
             '.best{animation:best 5s ease-in-out infinite}@keyframes best{0%,40%{transform:none}55%,85%{transform:translate(0,-10px)}100%{transform:none}}'
             '@media (prefers-reduced-motion: reduce){.score{stroke-dashoffset:.18}}')
    return svg(W, H, P, style, body, 'Resumes scored against a job description, the best match rising to the top')


def portfolio(P, mode):
    body = graticule(P, W, H)
    body += card(60, 26, 480, 190, P, 14)
    body += ''.join(f'<circle cx="{82 + i * 14}" cy="44" r="4" fill="{c}"/>' for i, c in enumerate([P['pink'], P['hi'], P['green']]))
    body += f'<rect x="136" y="37" width="200" height="14" rx="7" fill="{P["bg"]}" stroke="{P["line"]}"/>'
    body += f'<path d="M60 62 H540" stroke="{P["line"]}" stroke-width="1.4"/>'
    body += f'<g class="in" style="animation-delay:0s"><rect x="84" y="80" width="190" height="14" rx="7" fill="{P["ink"]}" opacity=".8"/>' + bars(84, 104, [150, 120], P, gap=11, h=6) + '</g>'
    body += f'<g class="in" style="animation-delay:.2s"><rect x="352" y="78" width="164" height="54" rx="10" fill="{P["blue"]}" fill-opacity=".85"/></g>'
    for i, c in enumerate(['green', 'pink', 'hi']):
        x = 84 + i * 148
        body += (f'<g class="in" style="animation-delay:{.4 + i * .18:.2f}s">'
                 f'<rect x="{x}" y="146" width="132" height="54" rx="10" fill="{P["bg"]}" stroke="{P["line"]}"/>'
                 f'<rect x="{x + 12}" y="158" width="26" height="26" rx="7" fill="{P[c]}"/>' + bars(x + 48, 160, [64, 46], P, gap=11, h=5) + '</g>')
    style = '.in{animation:in 5s cubic-bezier(.2,.7,.2,1) infinite}@keyframes in{0%{opacity:0;transform:translateY(12px)}18%,85%{opacity:1;transform:none}100%{opacity:0}}'
    return svg(W, H, P, style, body, 'A portfolio page building itself card by card')


# ---------- footer ----------
def footer(P, mode):
    w, h = 1200, 150
    rnd = random.Random(21)
    body = cells(P, rnd, 18, w, h, avoid=(470, 0, 730, 150), keep=0, scale=0.75)
    # One cell dividing into two, again and again.
    col = P['green'] if mode == 'dark' else P['pink']
    body += (f'<g transform="translate(600 75)">'
             f'<ellipse class="waist" rx="30" ry="22" fill="{col}" fill-opacity="{P["cell_fill"] + .05}" stroke="{col}" stroke-opacity=".6" stroke-width="1.4"/>'
             + ''.join(
                 f'<g class="half {side}"><circle r="26" fill="{col}" fill-opacity="{P["cell_fill"] + .05}" stroke="{col}" stroke-opacity=".7" stroke-width="1.4"/>'
                 f'<ellipse rx="11" ry="9" fill="{P["blue"]}" fill-opacity="{P["nuc"]}"/></g>' for side in ('left', 'right'))
             + '</g>')
    style = ('.half{animation-duration:7s;animation-iteration-count:infinite;animation-timing-function:ease-in-out}'
             '.left{animation-name:left}.right{animation-name:right}'
             '@keyframes left{0%,15%{transform:translate(0,0)}55%,80%{transform:translate(-46px,0)}100%{transform:translate(0,0)}}'
             '@keyframes right{0%,15%{transform:translate(0,0)}55%,80%{transform:translate(46px,0)}100%{transform:translate(0,0)}}'
             '.waist{transform-box:fill-box;transform-origin:center;animation:waist 7s ease-in-out infinite}'
             '@keyframes waist{0%,15%{transform:scale(1,1);opacity:1}40%{transform:scale(1.6,.5);opacity:.7}52%,88%{transform:scale(1.7,.15);opacity:0}100%{transform:scale(1,1);opacity:1}}')
    return svg(w, h, P, style, body, 'A cell dividing in two')


PIECES = {'header': header, 'context-runtime': context_runtime, 'attention-unet': unet, 'lead-intelligence': leads,
          'fact-check': fact_check, 'resume-screening': resumes, 'portfolio': portfolio, 'footer': footer}

if __name__ == '__main__':
    OUT.mkdir(exist_ok=True)
    for name, draw in PIECES.items():
        for mode, P in PALETTES.items():
            file = OUT / f'{name}-{mode}.svg'
            file.write_text(draw(P, mode), encoding='utf-8')
            print(f'{file}  {file.stat().st_size // 1024} KB')
