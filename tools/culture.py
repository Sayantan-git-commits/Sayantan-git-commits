"""Grows a petri dish from the last year of contributions: one cell per day, today in the middle.

Run by .github/workflows/culture.yml every day. Needs only Python and GITHUB_TOKEN.
"""
import json
import math
import os
import urllib.request
from pathlib import Path

USER = os.environ.get('PROFILE_USER', 'Sayantan-git-commits')
OUT = Path('assets')
PALETTES = {
    'dark': dict(bg='#070b16', line='#22304f', muted='#8f9abd', blue='#5b82ff', green='#3fe0a0', pink='#ff6b9a',
                 hi='#ffd24a', agar='#0c1424', fill=0.16),
    'light': dict(bg='#fcf1f5', line='#eccfda', muted='#76688f', blue='#4b3a8f', green='#0f8a64', pink='#d95c88',
                  hi='#d98a00', agar='#fff8fa', fill=0.3),
}
QUERY = ('query($u:String!){user(login:$u){contributionsCollection{contributionCalendar'
         '{weeks{contributionDays{date contributionCount}}}}}}')


def days():
    req = urllib.request.Request(
        'https://api.github.com/graphql', data=json.dumps({'query': QUERY, 'variables': {'u': USER}}).encode(),
        headers={'Authorization': f'bearer {os.environ["GITHUB_TOKEN"]}', 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=30) as reply:
        weeks = json.load(reply)['data']['user']['contributionsCollection']['contributionCalendar']['weeks']
    return [d['contributionCount'] for w in weeks for d in w['contributionDays']]


def draw(counts, P):
    w, h, cx, cy, R = 1200, 380, 600, 190, 168
    newest_first = counts[::-1]
    step = (R - 16) / math.sqrt(len(newest_first))
    dots, grown = [], []
    for k, n in enumerate(newest_first):
        r, a = step * math.sqrt(k + 0.5), k * 2.39996323
        x, y = cx + r * math.cos(a), cy + r * math.sin(a)
        if n == 0:
            dots.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2"/>')
            continue
        size = min(12.0, 4.5 + 2.6 * math.sqrt(n))
        col = P['blue'] if n == 1 else P['green'] if n < 4 else P['pink']
        grown.append(
            f'<g transform="translate({x:.1f} {y:.1f})"><g class="cell" style="animation-delay:{(k % 23) * 0.17:.2f}s">'
            f'<circle r="{size:.1f}" fill="{col}" fill-opacity="{P["fill"]}" stroke="{col}" stroke-opacity=".75" stroke-width="1.2"/>'
            f'<circle r="{size * 0.42:.1f}" fill="{P["blue"]}" fill-opacity=".85"/></g></g>')
    grid = ''.join(f'<circle cx="{x}" cy="{y}" r=".9"/>' for x in range(12, w, 24) for y in range(12, h, 24))
    style = ('.cell{transform-box:fill-box;transform-origin:center;animation:breathe 4.6s ease-in-out infinite}'
             '@keyframes breathe{0%,100%{transform:scale(1)}50%{transform:scale(1.18)}}'
             '.spin{transform-origin:600px 190px;animation:spin 240s linear infinite}@keyframes spin{to{transform:rotate(360deg)}}'
             '.today{transform-box:fill-box;transform-origin:center;animation:today 2.8s ease-out infinite}'
             '@keyframes today{0%{transform:scale(.4);opacity:.9}100%{transform:scale(2.6);opacity:0}}'
             '@media (prefers-reduced-motion: reduce){*{animation:none!important}}')
    label = f'{USER}: a petri dish of the last year, one cell for each day, brighter and bigger cells for days with more contributions'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{label}">'
            f'<title>{label}</title><style>{style}</style>'
            f'<defs><clipPath id="frame"><rect width="{w}" height="{h}" rx="18"/></clipPath></defs>'
            f'<g clip-path="url(#frame)"><rect width="{w}" height="{h}" fill="{P["bg"]}"/>'
            f'<g fill="{P["muted"]}" opacity=".22">{grid}</g>'
            f'<circle cx="{cx}" cy="{cy}" r="{R + 10}" fill="{P["agar"]}" stroke="{P["line"]}" stroke-width="2"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{R}" fill="none" stroke="{P["line"]}" stroke-width="1.2" stroke-dasharray="2 5"/>'
            f'<g class="spin"><g fill="{P["muted"]}" opacity=".45">{"".join(dots)}</g>{"".join(grown)}</g>'
            f'<circle class="today" cx="{cx}" cy="{cy}" r="9" fill="none" stroke="{P["hi"]}" stroke-width="2"/>'
            f'<path d="M{cx - 118} {cy - 122} A{R + 4} {R + 4} 0 0 1 {cx + 30} {cy - R - 1}" fill="none" stroke="#ffffff" stroke-opacity=".28" stroke-width="5" stroke-linecap="round"/>'
            '</g></svg>')


if __name__ == '__main__':
    counts = days()
    OUT.mkdir(exist_ok=True)
    for mode, P in PALETTES.items():
        (OUT / f'culture-{mode}.svg').write_text(draw(counts, P), encoding='utf-8')
    print(f'{len(counts)} days, {sum(1 for n in counts if n)} with contributions')
