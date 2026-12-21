"""Which way the furniture faces: python facing.py [shell.json], after arrange.py.

A drawing block does not say which side is its front; kit.yaml does. A wrong or missing `front` turns the
piece round, and an L-shaped sofa turned a quarter is also stretched into the wrong rectangle.
Lists every sofa that does not face its television, every piece whose back is away from the walls, and
every chair that looks away from its desk. Exit code 1 if there is any."""
import json
import sys
from pathlib import Path

import numpy as np

shell = json.loads(Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parents[3] / 'ignore/xuesen-interior/shell.json').read_text())
BACKED = {'bed', 'toilet', 'basin_rect', 'basin_oval', 'wardrobe', 'tall_cabinet', 'low_cabinet', 'kitchen_run', 'fridge', 'appliance_tall',
          'tv_console', 'shower_set', 'sofa', 'sofa_l', 'desk'}
SOFAS = {'sofa', 'sofa_l'}
REACH = .25     # a cistern or a skirting may stand between a back and its wall

walls = [(np.array(f['a']), np.array(f['b'])) for f in shell['faces'] if f['f'] in ('paint', 'bath_m', 'bath_s', 'reveal') and f['group'] not in ('ground', 'void2')]
for s in shell['sills']:
    off = np.array(s['n']) * s['thick'] / 2
    walls.append((np.array(s['a']) - off, np.array(s['b']) - off))


def from_wall(p):
    return min(np.linalg.norm(a + np.clip((p - a) @ (b - a) / max((b - a) @ (b - a), 1e-9), 0, 1) * (b - a) - p) for a, b in walls)


at = lambda i: np.array([i['x'], i['y']])
wrong, seen = [], 0
for i in shell['furniture']:
    c, f = at(i), np.array(i['front'])
    mates = [j for j in shell['furniture'] if j['unit'] == i['unit']]
    say = lambda what: wrong.append(f"{i['unit']} {i['kind']} at {i['x']:.2f}, {i['y']:.2f} front {i['front']}: {what}")
    if i['kind'] in BACKED:
        seen += 1
        gap = from_wall(c - f * i['d'] / 2)
        if gap > REACH:
            say(f'its back is {gap:.2f} m from a wall')
    if i['kind'] in SOFAS:
        for tv in (j for j in mates if j['kind'] == 'tv_console'):
            v = at(tv) - c
            if v @ f < .7 * np.linalg.norm(v) or np.array(tv['front']) @ f > -.9:
                say('does not face the television')
    if i['kind'] == 'chair' and (desks := [j for j in mates if j['kind'] == 'desk']):
        seen += 1
        v = min((at(j) - c for j in desks), key=np.linalg.norm)
        if v @ f < .05:
            say('looks away from its desk')
print('\n'.join(wrong) or f'{seen} pieces face the right way')
sys.exit(bool(wrong))
