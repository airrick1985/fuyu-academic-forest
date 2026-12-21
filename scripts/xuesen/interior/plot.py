"""Check sheet of floor.json: python plot.py [A1 ...] -> work/check_<unit>.png, to compare with assets/images/layout."""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from shapely import Polygon

plt.rcParams['font.family'] = ['Arial Unicode MS']
work = Path(__file__).resolve().parents[3] / 'ignore/xuesen-interior'
F = json.loads((work / 'floor.json').read_text())
COL = dict(wood='#ead9bd', bath='#cfe3ea', deck='#d5d5d5')
for n in sys.argv[1:] or F['units']:
    u = F['units'][n]
    fig, ax = plt.subplots(figsize=(15, 15))
    for k, c in COL.items():
        for r in u[k]:
            ax.fill(*zip(*r['outer']), color=c)
    for r in u['walls']:
        ax.fill(*zip(*r['outer']), color='.25')
        for h in r['holes']:
            ax.fill(*zip(*h), color='w')
    for o in u['openings']:
        a, b = o['a'], o['b']
        ax.plot([a[0], b[0]], [a[1], b[1]], color='b' if o['kind'] == 'window' else 'r', lw=3)
        ax.text((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, f"{o['tag']} {o.get('style', o.get('sill'))}", fontsize=7, color='b' if o['kind'] == 'window' else 'r')
    for i, it in enumerate(u['furniture']):
        fx, fy = it['front']
        hx, hy = (it['w'] / 2, it['d'] / 2) if abs(fy) > abs(fx) else (it['d'] / 2, it['w'] / 2)
        x, y = it['x'], it['y']
        ax.plot([x - hx, x + hx, x + hx, x - hx, x - hx], [y - hy, y - hy, y + hy, y + hy, y - hy], color='g', lw=.8)
        ax.arrow(x, y, fx * .25, fy * .25, color='g', head_width=.06)
        ax.text(x, y, f"{it['kind']}{'*' if it['mirror'] else ''}\n{it.get('block', '')[:14]}", fontsize=6, ha='center', color='darkgreen')
    for g in u['glass']:
        ax.plot([g[0], g[2], g[2], g[0], g[0]], [g[1], g[1], g[3], g[3], g[1]], color='c')
    ax.set_aspect('equal')
    ax.grid(alpha=.3)
    x0, y0, x1, y1 = Polygon([p for r in u['walls'] for p in r['outer']]).bounds
    ax.set_xticks(range(int(x0) - 1, int(x1) + 2))
    ax.set_yticks(range(int(y0) - 1, int(y1) + 2))
    ax.set_title(n)
    fig.savefig(work / f'check_{n}.png', dpi=70, bbox_inches='tight')
    plt.close(fig)
