#!/usr/bin/env python3
"""Génère games/les-aventuriers-du-rail/scenario.json et rejoue la partie d'exemple en vérifiant les règles.

On modifie ce script, jamais scenario.json (il serait écrasé). Lancer : python3 games/les-aventuriers-du-rail/gen.py
"""
import json, copy, math, os, re
from collections import Counter

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'scenario.json')
def T(fr, en): return {'fr': fr, 'en': en}

# ================================================================ règles (constantes)
ROUTE_POINTS = {1: 1, 2: 2, 3: 4, 4: 7, 5: 10, 6: 15}
N_WAGONS, N_HAND0, N_MARKET = 45, 4, 5
LONGEST_BONUS = 10

# ================================================================ plateau
BOARD_W, BOARD_H = 1420, 860
CARD = [60, 86]
TICKET = [132, 66]
TRACK = [8, 8, 800, 844]   # piste de score : boucle autour de la carte
MAP = [46, 70, 724, 742]

# Villes : centre (relatif à la zone carte), position de l'étiquette (dx, dy du centre de l'étiquette)
CITIES = {
    'van': ('Vancouver', (66, 112), (0, -17)),
    'sea': ('Seattle', (98, 168), (44, 2)),
    'por': ('Portland', (78, 240), (46, 4)),
    'sfo': ('San Francisco', (80, 452), (-2, 22)),
    'lax': ('Los Angeles', (210, 584), (-8, 22)),
    'lvg': ('Las Vegas', (300, 508), (-10, -18)),
    'phx': ('Phoenix', (372, 590), (0, 18)),
    'slc': ('Salt Lake City', (372, 372), (10, 22)),
    'hel': ('Helena', (380, 210), (-8, -18)),
    'cal': ('Calgary', (300, 64), (0, -17)),
    'den': ('Denver', (585, 410), (38, -14)),
    'sfe': ('Santa Fe', (560, 536), (46, -6)),
    'elp': ('El Paso', (530, 660), (50, 4)),
    'win': ('Winnipeg', (740, 98), (0, -17)),
}
# Coordonnées dessinées pour l'ancienne carte 800×690, mises à l'échelle de la carte entourée par la piste.
CITIES = {k: (n, (round(x * 0.9), round(y * 1.06)), (round(dx * 0.9), dy)) for k, (n, (x, y), (dx, dy)) in CITIES.items()}
GRAY = 'gray'
COLORS = ['pink', 'white', 'blue', 'yellow', 'orange', 'black', 'red', 'green']
HEX = {'pink': '#d873b8', 'white': '#f3f1ea', 'blue': '#2f6fd0', 'yellow': '#f0cb2e', 'orange': '#ef8a26',
       'black': '#2a2a2e', 'red': '#d8342c', 'green': '#2f9a48', GRAY: '#a8a39a'}
CNAME = {'pink': T('Violet', 'Purple'), 'white': T('Blanc', 'White'), 'blue': T('Bleu', 'Blue'), 'yellow': T('Jaune', 'Yellow'),
         'orange': T('Orange', 'Orange'), 'black': T('Noir', 'Black'), 'red': T('Rouge', 'Red'), 'green': T('Vert', 'Green'),
         'loco': T('Locomotive', 'Locomotive')}
CFR = {'pink': 'violet', 'white': 'blanc', 'blue': 'bleu', 'yellow': 'jaune', 'orange': 'orange', 'black': 'noir', 'red': 'rouge',
       'green': 'vert'}
DARK_TEXT = {'white', 'yellow'}

# Routes : id, ville, ville, longueur, couleur, côté (0 simple, -1/+1 pour les deux voies d'une route double)
ROUTES = [
    ('van-sea-a', 'van', 'sea', 1, GRAY, -1), ('van-sea-b', 'van', 'sea', 1, GRAY, 1),
    ('sea-por-a', 'sea', 'por', 1, GRAY, -1), ('sea-por-b', 'sea', 'por', 1, GRAY, 1),
    ('van-cal', 'van', 'cal', 3, GRAY, 0),
    ('sea-cal', 'sea', 'cal', 4, GRAY, 0),
    ('sea-hel', 'sea', 'hel', 6, 'yellow', 0),
    ('por-sfo-g', 'por', 'sfo', 5, 'green', -1), ('por-sfo-p', 'por', 'sfo', 5, 'pink', 1),
    ('por-slc', 'por', 'slc', 6, 'blue', 0),
    ('sfo-slc-o', 'sfo', 'slc', 5, 'orange', -1), ('sfo-slc-w', 'sfo', 'slc', 5, 'white', 1),
    ('sfo-lax-y', 'sfo', 'lax', 3, 'yellow', -1), ('sfo-lax-p', 'sfo', 'lax', 3, 'pink', 1),
    ('lax-lvg', 'lax', 'lvg', 2, GRAY, 0),
    ('lax-phx', 'lax', 'phx', 3, GRAY, 0),
    ('lax-elp', 'lax', 'elp', 6, 'black', 0),
    ('lvg-slc', 'lvg', 'slc', 3, 'orange', 0),
    ('slc-hel', 'slc', 'hel', 3, 'pink', 0),
    ('slc-den-r', 'slc', 'den', 3, 'red', -1), ('slc-den-y', 'slc', 'den', 3, 'yellow', 1),
    ('hel-cal', 'hel', 'cal', 4, GRAY, 0),
    ('hel-den', 'hel', 'den', 4, 'green', 0),
    ('hel-win', 'hel', 'win', 4, 'blue', 0),
    ('cal-win', 'cal', 'win', 6, 'white', 0),
    ('den-phx', 'den', 'phx', 5, 'white', 0),
    ('phx-elp', 'phx', 'elp', 3, GRAY, 0),
    ('phx-sfe', 'phx', 'sfe', 3, GRAY, 0),
    ('den-sfe', 'den', 'sfe', 2, GRAY, 0),
    ('sfe-elp', 'sfe', 'elp', 2, GRAY, 0),
]
RT = {r[0]: dict(id=r[0], a=r[1], b=r[2], n=r[3], color=r[4], side=r[5]) for r in ROUTES}
def twin(rid):
    """L'autre voie d'une route double, ou None."""
    r = RT[rid]
    if not r['side']: return None
    return next(k for k, o in RT.items() if k != rid and {o['a'], o['b']} == {r['a'], r['b']})

def city_name(c): return CITIES[c][0]

def space_geom(rid):
    """Centres et angle des cases d'une route (repère de la zone carte)."""
    r = RT[rid]
    (x1, y1), (x2, y2) = CITIES[r['a']][1], CITIES[r['b']][1]
    L = math.hypot(x2 - x1, y2 - y1); ux, uy = (x2 - x1) / L, (y2 - y1) / L
    px, py = -uy, ux
    off = r['side'] * 8
    r0 = 13; seg = (L - 2 * r0) / r['n']
    assert seg >= 24, (rid, 'route trop courte pour ses cases', seg)
    ln = min(28, seg - 4)
    ang = math.degrees(math.atan2(uy, ux))
    if ang > 90: ang -= 180
    if ang <= -90: ang += 180
    out = []
    for i in range(r['n']):
        d = r0 + seg * (i + 0.5)
        out.append((x1 + ux * d + px * off, y1 + uy * d + py * off))
    return out, ln, round(ang, 1)

# Plus court chemin (en nombre de cases) entre deux villes : la valeur d'un billet le suit sur la vraie carte.
def shortest(a, b):
    dist, todo = {a: 0}, {a}
    while todo:
        u = min(todo, key=lambda k: dist[k]); todo.remove(u)
        for r in RT.values():
            if u in (r['a'], r['b']):
                v = r['b'] if u == r['a'] else r['a']
                if dist[u] + r['n'] < dist.get(v, 1e9): dist[v] = dist[u] + r['n']; todo.add(v)
    return dist[b]

# Billets Destination (vrais billets de la carte des États-Unis ; ceux hors de notre extrait restent face cachée ou sont rendus)
TICKETS = {
    'tk-sea-lax': ('sea', 'lax', 9), 'tk-hel-lax': ('hel', 'lax', 8), 'tk-den-elp': ('den', 'elp', 4),
    'tk-por-phx': ('por', 'phx', 11), 'tk-cal-phx': ('cal', 'phx', 13), 'tk-cal-slc': ('cal', 'slc', 7),
    'tk-van-sfe': ('van', 'sfe', 13),
    'tk-lax-mia': ('Los Angeles', 'Miami', 20), 'tk-sea-nyc': ('Seattle', 'New York', 22),
    'tk-por-nas': ('Portland', 'Nashville', 17), 'tk-van-mtl': ('Vancouver', 'Montréal', 20),
    'tk-win-hou': ('Winnipeg', 'Houston', 12),
}
for k, (a, b, v) in TICKETS.items():
    if a in CITIES: assert shortest(a, b) == v, (k, shortest(a, b), v)
def tk_name(k):
    a, b, _ = TICKETS[k]
    return (CITIES[a][0] if a in CITIES else a), (CITIES[b][0] if b in CITIES else b)

PLAYERS = [
    {'id': 'p1', 'name': T('Alice', 'Alice'), 'color': '#c9302c'},
    {'id': 'p2', 'name': T('Bruno', 'Bruno'), 'color': '#2456b3'},
    {'id': 'p3', 'name': T('Chloé', 'Chloé'), 'color': '#23863e'}]
PIDS = ['p1', 'p2', 'p3']
PNAME = {'p1': 'Alice', 'p2': 'Bruno', 'p3': 'Chloé'}
PDOT = {'p1': '🔴', 'p2': '🔵', 'p3': '🟢'}

# ================================================================ zones
DOM = [820, 434, 452, 418]
THUMB = {'p2': {'x': 1288, 'y': 40, 'scale': 0.27}, 'p3': {'x': 1288, 'y': 200, 'scale': 0.27}}   # places de départ des vignettes
FULL = {'x': DOM[0], 'y': DOM[1], 'scale': 1}
view_of = {'p1': FULL, 'p2': THUMB['p2'], 'p3': THUMB['p3']}
def switch(p):
    """Met le domaine de p au premier plan : le joueur actif prend la place de vignette que p libère."""
    cur = next(q for q, v in view_of.items() if v is FULL)
    if cur != p: view_of[cur], view_of[p] = view_of[p], FULL
    out = {f'dom-{q}': view_of[q] for q in PIDS}
    assert len({json.dumps(v) for v in out.values()}) == len(PIDS), out   # jamais deux domaines au même endroit
    return out
zones = [
    dict(id='track', kind='track', layout='track', label=T("Piste de score", "Scoring track"), rect=TRACK,
         track={'from': 0, 'to': 99, 'path': 'loop', 'start': 'sw', 'every': 5}),
    dict(id='map', kind='area', layout='free', label=T("Plateau", "Map"), rect=MAP),
    dict(id='supply', kind='group', label=T("Réserve", "Supply"), rect=[820, 8, 452, 290]),
    dict(id='market', kind='row', group='supply', label=T("Cartes Wagon visibles", "Face-up Train cards"), rect=[830, 32, 432, 124],
         slots=True, places={'count': N_MARKET, 'size': CARD}),
    dict(id='deck', kind='deck', group='supply', label=T("Pioche", "Draw pile"), rect=[830, 166, 112, 124]),
    dict(id='discard', kind='discard', group='supply', label=T("Défausse", "Discard pile"), rect=[950, 166, 112, 124]),
    dict(id='tickets', kind='deck', group='supply', label=T("Billets Destination", "Destination Tickets"), rect=[1070, 166, 192, 124]),
    dict(id='aid', kind='area', layout='free', label=T("Points d'une route", "Route scoring"), rect=[820, 306, 452, 118]),
]
for p in PLAYERS:
    pid, nm = p['id'], p['name']['fr']
    x, y = DOM[0], DOM[1]
    g = dict(id=f'dom-{pid}', kind='group', owner=pid, label=T((f"Domaine d'{nm}" if nm[0] in 'AEIOUÉ' else f"Domaine de {nm}"), f"{nm}'s area"), rect=DOM)
    if pid != 'p1': g['view'] = THUMB[pid]
    zones += [
        g,
        dict(id=f'hand-{pid}', kind='hand', secret=True, owner=pid, group=f'dom-{pid}', layout='fan', label=T("Cartes Wagon en main", "Train cards in hand"),
             rect=[x + 10, y + 24, 432, 124]),
        dict(id=f'tick-{pid}', kind='area', secret=True, owner=pid, group=f'dom-{pid}', label=T("Billets Destination", "Destination Tickets"),
             rect=[x + 10, y + 156, 432, 182]),
        dict(id=f'wagz-{pid}', kind='pile', owner=pid, group=f'dom-{pid}', label=T("Wagons", "Trains"), rect=[x + 10, y + 346, 120, 70]),
        dict(id=f'wc-{pid}', kind='info', owner=pid, group=f'dom-{pid}', rect=[x + 140, y + 346, 302, 70]),
    ]
zones.append(dict(id='show', kind='area', layout='free', hidden=True, rect=MAP))

# ================================================================ composants
components, comp_ids = [], set()
def comp(**c):
    assert c['id'] not in comp_ids, c['id']
    comp_ids.add(c['id']); c.setdefault('image', None); components.append(c); return c['id']

SP = {}  # route -> ids des cases
for rid in RT:
    pts, ln, ang = space_geom(rid)
    SP[rid] = []
    for i, _ in enumerate(pts):
        SP[rid].append(comp(id=f'sp-{rid}-{i}', kind='token', shape='rect', size=[round(ln), 9], color=HEX[RT[rid]['color']]))
for c, (name, (cx, cy), _) in CITIES.items():
    comp(id=f'city-{c}', kind='token', shape='circle', size=[18, 18], color='#6b4e2e')
for c, (name, _, _) in CITIES.items():
    comp(id=f'lbl-{c}', kind='token', shape='none', size=[len(name) * 8 + 8, 14], value=name, textColor='#3a2a18')
def CITY(c): return [f'city-{c}', f'lbl-{c}']

def card_fields(color):
    if color == 'loco':
        stripes = [{'id': f's{i}', 'x': 0, 'y': i / 8, 'w': 1, 'h': 1 / 8, 'fill': HEX[c]} for i, c in enumerate(COLORS)]
        return stripes + [
            {'id': 'icon', 'x': 0.1, 'y': 0.22, 'w': 0.8, 'h': 0.42, 'fill': '#fffaf0', 'text': '🚂', 'size': 0.3},
            {'id': 'name', 'x': 0, 'y': 0.76, 'w': 1, 'h': 0.2, 'fill': '#2a2a2e', 'color': '#fff', 'text': CNAME['loco'], 'size': 0.1}]
    fg = '#2a2a2e' if color in DARK_TEXT else '#ffffff'
    return [{'id': 'bg', 'x': 0, 'y': 0, 'w': 1, 'h': 1, 'fill': HEX[color]},
            {'id': 'icon', 'x': 0, 'y': 0.15, 'w': 1, 'h': 0.5, 'text': '🚃', 'size': 0.3},
            {'id': 'name', 'x': 0, 'y': 0.74, 'w': 1, 'h': 0.2, 'color': fg, 'text': CNAME[color], 'size': 0.13, 'bold': True}]
CARD_COLOR = {}
def card(cid, color):
    CARD_COLOR[cid] = color
    return comp(id=cid, kind='card', back='🚃', fields=card_fields(color))

for k, (a, b, v) in TICKETS.items():
    na, nb = tk_name(k)
    comp(id=k, kind='card', size=TICKET, back='🎫', fields=[
        {'id': 'a', 'x': 0.04, 'y': 0.06, 'w': 0.68, 'h': 0.42, 'text': na, 'size': 0.17, 'align': 'start', 'bold': True},
        {'id': 'b', 'x': 0.04, 'y': 0.52, 'w': 0.68, 'h': 0.42, 'text': nb, 'size': 0.17, 'align': 'start', 'bold': True},
        {'id': 'v', 'x': 0.74, 'y': 0, 'w': 0.26, 'h': 1, 'fill': '#e7c66a', 'text': str(v), 'size': 0.36, 'bold': True}])
# Table des points des routes : une colonne par longueur (cases alignées)
AID_F = [{'id': 'hn', 'x': 0, 'y': 0, 'w': 0.22, 'h': 0.5, 'fill': '#e9e2d0', 'text': T('Cases', 'Spaces'), 'size': 0.26, 'bold': True},
         {'id': 'hp', 'x': 0, 'y': 0.5, 'w': 0.22, 'h': 0.5, 'fill': '#e7c66a', 'text': T('Points', 'Points'), 'size': 0.26, 'bold': True}]
for k, n in enumerate(sorted(ROUTE_POINTS)):
    x = 0.22 + k * 0.13
    AID_F += [{'id': f'n{n}', 'x': x, 'y': 0, 'w': 0.13, 'h': 0.5, 'fill': '#f6f1e4', 'text': str(n), 'size': 0.3},
              {'id': f'p{n}', 'x': x, 'y': 0.5, 'w': 0.13, 'h': 0.5, 'fill': '#f3dd9a', 'text': str(ROUTE_POINTS[n]), 'size': 0.32, 'bold': True}]
comp(id='aid-table', kind='tile', size=[432, 80], fields=AID_F)
def AIDC(n): return [f'aid-table:n{n}', f'aid-table:p{n}']
for pid in PIDS:
    comp(id=f'mk-{pid}', kind='pawn', shape='circle', size=[18, 18], owner=pid)
for pid in PIDS:
    comp(id=f'stock-{pid}', kind='pawn', shape='wagon', size=[46, 22], owner=pid)

# ================================================================ état et étapes
steps, state, prev = [], {}, None
SLOT_ZONES = {'market'}
views_now = {}

def put(cid, zone, **kw):
    if zone in SLOT_ZONES and 'index' not in kw:
        old = state.get(cid)
        if old and old['zone'] == zone and 'index' in old: kw['index'] = old['index']
        else:
            used = {v.get('index') for k, v in state.items() if v['zone'] == zone and k != cid}
            kw['index'] = next(i for i in range(99) if i not in used)
    p = {'zone': zone}; p.update(kw); state[cid] = p
def drop(cid): state.pop(cid, None)
def match(it, k, v):
    return (it == k or (it.endswith('*') and k.startswith(it[:-1])) or (it == '@null' and v is None)
            or (it.startswith('@') and v is not None and v['zone'] == it[1:]))
def resolve_seq(spec, delta):
    out, used = [], set()
    for grp in spec:
        ids = [k for k, v in delta.items() if k not in used and any(match(it, k, v) for it in grp)]
        assert ids, (spec, grp, list(delta))
        used.update(ids); out.append(ids)
    return out
def diff(a, b):
    d = {k: copy.deepcopy(v) for k, v in b.items() if a.get(k) != v}
    d.update({k: None for k in a if k not in b})
    return d
def H(*targets, style=None):
    out = []
    for t in targets:
        if isinstance(t, (list, tuple)): out += H(*t, style=style)
        else: out.append(t if isinstance(t, dict) else {'target': t, **({'style': style} if style else {})})
    return out
def CO(target, fr, en, pos='top', off=None):
    c = {'target': target, 'text': T(fr, en), 'position': pos}
    if off: c['offset'] = off
    return c
def AR(a, b, bend=None, label=None, off=None):
    x = {'from': a, 'to': b}
    if bend is not None: x['bend'] = bend
    if label: x['label'] = T(*label)
    if off: x['labelOffset'] = off
    return x
def beat(fr, en, do=None, hl=None, end=None, seq=None, callouts=None, arrows=None, camera=None):
    return dict(at=(fr, en), do=do, hl=hl, end=do is not None if end is None else end, seq=seq,
                callouts=callouts, arrows=arrows, camera=camera)

def dedupe(hl, st):
    """Pas deux contours au même endroit : une pièce dont la zone est déjà allumée ne l'est pas en plus."""
    zids = {z['id'] for z in zones}
    lit_zones = {h['target'] for h in hl if h['target'] in zids}
    out, seen = [], set()
    for h in hl:
        t = h['target']
        if t in seen or (t in st and isinstance(st[t], dict) and st[t].get('zone') in lit_zones): continue
        seen.add(t); out.append(h)
    return out
def announce(hl, d, before, after, prev_lit=()):
    """Mises en valeur qui annoncent un geste : la pièce (ou sa zone de départ si beaucoup bougent), et la zone
    d'arrivée des pièces qui changent de zone ; plus ce que le geste allume déjà, s'il est là avant lui."""
    zids = {z['id'] for z in zones}
    moved = [k for k in d if k in before]
    lit = moved if len(moved) <= 4 else []
    zone_of = lambda st, k: (st.get(k) or {}).get('zone') if isinstance(st.get(k), dict) else None
    changed = [k for k in d if zone_of(before, k) != zone_of(after, k)]
    dests = [zone_of(after, k) for k in changed if zone_of(after, k)]
    origins = [] if lit else [zone_of(before, k) for k in changed if zone_of(before, k)]
    own = [h for h in H(*(hl or [])) if (h['target'].split(':')[0].split('@')[0] in zids or h['target'].split(':')[0] in before)
           and h['target'] not in prev_lit]   # déjà allumé à la phrase d'avant : on n'accumule pas
    if len(set(dests)) > 3:   # changement de scène (plateau reposé) : seulement ce que le geste allume déjà
        return dedupe(own, before)
    pre = own + H(*lit) + H(*dict.fromkeys(dests + origins))
    if lit:   # la pièce allumée montre son départ : pas sa zone de départ en plus
        start = {zone_of(before, k) for k in lit} - set(dests)
        pre = [h for h in pre if h['target'] not in start]
    return dedupe(pre, before)

def step(id, chapter, fr, en, title=None, section=None, refs=None, hl=(), arrows=(), callouts=(), full=False,
         camera=None, beats=(), seq=None, zt=None, views=None):
    global prev
    for l, txt in (('fr', fr), ('en', en)):
        assert len(txt) <= 320, (id, l, len(txt))
        assert ':' not in txt, (id, l, 'deux-points dans la narration')
    s = {'id': id, 'chapter': chapter}
    if section: s['section'] = section
    if title: s['title'] = T(*title)
    if section: assert title, (id, 'titre obligatoire dans une section')
    if full or prev is None:
        s['state'] = copy.deepcopy(state)
    else:
        d = diff(prev, state)
        if d:
            s['delta'] = d
            if seq: s['sequence'] = resolve_seq(seq, d)
    if views: s['views'] = views
    if camera: s['camera'] = camera
    if hl: s['highlight'] = H(*hl)
    if arrows: s['arrows'] = list(arrows)
    if callouts: s['callouts'] = list(callouts)
    s['narration'] = T(fr, en)
    cur = copy.deepcopy(state)
    out = []
    def follows(prev_at, at, text):
        i = text.index(prev_at)
        m = re.search(r'[.!?…]\s+', text[i:])
        return m is not None and i + m.end() == text.index(at)
    def present(t):
        cid = t['target'] if isinstance(t, dict) else t
        return cid.split(':')[0] not in comp_ids or cid.split(':')[0] in state
    expanded = []
    for b in beats:
        expanded.append(b)
    for b in expanded:
        assert b['at'][0] in fr and b['at'][1] in en, (id, b['at'])
        if b.get('pre'):
            b = dict(b, hl=[t for t in H(*b['hl']) if present(t)])
            if not b['hl']: continue
        if out and not b['do'] and not b['end'] and out[-1].get('end') and \
                all(follows(out[-1]['at'][l], b['at'][i], txt) for i, (l, txt) in enumerate((('fr', fr), ('en', en)))):
            # La voix passe à la phrase suivante : ses mises en valeur remplacent celles du geste qui se termine.
            e = out[-1]
            if b['hl'] or b['callouts'] or b['arrows']:
                e['highlight'] = dedupe(H(*(b['hl'] or [])), state)
                for k in ('callouts', 'arrows'):
                    if b[k]: e[k] = b[k]
                    else: e.pop(k, None)
                if not e['highlight']: e.pop('highlight')
            if b['camera']: e['camera'] = b['camera']
            continue
        if b['do']: b['do']()
        e = {'at': T(*b['at'])}
        if b['end']: e['end'] = True
        d = diff(cur, state)
        if d:
            e['delta'] = d
            if b['seq']: e['sequence'] = resolve_seq(b['seq'], d)
        if b['camera']: e['camera'] = b['camera']
        if b['hl']: e['highlight'] = H(*b['hl'])
        if b['arrows']: e['arrows'] = b['arrows']
        if b['callouts']: e['callouts'] = b['callouts']
        if 'highlight' in e: e['highlight'] = dedupe(e['highlight'], state)
        # Geste en fin de phrase pas encore annoncé : au début de sa phrase, on allume la pièce (son origine) et sa
        # destination. Si la phrase précédente finit par un geste, c'est le même instant : on remplace ses mises
        # en valeur (la voix est déjà passée à cette phrase).
        if b['do'] and b['end'] and d and fr.index(b['at'][0]) > 0 and not (out and out[-1]['at'] == e['at'] and not out[-1].get('end')):
            prev_lit = {h['target'] for h in (out[-1].get('highlight', []) if out else s.get('highlight', []))}
            pre = announce(b['hl'], d, cur, state, prev_lit)
            if pre:
                if out and out[-1].get('end') and all(follows(out[-1]['at'][l], b['at'][i], txt) for i, (l, txt) in enumerate((('fr', fr), ('en', en)))):
                    out[-1]['highlight'] = pre
                    out[-1].pop('callouts', None); out[-1].pop('arrows', None)
                else:
                    out.append({'at': T(*b['at']), 'highlight': pre})
        out.append(e)
        cur = copy.deepcopy(state)
    if out: s['beats'] = out
    if zt: s['zoneText'] = zt() if callable(zt) else zt
    if refs: s['sourceRefs'] = refs
    steps.append(s); prev = copy.deepcopy(state)

def do_all(*fns):
    def run():
        for f in fns: f()
    return run

# ================================================================ mécanique du jeu
deck, discard_pile, market = [], [], [None] * N_MARKET     # pioche (dessus = fin de liste)
hands = {p: [] for p in PIDS}
tickets_deck = []                                          # dessus = fin de liste
tickets_of = {p: [] for p in PIDS}
owner = {}                                                 # route -> joueur
wagons = {p: N_WAGONS for p in PIDS}
points = {p: 0 for p in PIDS}
N_PLAYERS = len(PIDS)

def place_deck():
    for i, cid in enumerate(deck): put(cid, 'deck', index=i, faceUp=False)
def place_discard():
    for i, cid in enumerate(discard_pile): put(cid, 'discard', index=i)
def place_hand(p):
    order = {c: i for i, c in enumerate(COLORS + ['loco'])}
    hands[p].sort(key=lambda c: (order[CARD_COLOR[c]], c))
    for i, cid in enumerate(hands[p]): put(cid, f'hand-{p}', index=i)
def place_tickets_deck():
    for i, k in enumerate(tickets_deck): put(k, 'tickets', index=i, faceUp=False)
def place_tickets(p):
    for i, k in enumerate(tickets_of[p]): put(k, f'tick-{p}', index=i)

def draw_blind(p):
    cid = deck.pop(); hands[p].append(cid); place_hand(p); return cid
def refill(slot):
    cid = deck.pop(); market[slot] = cid; put(cid, 'market', index=slot); return cid
def take_face_up(p, slot, first=True):
    cid = market[slot]
    assert cid, slot
    if not first: assert CARD_COLOR[cid] != 'loco', 'Locomotive visible interdite en deuxième carte'
    market[slot] = None; hands[p].append(cid); place_hand(p)
    return cid
def locos_up(): return sum(1 for c in market if c and CARD_COLOR[c] == 'loco')

def can_pay(rid, cards):
    r = RT[rid]
    if len(cards) != r['n']: return False
    cols = {CARD_COLOR[c] for c in cards} - {'loco'}
    if len(cols) > 1: return False
    return r['color'] == GRAY or not cols or cols == {r['color']}
def claim_cards(p, rid, cards):
    """Le joueur défausse ses cartes (vérifie la couleur, la longueur, la route libre et la route double)."""
    assert rid not in owner, (rid, 'déjà prise')
    tw = twin(rid)
    if tw:
        assert owner.get(tw) != p, (rid, 'un joueur ne prend jamais les deux voies')
        assert not (N_PLAYERS <= 3 and tw in owner), (rid, 'à 2 ou 3 joueurs, une seule voie des routes doubles')
    assert all(c in hands[p] for c in cards), (p, cards)
    assert can_pay(rid, cards), (rid, [CARD_COLOR[c] for c in cards])
    assert wagons[p] >= RT[rid]['n'], (p, 'pas assez de wagons')
    for c in cards: hands[p].remove(c); discard_pile.append(c)
    place_hand(p); place_discard()
def claim_wagons(p, rid):
    owner[rid] = p
    pts, ln, ang = space_geom(rid)
    for i, (cx, cy) in enumerate(pts):
        wid = f'w-{p}-{rid}-{i}'
        if wid not in comp_ids: comp(id=wid, kind='pawn', shape='wagon', size=[round(ln) - 1, 18], owner=p, source=f'stock-{p}')
        put(wid, 'map', x=round(cx - (ln - 1) / 2, 1), y=round(cy - 9, 1), rotate=ang)
    wagons[p] -= RT[rid]['n']
def place_markers():
    for p in PIDS: put(f'mk-{p}', 'track', value=points[p])
def score_route(p, rid):
    points[p] += ROUTE_POINTS[RT[rid]['n']]; place_markers()
def W(p, rid): return [f'w-{p}-{rid}-{i}' for i in range(RT[rid]['n'])]

def wc_text(p):
    return T(f"🚃 {wagons[p]} wagons restants", f"🚃 {wagons[p]} trains left")
def ZT(*extra):
    z = {}
    for p in PIDS: z[f'wc-{p}'] = wc_text(p)
    return z

def connected(p, a, b, extra=()):
    mine = [RT[r] for r, o in owner.items() if o == p] + [RT[r] for r in extra]
    seen, todo = {a}, [a]
    while todo:
        u = todo.pop()
        for r in mine:
            if u in (r['a'], r['b']):
                v = r['b'] if u == r['a'] else r['a']
                if v not in seen: seen.add(v); todo.append(v)
    return b in seen
def longest_path(p):
    """Plus long chemin continu (chaque route au plus une fois, villes repassables). Rend (longueur, routes)."""
    mine = [r for r, o in owner.items() if o == p]
    best = (0, [])
    def dfs(city, used, length):
        nonlocal best
        if length > best[0]: best = (length, list(used))
        for r in mine:
            if r in used: continue
            R = RT[r]
            if city in (R['a'], R['b']):
                used.append(r); dfs(R['b'] if city == R['a'] else R['a'], used, length + R['n']); used.pop()
    for c in CITIES: dfs(c, [], 0)
    return best

# ---------------------------------------------------------------- cartes Wagon de la partie (ordre de la pioche)
# Distribution : 4 cartes par joueur, puis 5 visibles, puis les cartes piochées pendant les tours montrés.
DEAL = {'p1': ['pink', 'pink', 'orange', 'loco'], 'p2': ['blue', 'blue', 'red', 'white'], 'p3': ['green', 'green', 'green', 'black']}
MARKET0 = ['red', 'pink', 'yellow', 'loco', 'blue']
DRAWS = ['loco', 'pink', 'green', 'loco', 'loco', 'loco',    # tours d'Alice, Bruno, Chloé, puis la rangée qui reçoit une 3e Locomotive
         'orange', 'black', 'pink', 'white', 'red',          # cinq nouvelles cartes visibles
         'yellow', 'blue', 'black', 'white', 'green', 'red', 'orange']   # reste de la pioche montrée
order = []
for p in PIDS: order += [(f'k-{p}-{i}', c) for i, c in enumerate(DEAL[p])]
order += [(f'k-m{i}', c) for i, c in enumerate(MARKET0)]
order += [(f'k-d{i}', c) for i, c in enumerate(DRAWS)]
for cid, c in order: card(cid, c)
deck = [cid for cid, _ in reversed(order)]

# Billets : 3 par joueur, puis la pioche de Bruno en cours de partie, puis le reste face cachée.
TK_DEAL = {'p1': ['tk-sea-lax', 'tk-hel-lax', 'tk-lax-mia'], 'p2': ['tk-den-elp', 'tk-por-phx', 'tk-sea-nyc'],
           'p3': ['tk-cal-phx', 'tk-cal-slc', 'tk-por-nas']}
TK_LATER = ['tk-van-sfe', 'tk-van-mtl', 'tk-win-hou']
tk_order = [k for p in PIDS for k in TK_DEAL[p]] + TK_LATER
tickets_deck = list(reversed(tk_order))

# ================================================================ état initial (matériel rangé)
def place_map():
    for rid in RT:
        pts, ln, ang = space_geom(rid)
        for i, (cx, cy) in enumerate(pts):
            put(SP[rid][i], 'map', x=round(cx - ln / 2, 1), y=round(cy - 4.5, 1), rotate=ang)
    for c, (name, (cx, cy), (dx, dy)) in CITIES.items():
        put(f'city-{c}', 'map', x=cx - 9, y=cy - 9)
        w = len(name) * 8 + 8
        put(f'lbl-{c}', 'map', x=round(cx + dx - w / 2), y=cy + dy - 7)
place_map(); place_markers(); put('aid-table', 'aid', x=10, y=30)
place_deck(); place_tickets_deck()
for p in PIDS: put(f'stock-{p}', f'wagz-{p}')

R = lambda *rids: [s for r in rids for s in SP[r]]   # cases de routes (cibles)
REFS_MAT = ['s1#p2']

# ================================================================ goal
step('goal-intro', 'goal',
     "Dans Les Aventuriers du Rail, chaque joueur construit des lignes de chemin de fer à travers l'Amérique du Nord. Il pose ses wagons sur des routes pour relier entre elles les villes de ses billets.",
     "In Ticket to Ride, players build railway lines across North America. They place their trains on routes to link the cities on their tickets.",
     hl=['map'], zt=ZT())
step('goal-win', 'goal',
     "Chaque joueur marque des points en prenant des routes, puis en fin de partie grâce à ses billets réussis et au plus long chemin. Celui qui a le plus de points gagne.",
     "Players score points by claiming routes, then at the end of the game for completed tickets and the longest path. The player with the most points wins.",
     hl=['track', 'aid'])

# ================================================================ components
step('comp-map', 'components',
     "Le plateau relie les villes par des routes. Chaque route est une rangée de cases colorées, longue d'une à six cases. Notre exemple ne montre que l'ouest du plateau.",
     "The map links cities with routes. Each route is a row of colored spaces, one to six spaces long. Our example only shows the western part of the map.",
     title=('Le plateau', 'The map'), refs=['s1#p2', 's1#p3'], hl=['map'],
     beats=[beat("Chaque route est", "Each route is", hl=R('sea-hel', 'van-sea-a') + CITY('sea') + CITY('hel') + CITY('van'),
                 callouts=[CO('sp-sea-hel-4', "Six cases jaunes", "Six yellow spaces", 'bottom'),
                           CO('sp-van-sea-a-0', "Une case grise", "One gray space", 'left', [-20, -30])])])
step('comp-gray', 'components',
     "La couleur d'une route indique les cartes qu'il faut pour la prendre. La route de Seattle à Helena est jaune, il faut donc six cartes jaunes. Les routes grises, comme celle de Seattle à Calgary, acceptent n'importe quelle couleur, du moment que toutes les cartes sont de la même couleur.",
     "A route's color shows which cards are needed to claim it. Seattle to Helena is yellow, so it takes six yellow cards. Gray routes, like Seattle to Calgary, accept any color, as long as all the cards are the same color.",
     title=('Couleurs des routes', 'Route colors'), refs=['s1#p3'],
     hl=R('sea-hel') + CITY('sea') + CITY('hel'),
     beats=[beat("La route de Seattle à Helena", "Seattle to Helena", hl=R('sea-hel') + CITY('sea') + CITY('hel'),
                 callouts=[CO('sp-sea-hel-4', "Jaune : six cartes jaunes", "Yellow: six yellow cards", 'bottom')]),
            beat("Les routes grises", "Gray routes", hl=R('sea-cal') + CITY('sea') + CITY('cal'),
                 callouts=[CO('sp-sea-cal-2', "Grise : une seule couleur, au choix", "Gray: any one color", 'top')])])
step('comp-double', 'components',
     "Entre certaines villes, deux voies côte à côte forment une route double. Portland et San Francisco sont reliées par une voie verte et une voie violette.",
     "Between some cities, two tracks side by side form a double route. Portland and San Francisco are linked by a green track and a purple track.",
     title=('Routes doubles', 'Double routes'), refs=['s1#p3'],
     hl=R('por-sfo-g', 'por-sfo-p') + CITY('por') + CITY('sfo'),
     callouts=[CO('sp-por-sfo-p-2', "Route double", "Double route", 'right')])

# Catalogue des cartes Wagon : une carte de chaque couleur, sortie de la pioche puis remise
cat = {}
for cid, c in reversed(order):   # la première carte de chaque couleur trouvée depuis le dessus
    if c not in cat: cat[c] = cid
CAT = [cat[c] for c in COLORS] + [cat['loco']]
def show_cards():
    for i, cid in enumerate(CAT):
        put(cid, 'show', x=16 + i * 74 + (16 if i == 8 else 0), y=250, scale=1.05)
def back_to_deck(): place_deck()
show_cards()
step('comp-cards', 'components',
     "Les cartes Wagon existent en huit couleurs, les mêmes que les routes. Pour prendre une route rouge, il faut des cartes rouges.",
     "Train cards come in eight colors, the same as the routes. To claim a red route, it takes red cards.",
     title=('Cartes Wagon', 'Train cards'), refs=['s1#p2'], hl=CAT[:8], seq=[[c] for c in CAT])
step('comp-loco', 'components',
     "La Locomotive est multicolore. C'est un joker qui remplace une carte de n'importe quelle couleur.",
     "The Locomotive is multicolored. It is a wild card that can stand in for a card of any color.",
     title=('Locomotive', 'Locomotive'), refs=['s1#p2', 's1#p3'], hl=[CAT[8]],
     callouts=[CO(CAT[8], "Joker", "Wild card", 'top')])

# Billet présenté de près
back_to_deck()
put('tk-sea-lax', 'show', x=470, y=200, scale=1.6)
step('comp-ticket', 'components',
     "Un billet Destination indique deux villes et une valeur. Si un joueur relie Seattle et Los Angeles par ses propres routes avant la fin, il gagne neuf points. Sinon, il perd neuf points.",
     "A Destination Ticket shows two cities and a value. If a player links Seattle and Los Angeles with their own routes before the end, they score nine points. If not, they lose nine points.",
     title=('Billets Destination', 'Destination Tickets'), refs=['s1#p2', 's1#p4', 's1#p4'],
     hl=['tk-sea-lax'], seq=[['k-*'], ['tk-sea-lax']],
     beats=[beat("Si un joueur relie", "If a player links", hl=['tk-sea-lax:a', 'tk-sea-lax:b'] + CITY('sea') + CITY('lax')),
            beat("Sinon", "If not", hl=['tk-sea-lax:v'], callouts=[CO('tk-sea-lax:v', "+9 réussi, −9 raté", "+9 completed, −9 failed", 'top')])])
place_tickets_deck()
step('comp-blocks', 'components',
     "À droite, la réserve contient la pioche de cartes Wagon, les cartes visibles, la défausse et la pile des billets. Autour du plateau court la piste de score. En bas, le domaine du joueur dont c'est le tour, avec ses cartes, ses billets et ses wagons, et ceux des autres joueurs en petit à droite.",
     "On the right, the supply holds the Train card draw pile, the face-up cards, the discard pile and the ticket pile. Around the map runs the scoring track. At the bottom is the active player's area, with their cards, tickets and trains, and the other players' areas are shown smaller on the right.",
     title=('Organisation', 'Layout'), refs=['s1#p2'], hl=['supply'],
     beats=[beat("Autour du plateau", "Around the map", hl=['track']),
            beat("En bas", "At the bottom", hl=['dom-p1', 'dom-p2', 'dom-p3'])])

# ================================================================ setup
step('setup-wagons', 'setup',
     "On joue de deux à cinq joueurs. Chaque joueur prend les quarante-cinq wagons de sa couleur. Son marqueur de score part de zéro.",
     "The game is for two to five players. Each player takes the forty-five trains of their color. Their scoring marker starts at zero.",
     title=('Wagons', 'Trains'), refs=['s1#p2'],
     hl=['stock-p1', 'wc-p1', 'dom-p2', 'dom-p3'],
     beats=[beat("Son marqueur", "Their scoring marker", hl=['stock-p1', 'wc-p1', 'mk-p1', 'mk-p2', 'mk-p3', 'track@t0'])])

def deal_to(p):
    def run():
        for _ in range(N_HAND0): draw_blind(p)
    return run
# La pioche est distribuée joueur par joueur (4 cartes d'Alice, puis Bruno, puis Chloé) : même résultat visible.
step('setup-deal', 'setup',
     "On mélange les cartes Wagon. Chaque joueur en reçoit quatre.",
     "Shuffle the Train cards. Deal four to each player.",
     title=('Cartes en main', 'Starting hand'), refs=['s1#p2'], hl=['deck'],
     beats=[beat("Chaque joueur", "Deal four", do=do_all(deal_to('p1'), deal_to('p2'), deal_to('p3')),
                 seq=[['@hand-p1'], ['@hand-p2'], ['@hand-p3']], hl=['deck', 'hand-p1', 'dom-p2', 'dom-p3'])])
for p in PIDS: assert Counter(CARD_COLOR[c] for c in hands[p]) == Counter(DEAL[p]), p

def reveal_market():
    for i in range(N_MARKET): refill(i)
step('setup-market', 'setup',
     "On retourne ensuite les cinq cartes du dessus de la pioche. Elles restent visibles à côté de la pioche.",
     "Then turn over the top five cards of the draw pile. They stay face up next to the pile.",
     title=('Cinq cartes visibles', 'Five face-up cards'), refs=['s1#p2'], hl=['deck', 'market'],
     beats=[beat("On retourne", "Then turn over", do=reveal_market, seq=[[f'k-m{i}'] for i in range(5)], hl=['deck', 'market'])])
assert [CARD_COLOR[c] for c in market] == MARKET0

def deal_tickets(p):
    def run():
        for _ in range(3): tickets_of[p].append(tickets_deck.pop())
        place_tickets(p)
    return run
step('setup-tickets', 'setup',
     "Chaque joueur reçoit aussi trois billets Destination. Il doit en garder au moins deux, et peut garder les trois.",
     "Each player also gets three Destination Tickets. They must keep at least two, and may keep all three.",
     title=('Billets de départ', 'Starting tickets'), refs=['s1#p2', 's1#p4'], hl=['tickets'],
     beats=[beat("Chaque joueur", "Each player", do=do_all(deal_tickets('p1'), deal_tickets('p2'), deal_tickets('p3')),
                 seq=[['@tick-p1'], ['@tick-p2'], ['@tick-p3']], hl=['tickets', 'tick-p1', 'dom-p2', 'dom-p3'])])
for p in PIDS: assert tickets_of[p] == TK_DEAL[p], p

def return_ticket(p, k):
    def run():
        tickets_of[p].remove(k); tickets_deck.insert(0, k); place_tickets(p); place_tickets_deck()
    return run
step('setup-keep', 'setup',
     "Alice garde les billets de Seattle à Los Angeles et d'Helena à Los Angeles, qui vont bien ensemble. Celui de Los Angeles à Miami est trop loin pour elle, alors elle le remet sous la pile des billets. Bruno et Chloé rendent aussi un billet chacun.",
     "Alice keeps Seattle to Los Angeles and Helena to Los Angeles, two tickets that work well together. Los Angeles to Miami is too far for her, so she puts it under the ticket pile. Bruno and Chloé also return one ticket each.",
     title=('Garder ses billets', 'Keeping tickets'), refs=['s1#p2', 's1#p4'],
     hl=['tk-sea-lax', 'tk-hel-lax'],
     beats=[beat("Celui de Los Angeles", "Los Angeles to Miami", do=return_ticket('p1', 'tk-lax-mia'), hl=['tk-lax-mia', 'tickets']),
            beat("Bruno et Chloé", "Bruno and Chloé", do=do_all(return_ticket('p2', 'tk-sea-nyc'), return_ticket('p3', 'tk-por-nas')),
                 seq=[['tk-sea-nyc'], ['tk-por-nas']], hl=['tickets', 'dom-p2', 'dom-p3'])])
for p in PIDS: assert len(tickets_of[p]) >= 2
step('setup-first', 'setup',
     "Les billets restent secrets jusqu'à la fin de la partie. Ici, on les montre pour suivre l'exemple. Le joueur qui a le plus voyagé commence, ici Alice, puis on joue dans le sens des aiguilles d'une montre.",
     "Tickets stay secret until the end of the game. Here they are shown so the example is easy to follow. The most experienced traveler goes first, here Alice, then play continues clockwise.",
     title=('Premier joueur', 'First player'), refs=['s1#p2'], hl=['tick-p1'],
     beats=[beat("Le joueur qui a", "The most experienced", hl=['dom-p1'])])

# ================================================================ turn
step('turn-actions', 'turn',
     "À son tour, chaque joueur fait une seule action parmi trois. Il peut piocher des cartes Wagon. Il peut aussi prendre une route sur le plateau. Ou bien il pioche des billets Destination.",
     "On their turn, each player takes exactly one of three actions. They can draw Train cards. They can also claim a route on the map. Or they can draw Destination Tickets.",
     title=('Une action par tour', 'One action per turn'), section='actions', refs=['s1#p2'], hl=['market', 'deck', 'map', 'tickets'],
     beats=[beat("Il peut piocher des cartes", "They can draw Train", hl=['market', 'deck']),
            beat("Il peut aussi prendre", "They can also claim", hl=['map']),
            beat("Ou bien il pioche", "Or they can", hl=['tickets'])])

# --- Alice pioche
step('turn-draw-alice', 'turn',
     "Pour piocher, on prend deux cartes Wagon, visibles ou cachées. Alice choisit d'abord la carte violette visible. Sa place est aussitôt remplie avec la carte du dessus de la pioche. Puis Alice prend une carte cachée sur la pioche.",
     "To draw, a player takes two Train cards, face up or from the pile. Alice first picks the face-up purple card. Its space is refilled at once with the top card of the draw pile. Then Alice takes a card from the top of the pile.",
     title=('Alice pioche', 'Alice draws'), section='draw', refs=['s1#p3'],
     hl=['market', 'deck'],
     beats=[beat("Alice choisit", "Alice first picks", do=lambda: take_face_up('p1', 1), hl=['k-m1', 'hand-p1']),
            beat("Sa place", "Its space", do=lambda: refill(1), hl=['market', 'deck']),
            beat("Puis Alice", "Then Alice", do=lambda: draw_blind('p1'), hl=['deck', 'hand-p1'])])
assert [CARD_COLOR[c] for c in hands['p1']].count('pink') == 4
step('turn-draw-alice-2', 'turn',
     "Une carte prise au hasard sur la pioche peut être de n'importe quelle couleur. Ici, Alice tombe sur un deuxième violet. Elle a maintenant quatre violets, un orange et une Locomotive.",
     "A card drawn from the pile can be any color. Here, Alice gets a second purple. She now has four purples, an orange and a Locomotive.",
     title=('La main d\'Alice', "Alice's hand"), section='draw', refs=['s1#p3'], hl=['hand-p1'])

# --- Bruno prend une Locomotive visible
assert CARD_COLOR[market[3]] == 'loco'
step('turn-draw-loco', 'turn',
     "Passons au tour de Bruno. Une Locomotive visible est si précieuse qu'elle compte pour les deux cartes du tour. Bruno prend la Locomotive visible, et son tour s'arrête là. Sa place est remplie avec la pioche.",
     "Now it's Bruno's turn. A face-up Locomotive is so valuable that it counts as both cards of the turn. Bruno takes the face-up Locomotive, and his turn ends there. Its space is refilled from the pile.",
     title=('Locomotive visible', 'Face-up Locomotive'), section='draw', refs=['s1#p3', 's1#p3'],
     views=switch('p2'), hl=['dom-p2', 'k-m3'],
     beats=[beat("Bruno prend", "Bruno takes", do=lambda: take_face_up('p2', 3), hl=['k-m3', 'hand-p2']),
            beat("Sa place", "Its space", do=lambda: refill(3), hl=['market', 'deck'])])

# --- Chloé : Locomotive cachée, puis une carte visible (pas une Locomotive)
step('turn-draw-blind-loco', 'turn',
     "Au tour de Chloé. Elle prend d'abord une carte cachée sur la pioche. C'est une Locomotive, mais, prise au hasard, elle compte comme une carte normale.",
     "Now it's Chloé's turn. She first takes a card from the top of the pile. It is a Locomotive, but drawn blind it counts as a normal card.",
     title=('Locomotive cachée', 'Blind Locomotive'), section='draw', refs=['s1#p3', 's1#p3'],
     views=switch('p3'), hl=['dom-p3', 'deck'],
     beats=[beat("Elle prend", "She first", do=lambda: draw_blind('p3'), hl=['deck', 'hand-p3'])])
assert CARD_COLOR[hands['p3'][-1]] == 'loco' or 'loco' in [CARD_COLOR[c] for c in hands['p3']]
assert CARD_COLOR[market[1]] == 'loco' and CARD_COLOR[market[3]] == 'green'
step('turn-draw-second', 'turn',
     "Chloé peut donc prendre une deuxième carte. En deuxième carte, une Locomotive visible est interdite. Chloé prend le vert visible, et sa place est remplie.",
     "So Chloé can take a second card. A face-up Locomotive is not allowed as the second card. Chloé takes the face-up green, and its space is refilled.",
     title=('Deuxième carte', 'Second card'), section='draw', refs=['s1#p3', 's1#p3'],
     hl=['market'],
     beats=[beat("En deuxième carte", "A face-up Locomotive", hl=['k-d0'], callouts=[CO('k-d0', "Interdite en 2e carte", "Not allowed as 2nd card", 'bottom')]),
            beat("Chloé prend", "Chloé takes", do=do_all(lambda: take_face_up('p3', 3, first=False), lambda: refill(3)),
                 seq=[['k-d2'], ['k-d4']], hl=['market', 'hand-p3'])])

# --- Alice prend une route
alice_pay = [c for c in hands['p1'] if CARD_COLOR[c] == 'pink'] + [c for c in hands['p1'] if CARD_COLOR[c] == 'loco']
assert len(alice_pay) == 5
step('turn-claim-cards', 'turn',
     "Revenons à Alice. Pour prendre une route, on défausse autant de cartes de sa couleur qu'elle a de cases. La route violette entre Portland et San Francisco a cinq cases. Alice défausse quatre violets et sa Locomotive, qui remplace le cinquième violet.",
     "Back to Alice. To claim a route, a player discards as many cards of its color as it has spaces. The purple route between Portland and San Francisco has five spaces. Alice discards four purples and her Locomotive, which stands in for the fifth purple.",
     title=('Défausser les cartes', 'Discarding cards'), section='claim', refs=['s1#p3', 's1#p3'],
     views=switch('p1'), hl=['dom-p1'],
     beats=[beat("La route violette", "The purple route", hl=R('por-sfo-p') + CITY('por') + CITY('sfo')),
            beat("Alice défausse", "Alice discards", do=lambda: claim_cards('p1', 'por-sfo-p', alice_pay),
                 hl=R('por-sfo-p') + ['discard'])])
step('turn-claim-wagons', 'turn',
     "Alice pose ensuite cinq de ses wagons, un sur chaque case de la route. Cette route est à elle jusqu'à la fin de la partie.",
     "Alice then places five of her trains, one on each space of the route. That route is hers for the rest of the game.",
     title=('Poser ses wagons', 'Placing trains'), section='claim', refs=['s1#p3'],
     hl=R('por-sfo-p') + ['stock-p1'],
     beats=[beat("Alice pose", "Alice then", do=lambda: claim_wagons('p1', 'por-sfo-p'), hl=W('p1', 'por-sfo-p'))])
step('turn-claim-points', 'turn',
     "Une route rapporte des points dès qu'on la prend, et plus elle est longue, plus elle rapporte. Cinq cases valent dix points. Alice avance son marqueur de dix points, et il lui reste quarante wagons.",
     "A route scores as soon as it is claimed, and the longer it is, the more it is worth. Five spaces are worth ten points. Alice moves her marker ten points ahead, and she has forty trains left.",
     title=('Marquer les points', 'Scoring'), section='claim', refs=['s1#p3', 's1#p4'],
     hl=W('p1', 'por-sfo-p') + AIDC(5), zt=ZT(),
     beats=[beat("Alice avance", "Alice moves", do=lambda: score_route('p1', 'por-sfo-p'), hl=['mk-p1', 'track@t10', 'wc-p1'])])
assert points['p1'] == 10 and wagons['p1'] == 40

# --- Bruno pioche des billets
def bruno_draw_tickets():
    for _ in range(3): tickets_of['p2'].append(tickets_deck.pop())
    place_tickets('p2')
step('turn-tickets-draw', 'turn',
     "C'est au tour de Bruno, qui pioche des billets Destination. Il prend les trois billets du dessus de la pile.",
     "On his turn, Bruno draws Destination Tickets. He takes the top three tickets from the pile.",
     title=('Bruno pioche des billets', 'Bruno draws tickets'), section='tickets', refs=['s1#p4'],
     views=switch('p2'), hl=['dom-p2', 'tickets'],
     beats=[beat("Il prend", "He takes", do=bruno_draw_tickets, hl=['tickets', 'tick-p2'])])
assert tickets_of['p2'][-3:] == TK_LATER
step('turn-tickets-keep', 'turn',
     "Il doit en garder au moins un. Bruno garde le billet de Vancouver à Santa Fe et remet les deux autres sous la pile. Un billet gardé ne peut plus être rendu.",
     "He must keep at least one. Bruno keeps Vancouver to Santa Fe and puts the other two under the pile. A kept ticket can never be returned.",
     title=('Garder au moins un', 'Keep at least one'), section='tickets', refs=['s1#p4'],
     hl=['tk-van-sfe'],
     beats=[beat("Bruno garde", "Bruno keeps", do=do_all(return_ticket('p2', 'tk-van-mtl'), return_ticket('p2', 'tk-win-hou')),
                 hl=['tk-van-sfe', 'tickets'])])

# --- Chloé prend une route grise
chloe_pay = [c for c in hands['p3'] if CARD_COLOR[c] == 'green'][:4]
step('turn-claim-gray', 'turn',
     "Au tour de Chloé. Elle veut la route grise de Calgary à Helena, longue de quatre cases. Une route grise se prend avec des cartes d'une seule couleur, au choix. Chloé défausse quatre verts.",
     "Now it's Chloé's turn. She wants the gray route from Calgary to Helena, four spaces long. A gray route is claimed with cards all of one color, in any color. Chloé discards four greens.",
     title=('Une route grise', 'A gray route'), section='gray', refs=['s1#p3'],
     views=switch('p3'), hl=['dom-p3'],
     beats=[beat("Elle veut", "She wants", hl=R('hel-cal') + CITY('hel') + CITY('cal')),
            beat("Chloé défausse", "Chloé discards", do=lambda: claim_cards('p3', 'hel-cal', chloe_pay), hl=R('hel-cal') + ['discard'])])
step('turn-claim-gray-2', 'turn',
     "Chloé pose quatre wagons sur la route. Quatre cases valent sept points.",
     "Chloé places four trains on the route. Four spaces are worth seven points.",
     title=('Sept points', 'Seven points'), section='gray', refs=['s1#p3', 's1#p4'],
     hl=R('hel-cal') + ['stock-p3'], zt=ZT,
     beats=[beat("Chloé pose", "Chloé places", do=lambda: claim_wagons('p3', 'hel-cal'), hl=W('p3', 'hel-cal')),
            beat("Quatre cases", "Four spaces", do=lambda: score_route('p3', 'hel-cal'), hl=W('p3', 'hel-cal') + ['mk-p3'] + AIDC(4))])
step('turn-claim-free', 'turn',
     "Chaque joueur ne prend qu'une seule route par tour, et elle n'a pas besoin de toucher ses autres routes. Il doit la payer en entier, d'un seul coup.",
     "A player claims only one route per turn, and it does not have to connect to their other routes. They must pay for all of it at once.",
     title=('Une route par tour', 'One route per turn'), section='gray', refs=['s1#p3'],
     hl=W('p1', 'por-sfo-p') + W('p3', 'hel-cal'))

# ================================================================ special
# Route double à 3 joueurs
tw = twin('por-sfo-p')
step('special-double', 'special',
     "Sur une route double, un joueur ne peut jamais prendre les deux voies. À deux ou trois joueurs, une seule voie sert, donc la voie verte est fermée puisqu'Alice a pris la violette. À quatre ou cinq joueurs, les deux voies peuvent être prises par deux joueurs différents.",
     "On a double route, one player can never claim both tracks. With two or three players, only one track is used, so the green track is closed since Alice took the purple one. With four or five players, the two tracks can be claimed by two different players.",
     title=('Routes doubles', 'Double routes'), refs=['s1#p3'],
     hl=R('por-sfo-g') + W('p1', 'por-sfo-p'),
     beats=[beat("À deux ou trois", "With two or three", hl=W('p1', 'por-sfo-p') + H(*R(tw), style='danger'),
                 callouts=[CO(R(tw)[2], "Fermée à 2 ou 3 joueurs", "Closed with 2 or 3 players", 'left')])])

# Trois Locomotives visibles : Alice pioche
step('special-three-locos', 'special',
     "Au tour suivant, Alice pioche. Il y a déjà deux Locomotives visibles. Alice prend le jaune visible, et la carte qui le remplace est une troisième Locomotive.",
     "On her next turn, Alice draws. There are already two face-up Locomotives. Alice takes the face-up yellow, and the card that replaces it is a third Locomotive.",
     title=('Trois Locomotives', 'Three Locomotives'), refs=['s1#p3'],
     views=switch('p1'), hl=['market'],
     beats=[beat("Il y a déjà", "There are already", hl=[c for c in market if CARD_COLOR[c] == 'loco']),
            beat("Alice prend", "Alice takes", do=do_all(lambda: take_face_up('p1', 2), lambda: refill(2)),
                 seq=[['k-m2'], ['k-d5']], hl=['market', 'hand-p1'])])
assert locos_up() == 3
old_row = list(market)
def wipe_market():
    for i in range(N_MARKET):
        discard_pile.append(market[i]); market[i] = None
    place_discard()
    for c in old_row: assert state[c]['zone'] == 'discard'
def new_row():
    for i in range(N_MARKET): refill(i)
step('special-three-locos-2', 'special',
     "Dès que trois Locomotives sont visibles, on défausse les cinq cartes visibles. On en retourne cinq nouvelles depuis la pioche. Une fois les cinq nouvelles cartes en place, Alice prend sa deuxième carte, le violet visible.",
     "As soon as three Locomotives are face up, all five face-up cards are discarded. Five new cards are turned over from the pile. Once the five new cards are in place, Alice takes her second card, the face-up purple.",
     title=('On renouvelle la rangée', 'Refreshing the row'), refs=['s1#p3'],
     hl=['market'],
     beats=[beat("Dès que", "As soon as", do=wipe_market, hl=['market', 'discard']),
            beat("On en retourne", "Five new cards", do=new_row, seq=[[f'k-d{6 + i}'] for i in range(5)], hl=['deck', 'market']),
            beat("Une fois les cinq", "Once the five", do=do_all(lambda: take_face_up('p1', 2), lambda: refill(2)),
                 seq=[['k-d8'], ['k-d11']], hl=['market', 'hand-p1'])])
assert locos_up() < 3 and CARD_COLOR['k-d8'] == 'pink'
step('special-reshuffle', 'special',
     "Quand la pioche est vide, on mélange la défausse pour former une nouvelle pioche. S'il n'y a plus de cartes du tout, on ne peut plus piocher de cartes Wagon.",
     "When the draw pile runs out, the discard pile is shuffled to form a new draw pile. If there are no cards left at all, Train cards can no longer be drawn.",
     title=('Pioche vide', 'Empty draw pile'), refs=['s1#p3'],
     hl=['deck', 'discard'], arrows=[AR(discard_pile[-1], 'deck', bend=-1, label=("mélanger", "shuffle"))])

# ================================================================ end : bond en avant dans la partie
# Routes prises plus tard (sur notre extrait) ; le reste des wagons est posé plus à l'est, hors de la carte montrée.
LATER = {
    'p1': ['sea-por-a', 'sfo-lax-p', 'slc-hel', 'lvg-slc', 'lax-lvg'],
    'p2': ['por-slc', 'slc-den-r', 'den-sfe', 'phx-sfe'],
    'p3': ['hel-den', 'den-phx', 'van-cal'],
}
OFFMAP = {'p1': [6, 5, 4, 2], 'p2': [6, 6, 5, 4, 4, 2], 'p3': [6, 4, 4]}   # longueurs des routes hors de notre extrait
for p in PIDS:
    for rid in LATER[p]:
        tw_ = twin(rid)
        assert rid not in owner and not (tw_ and tw_ in owner), rid
        owner[rid] = p; wagons[p] -= RT[rid]['n']; points[p] += ROUTE_POINTS[RT[rid]['n']]
    for n in OFFMAP[p]: wagons[p] -= n; points[p] += ROUTE_POINTS[n]
# (les cartes jouées pour ces routes et les tours de pioche ne sont pas montrés)
assert wagons == {'p1': 11, 'p2': 4, 'p3': 15}, wagons
# Nouvel état complet : routes posées, mains de fin de partie
state.clear()
place_map(); place_markers(); put('aid-table', 'aid', x=10, y=30)
for p in PIDS: put(f'stock-{p}', f'wagz-{p}')
for p, rids in ((p, [r for r, o in owner.items() if o == p]) for p in PIDS):
    for rid in rids:
        o = owner.pop(rid); wagons[p] += RT[rid]['n']; claim_wagons(p, rid)   # pose les composants wagons
place_tickets_deck()
for p in PIDS: place_tickets(p)
END_HANDS = {'p1': ['black'] * 6 + ['red', 'blue'], 'p2': ['yellow', 'yellow', 'orange'], 'p3': ['white'] * 4 + ['loco'] * 2 + ['pink']}
for p in PIDS:
    hands[p] = []
    for i, c in enumerate(END_HANDS[p]): hands[p].append(card(f'e-{p}-{i}', c))
    place_hand(p)
END_MARKET = ['blue', 'green', 'loco', 'red', 'orange']
END_DECK = ['white', 'black', 'yellow', 'pink', 'green', 'red', 'blue', 'orange']
END_DISC = ['green', 'red', 'black', 'yellow', 'pink', 'white', 'blue', 'orange']
market = [card(f'e-m{i}', c) for i, c in enumerate(END_MARKET)]
for i, c in enumerate(market): put(c, 'market', index=i)
deck = [card(f'e-d{i}', c) for i, c in enumerate(END_DECK)]
place_deck()
discard_pile = [card(f'e-x{i}', c) for i, c in enumerate(END_DISC)]
place_discard()

bruno_last = [c for c in hands['p2'] if CARD_COLOR[c] == 'yellow']
step('end-trigger', 'end',
     "Plus tard dans la partie, le plateau s'est rempli. Les autres routes des joueurs sont plus à l'est, hors de notre extrait. Bruno prend la route grise de Santa Fe à El Paso avec deux jaunes.",
     "Later in the game, the map has filled up. The players' other routes are further east, off our map. Bruno claims the gray route from Santa Fe to El Paso with two yellows.",
     title=('Plus tard', 'Later on'), section='trigger', refs=['s1#p4'],
     full=True, views=switch('p2'), zt=ZT, hl=['map'],
     beats=[beat("Bruno prend", "Bruno claims", do=do_all(lambda: claim_cards('p2', 'sfe-elp', bruno_last), lambda: claim_wagons('p2', 'sfe-elp'), lambda: score_route('p2', 'sfe-elp')),
                 seq=[['e-p2-*'], ['w-p2-*']], hl=R('sfe-elp') + CITY('sfe') + CITY('elp') + ['dom-p2'])])
assert wagons['p2'] == 2
step('end-last-round', 'end',
     "Bruno n'a plus que deux wagons. Dès qu'un joueur a deux wagons ou moins à la fin de son tour, chaque joueur, lui compris, joue un dernier tour. Chloé, Alice puis Bruno jouent donc une dernière fois.",
     "Bruno has only two trains left. As soon as a player has two or fewer trains at the end of their turn, every player, that player included, plays one final turn. So Chloé, Alice and then Bruno each play once more.",
     title=('Dernier tour', 'Final round'), section='trigger', refs=['s1#p4'], zt=ZT(),
     hl=['wc-p2', 'stock-p2'],
     beats=[beat("Chloé, Alice", "So Chloé", hl=['dom-p1', 'dom-p2', 'dom-p3'])])
chloe_last = [c for c in hands['p3'] if CARD_COLOR[c] in ('white', 'loco')]
step('end-last-chloe', 'end',
     "C'est maintenant au tour de Chloé. Elle défausse quatre blancs et deux Locomotives pour la longue route blanche de Calgary à Winnipeg. Elle y pose six wagons et marque quinze points.",
     "Now it's Chloé's turn to play. She discards four whites and two Locomotives for the long white route from Calgary to Winnipeg. She places six trains there and scores fifteen points.",
     title=('Chloé', 'Chloé'), section='trigger', refs=['s1#p4', 's1#p3'], zt=ZT,
     views=switch('p3'), hl=['dom-p3'],
     beats=[beat("Elle défausse", "She discards", do=lambda: claim_cards('p3', 'cal-win', chloe_last), hl=R('cal-win') + ['discard']),
            beat("Elle y pose", "She places", do=lambda: (claim_wagons('p3', 'cal-win'), score_route('p3', 'cal-win')), hl=R('cal-win') + ['stock-p3'])])
alice_last = [c for c in hands['p1'] if CARD_COLOR[c] == 'black']
step('end-last-alice', 'end',
     "Au tour d'Alice. Elle défausse six noirs pour la route de Los Angeles à El Paso. Elle y pose six wagons et marque quinze points.",
     "Now it's Alice's turn to play. She discards six blacks for the route from Los Angeles to El Paso. She places six trains there and scores fifteen points.",
     title=('Alice', 'Alice'), section='trigger', refs=['s1#p4', 's1#p3'],
     views=switch('p1'), hl=['dom-p1'], zt=ZT,
     beats=[beat("Elle défausse", "She discards", do=lambda: claim_cards('p1', 'lax-elp', alice_last), hl=R('lax-elp') + ['discard']),
            beat("Elle y pose", "She places", do=lambda: (claim_wagons('p1', 'lax-elp'), score_route('p1', 'lax-elp')), hl=R('lax-elp') + ['stock-p1'])])
step('end-last-bruno', 'end',
     "Enfin, Bruno joue son dernier tour. Avec deux wagons, il ne trouve plus de route utile et pioche deux cartes cachées. La partie s'arrête là.",
     "Finally, Bruno plays his last turn. With two trains, he finds no useful route and draws two cards from the pile. The game ends there.",
     title=('Bruno', 'Bruno'), section='trigger', refs=['s1#p4'],
     views=switch('p2'), hl=['dom-p2'], zt=ZT(),
     beats=[beat("Avec deux wagons", "With two trains", do=lambda: (draw_blind('p2'), draw_blind('p2')), hl=['deck', 'hand-p2'])])

# ---------------------------------------------------------------- décompte
final_routes = dict(points)
assert final_routes == {'p1': 74, 'p2': 83, 'p3': 72}, final_routes
def ticket_result(p):
    res = []
    for k in tickets_of[p]:
        a, b, v = TICKETS[k]
        res.append((k, v if connected(p, a, b) else -v))
    return res
TR = {p: ticket_result(p) for p in PIDS}
assert [v for _, v in TR['p1']] == [9, 8] and [v for _, v in TR['p2']] == [4, 11, 13 * -1] and [v for _, v in TR['p3']] == [13, -7], TR

def path_routes(p, a, b):
    """Routes du joueur sur un chemin entre a et b (pour la mise en valeur)."""
    mine = [r for r, o in owner.items() if o == p]
    prevr = {a: None}; todo = [a]
    while todo:
        u = todo.pop(0)
        for r in mine:
            R_ = RT[r]
            if u in (R_['a'], R_['b']):
                v = R_['b'] if u == R_['a'] else R_['a']
                if v not in prevr: prevr[v] = (u, r); todo.append(v)
    out, c = [], b
    while prevr[c]: out.append(prevr[c][1]); c = prevr[c][0]
    return out
def WS(p, rids): return [w for r in rids for w in W(p, r)]

NUM = {9: ('neuf', 'nine'), 8: ('huit', 'eight'), 4: ('quatre', 'four'), 11: ('onze', 'eleven'), 13: ('treize', 'thirteen'),
       7: ('sept', 'seven'), 10: ('dix', 'ten'), 17: ('dix-sept', 'seventeen'), 2: ('deux', 'two'), 6: ('six', 'six')}

def add_points(p, n):
    points[p] += n; place_markers()
pa = path_routes('p1', 'sea', 'lax'); pb = path_routes('p1', 'hel', 'lax')
step('end-tickets-alice', 'end',
     "On révèle maintenant les billets. Alice relie Seattle à Los Angeles, et Helena à Los Angeles. Ses deux billets sont réussis, elle gagne neuf plus huit, soit dix-sept points.",
     "Now everyone reveals their tickets. Alice links Seattle to Los Angeles, and Helena to Los Angeles. Both her tickets are complete, so she scores nine plus eight, for a total of seventeen points.",
     title=('Billets d\'Alice', "Alice's tickets"), section='count', refs=['s1#p4'],
     hl=['tick-p1'], zt=ZT(),
     beats=[beat("Alice relie", "Alice links", hl=['tk-sea-lax', 'tk-hel-lax'] + WS('p1', pa + pb) + CITY('sea') + CITY('hel') + CITY('lax')),
            beat("Ses deux billets", "Both her", do=lambda: add_points('p1', 17), hl=['tick-p1', 'mk-p1'])])
pb1 = path_routes('p2', 'den', 'elp'); pb2 = path_routes('p2', 'por', 'phx')
step('end-tickets-bruno', 'end',
     "Passons à Bruno. Il relie Denver à El Paso et Portland à Phoenix, ce qui lui rapporte quatre plus onze points. Mais il n'a aucune route qui touche Vancouver. Son billet de Vancouver à Santa Fe est raté, il perd treize points.",
     "Over to Bruno. He links Denver to El Paso and Portland to Phoenix, which scores him four plus eleven points. But none of his routes touches Vancouver. His Vancouver to Santa Fe ticket fails, so he loses thirteen points.",
     title=('Billets de Bruno', "Bruno's tickets"), section='count', refs=['s1#p4'],
     views=switch('p2'), hl=['dom-p2'], zt=ZT(),
     beats=[beat("Il relie", "He links", do=lambda: add_points('p2', 4 + 11), hl=['mk-p2'] + ['tk-den-elp', 'tk-por-phx'] + WS('p2', pb1 + pb2)),
            beat("Mais il n'a", "But none", hl=H('tk-van-sfe', *CITY('van'), style='danger')),
            beat("Son billet", "His Vancouver", do=lambda: add_points('p2', -13), hl=H('tk-van-sfe', style='danger') + H('mk-p2'))])
pc1 = path_routes('p3', 'cal', 'phx')
step('end-tickets-chloe', 'end',
     "Reste Chloé. Elle relie Calgary à Phoenix et gagne treize points. Mais Alice tient la route d'Helena à Salt Lake City, et Bruno celle de Denver à Salt Lake City. La voie jaune d'à côté est fermée à trois joueurs. Chloé rate donc son billet de Calgary à Salt Lake City et perd sept points.",
     "Last of all, it's Chloé. She links Calgary to Phoenix and scores thirteen points. But Alice holds Helena to Salt Lake City, and Bruno holds Denver to Salt Lake City. The yellow track next to it is closed with three players. So Chloé fails her Calgary to Salt Lake City ticket and loses seven points.",
     title=('Billets de Chloé', "Chloé's tickets"), section='count', refs=['s1#p4', 's1#p3'],
     views=switch('p3'), hl=['dom-p3'], zt=ZT(),
     beats=[beat("Elle relie", "She links", do=lambda: add_points('p3', 13), hl=['mk-p3'] + ['tk-cal-phx'] + WS('p3', pc1)),
            beat("Mais Alice", "But Alice", hl=W('p1', 'slc-hel') + W('p2', 'slc-den-r') + CITY('slc')),
            beat("La voie jaune", "The yellow track", hl=W('p2', 'slc-den-r') + H(*R('slc-den-y'), style='danger')),
            beat("Chloé rate", "So Chloé fails", do=lambda: add_points('p3', -7), hl=H('tk-cal-slc', style='danger') + H('mk-p3'))])

LP = {p: longest_path(p) for p in PIDS}
assert {p: LP[p][0] for p in PIDS} == {'p1': 17, 'p2': 14, 'p3': 19}, {p: LP[p][0] for p in PIDS}
assert max(OFFMAP[p][0] for p in PIDS) < max(LP[p][0] for p in PIDS)   # routes hors carte : morceaux isolés, plus courts
best = max(PIDS, key=lambda p: LP[p][0])
step('end-longest', 'end',
     "Enfin, le plus long chemin continu, compté en wagons sur une seule ligne sans bifurcation, rapporte dix points de bonus. Alice en aligne dix-sept, Bruno quatorze. Chloé, de Winnipeg à Phoenix, en aligne dix-neuf et prend le bonus. En cas d'égalité, chaque joueur concerné marque les dix points.",
     "Finally, the longest continuous path, counted in trains along a single line without branches, earns a ten-point bonus. Alice lines up seventeen, Bruno fourteen. Chloé, from Winnipeg to Phoenix, lines up nineteen and takes the bonus. In a tie, every tied player scores the ten points.",
     title=('Le plus long chemin', 'Longest path'), section='count', refs=['s1#p4'], hl=['map'], zt=ZT(),
     beats=[beat("Alice en aligne", "Alice lines up", hl=WS('p1', LP['p1'][1]) + WS('p2', LP['p2'][1])),
            beat("Chloé, de Winnipeg", "Chloé, from Winnipeg", do=lambda: add_points(best, LONGEST_BONUS), hl=WS('p3', LP['p3'][1]) + ['mk-p3'])])
assert points == {'p1': 91, 'p2': 85, 'p3': 88}, points
winner = max(PIDS, key=lambda p: points[p])
assert winner == 'p1'
step('end-winner', 'end',
     "Alice termine avec quatre-vingt-onze points, devant Chloé à quatre-vingt-huit et Bruno à quatre-vingt-cinq. Alice gagne la partie. En cas d'égalité, celui qui a réussi le plus de billets l'emporte.",
     "Alice finishes with ninety-one points, ahead of Chloé with eighty-eight and Bruno with eighty-five. Alice wins the game. In case of a tie, the player who completed the most tickets wins.",
     title=('Victoire', 'Victory'), section='count', refs=['s1#p4'], hl=['track', 'mk-p1', 'mk-p2', 'mk-p3'],
     views=switch('p1'),
     beats=[beat("Alice gagne", "Alice wins", hl=['mk-p1', 'dom-p1'])])

# ================================================================ variants : Les Aventuriers du Rail Europe
# Petit extrait simplifié de la carte d'Europe, pour montrer les trois nouveautés (gares, tunnels, ferries).
EU_CITIES = {
    'lon': ('London', (110, 230), (0, -17)), 'die': ('Dieppe', (150, 400), (-40, 6)),
    'par': ('Paris', (220, 520), (-34, 8)), 'bru': ('Bruxelles', (300, 370), (12, 20)),
    'ams': ('Amsterdam', (340, 220), (0, -17)), 'ess': ('Essen', (480, 250), (0, -17)),
    'ber': ('Berlin', (640, 190), (0, -17)), 'fra': ('Frankfurt', (470, 420), (46, 10)),
    'zur': ('Zürich', (400, 640), (0, 20)), 'mun': ('München', (600, 600), (0, 20)),
}
# id, ville, ville, longueur, couleur, côté, type (route, tunnel, ferry), nombre de symboles Locomotive (ferry)
EU_ROUTES = [
    ('lon-die-a', 'lon', 'die', 2, GRAY, -1, 'ferry', 1), ('lon-die-b', 'lon', 'die', 2, GRAY, 1, 'ferry', 1),
    ('lon-ams', 'lon', 'ams', 2, GRAY, 0, 'ferry', 2),
    ('die-par', 'die', 'par', 1, 'pink', 0, 'route', 0),
    ('die-bru', 'die', 'bru', 2, 'green', 0, 'route', 0),
    ('par-bru-y', 'par', 'bru', 2, 'yellow', -1, 'route', 0), ('par-bru-r', 'par', 'bru', 2, 'red', 1, 'route', 0),
    ('bru-ams', 'bru', 'ams', 1, 'black', 0, 'route', 0),
    ('ams-ess', 'ams', 'ess', 3, 'yellow', 0, 'route', 0),
    ('ess-ber', 'ess', 'ber', 2, 'blue', 0, 'route', 0),
    ('bru-fra', 'bru', 'fra', 2, 'blue', 0, 'route', 0),
    ('ess-fra', 'ess', 'fra', 2, 'green', 0, 'route', 0),
    ('par-fra', 'par', 'fra', 3, 'white', 0, 'route', 0),
    ('fra-ber', 'fra', 'ber', 3, 'black', 0, 'route', 0),
    ('fra-mun', 'fra', 'mun', 2, 'pink', 0, 'route', 0),
    ('par-zur', 'par', 'zur', 3, GRAY, 0, 'tunnel', 0),
    ('zur-mun', 'zur', 'mun', 2, 'yellow', 0, 'tunnel', 0),
]
EU_RT = {r[0]: dict(id=r[0], a=r[1], b=r[2], n=r[3], color=r[4], side=r[5], kind=r[6], locos=r[7]) for r in EU_ROUTES}
EU_POINTS = {**ROUTE_POINTS, 8: 21}
EU_STATION_COST = [1, 2, 3]          # 1re, 2e, 3e gare : nombre de cartes d'une même couleur
EU_STATION_BONUS = 4                 # points par gare non construite

def eu_geom(rid):
    r = EU_RT[rid]
    (x1, y1), (x2, y2) = EU_CITIES[r['a']][1], EU_CITIES[r['b']][1]
    L = math.hypot(x2 - x1, y2 - y1); ux, uy = (x2 - x1) / L, (y2 - y1) / L
    off = r['side'] * 9; px, py = -uy, ux
    r0 = 14; seg = (L - 2 * r0) / r['n']
    assert seg >= 26, (rid, seg)
    ln = min(30, seg - 5)
    ang = math.degrees(math.atan2(uy, ux))
    if ang > 90: ang -= 180
    if ang <= -90: ang += 180
    return [(x1 + ux * (r0 + seg * (i + .5)) + px * off, y1 + uy * (r0 + seg * (i + .5)) + py * off) for i in range(r['n'])], ln, round(ang, 1)

ESP, EFR, EIC = {}, {}, {}
for rid, r in EU_RT.items():
    pts, ln, ang = eu_geom(rid)
    if r['kind'] == 'tunnel':   # tunnel : cases bordées de noir
        EFR[rid] = [comp(id=f'et-{rid}-{i}', kind='token', shape='rect', size=[round(ln) + 6, 16], color='#141416') for i in range(r['n'])]
    ESP[rid] = [comp(id=f'es-{rid}-{i}', kind='token', shape='rect', size=[round(ln), 9], color=HEX[r['color']]) for i in range(r['n'])]
for rid, r in EU_RT.items():
    if r['locos']:              # ferry : symbole Locomotive sur les premières cases
        EIC[rid] = [comp(id=f'ef-{rid}-{i}', kind='token', shape='none', size=[24, 24], value='🚂') for i in range(r['locos'])]
for c, (name, _, _) in EU_CITIES.items():
    comp(id=f'ecity-{c}', kind='token', shape='circle', size=[18, 18], color='#6b4e2e')
    comp(id=f'elbl-{c}', kind='token', shape='none', size=[len(name) * 8 + 8, 14], value=name, textColor='#3a2a18')
def ECITY(c): return [f'ecity-{c}', f'elbl-{c}']
def ER(*rids): return [s for r in rids for s in ESP[r]]

def place_eu_map():
    for rid in EU_RT:
        pts, ln, ang = eu_geom(rid)
        for i, (cx, cy) in enumerate(pts):
            if rid in EFR: put(EFR[rid][i], 'map', x=round(cx - (ln + 6) / 2, 1), y=round(cy - 8, 1), rotate=ang)
            put(ESP[rid][i], 'map', x=round(cx - ln / 2, 1), y=round(cy - 4.5, 1), rotate=ang)
            if rid in EIC and i < len(EIC[rid]): put(EIC[rid][i], 'map', x=round(cx - 12, 1), y=round(cy - 12, 1))
    for c, (name, (cx, cy), (dx, dy)) in EU_CITIES.items():
        put(f'ecity-{c}', 'map', x=cx - 9, y=cy - 9)
        w = len(name) * 8 + 8
        put(f'elbl-{c}', 'map', x=round(cx + dx - w / 2), y=cy + dy - 7)

eu_owner, eu_stations = {}, {p: [] for p in PIDS}   # gares construites : (ville, id)
def eu_pay_ok(rid, cards):
    """Paiement d'une route d'Europe (hors cartes supplémentaires d'un tunnel)."""
    r = EU_RT[rid]
    if len(cards) != r['n']: return False
    locos = [c for c in cards if CARD_COLOR[c] == 'loco']
    if len(locos) < r['locos']: return False                 # ferry : une Locomotive par symbole
    rest = [c for c in cards if CARD_COLOR[c] != 'loco']
    cols = {CARD_COLOR[c] for c in rest}
    return len(cols) <= 1 and (r['color'] == GRAY or not cols or cols == {r['color']})
def eu_wagons(p, rid):
    eu_owner[rid] = p
    pts, ln, ang = eu_geom(rid)
    for i, (cx, cy) in enumerate(pts):
        wid = f'ew-{p}-{rid}-{i}'
        if wid not in comp_ids: comp(id=wid, kind='pawn', shape='wagon', size=[round(ln) - 1, 18], owner=p, source=f'stock-{p}')
        put(wid, 'map', x=round(cx - (ln - 1) / 2, 1), y=round(cy - 9, 1), rotate=ang)
    wagons[p] -= EU_RT[rid]['n']
def EW(p, rid): return [f'ew-{p}-{rid}-{i}' for i in range(EU_RT[rid]['n'])]
def eu_connected(p, a, b, borrowed=()):
    mine = [EU_RT[r] for r, o in eu_owner.items() if o == p] + [EU_RT[r] for r in borrowed]
    seen, todo = {a}, [a]
    while todo:
        u = todo.pop()
        for r in mine:
            if u in (r['a'], r['b']):
                v = r['b'] if u == r['a'] else r['a']
                if v not in seen: seen.add(v); todo.append(v)
    return b in seen

# Billets : 1 long (fond bleu) + 3 normaux au départ.
EU_TK = {'etk-lis-dan': ('Lisboa', 'Danzig', 20, True), 'etk-lon-ber': ('London', 'Berlin', 7, False),
         'etk-ams-pam': ('Amsterdam', 'Pamplona', 7, False), 'etk-bru-dan': ('Bruxelles', 'Danzig', 9, False)}
for k, (a, b, v, long_) in EU_TK.items():
    comp(id=k, kind='card', size=TICKET, back='🎫', fields=[
        {'id': 'a', 'x': 0.04, 'y': 0.06, 'w': 0.68, 'h': 0.42, 'text': a, 'size': 0.17, 'align': 'start', 'bold': True},
        {'id': 'b', 'x': 0.04, 'y': 0.52, 'w': 0.68, 'h': 0.42, 'text': b, 'size': 0.17, 'align': 'start', 'bold': True},
        {'id': 'v', 'x': 0.74, 'y': 0, 'w': 0.26, 'h': 1, 'fill': '#7ea6dc' if long_ else '#e7c66a', 'text': str(v), 'size': 0.36, 'bold': True}])
assert sum(1 for v in EU_TK.values() if v[3]) == 1
for p in PIDS:
    for k in range(3): comp(id=f'st-{p}-{k}', kind='pawn', shape='house', size=[20, 20], owner=p)
def place_stations(p):
    built = {sid for _, sid in eu_stations[p]}
    for k in range(3):
        sid = f'st-{p}-{k}'
        if sid not in built: put(sid, f'wc-{p}', x=200 + k * 30, y=26)

# --- nouvel état complet : extrait d'Europe en milieu de partie
state.clear()
place_eu_map(); put('aid-table', 'aid', x=10, y=30)
points.update({'p1': 21, 'p2': 26, 'p3': 17}); place_markers()
wagons.update({'p1': 33, 'p2': 31, 'p3': 36})
for p in PIDS: put(f'stock-{p}', f'wagz-{p}'); place_stations(p)
for rid, p in (('ams-ess', 'p2'), ('par-bru-r', 'p2'), ('ess-ber', 'p1'), ('die-bru', 'p3'), ('fra-mun', 'p3')):
    eu_wagons(p, rid); wagons[p] += EU_RT[rid]['n']     # déjà comptées dans les wagons ci-dessus
EU_HAND = {'p1': ['loco', 'loco', 'loco', 'yellow', 'yellow', 'yellow', 'yellow', 'red', 'green'],
           'p2': ['blue', 'blue', 'white', 'orange'], 'p3': ['pink', 'green', 'green', 'black']}
for p in PIDS:
    hands[p] = [card(f'u-{p}-{i}', c) for i, c in enumerate(EU_HAND[p])]; place_hand(p)
EU_DECK = ['green', 'white', 'orange', 'red', 'black', 'blue', 'loco', 'yellow']   # dessus = fin : jaune, Locomotive, bleu
deck = [card(f'u-d{i}', c) for i, c in enumerate(EU_DECK)]; place_deck()
market = [card(f'u-m{i}', c) for i, c in enumerate(['pink', 'orange', 'white', 'green', 'black'])]
for i, c in enumerate(market): put(c, 'market', index=i)
discard_pile = [card(f'u-x{i}', c) for i, c in enumerate(['red', 'blue', 'yellow'])]; place_discard()
tickets_of = {'p1': list(EU_TK), 'p2': [], 'p3': []}
for p in PIDS: place_tickets(p)
tickets_deck = []
zones.append(dict(id='reveal', kind='area', layout='free', hidden=True, rect=[MAP[0] + 30, MAP[1] + 560, 260, 150]))
VREF = ['s4', 's5']

step('var-eu-intro', 'variants',
     "Les Aventuriers du Rail Europe reprend les mêmes règles et ajoute trois nouveautés, les gares, les tunnels et les ferries. Voici un petit morceau du plateau d'Europe, en milieu de partie, pour les montrer.",
     "Ticket to Ride Europe uses the same rules and adds three new features, train stations, tunnels and ferries. Here is a small piece of the European map, in the middle of a game, to show them.",
     title=('Ce qui change', 'What changes'), section='europe', refs=VREF, full=True, views=switch('p1'),
     zt={f'wc-{p}': wc_text(p) for p in PIDS}, hl=['map'])
step('var-eu-setup', 'variants',
     "À la mise en place, chaque joueur reçoit aussi trois gares de sa couleur. Il reçoit un billet long, au fond bleu, et trois billets normaux. Il en garde au moins deux, et les billets rendus retournent dans la boîte. Alice garde ses quatre billets.",
     "At setup, each player also gets three train stations in their color. They get one long ticket, with a blue background, and three regular tickets. They keep at least two, and returned tickets go back in the box. Alice keeps all four.",
     title=('Mise en place', 'Setup'), section='europe', refs=VREF,
     hl=['st-p1-0', 'st-p1-1', 'st-p1-2'],
     beats=[beat("Il reçoit un billet long", "They get one long", hl=['tick-p1'], callouts=[CO('etk-lis-dan:v', "Billet long", "Long ticket", 'top')]),
            beat("Alice garde", "Alice keeps", hl=['tick-p1'])])

# Ferry : Londres – Amsterdam, deux symboles Locomotive
fer_pay = [c for c in hands['p1'] if CARD_COLOR[c] == 'loco'][:2]
def claim_eu(p, rid, cards, extra=()):
    assert rid not in eu_owner, rid
    assert eu_pay_ok(rid, cards), (rid, [CARD_COLOR[c] for c in cards])
    for c in list(cards) + list(extra): hands[p].remove(c); discard_pile.append(c)
    place_hand(p); place_discard()
step('var-eu-ferry', 'variants',
     "Un ferry est une route grise qui traverse la mer. Ses cases avec une Locomotive dessinée demandent chacune une carte Locomotive. Les autres cases se paient comme sur une route grise. Pour le ferry de Londres à Amsterdam, Alice défausse donc deux Locomotives.",
     "A ferry is a gray route that crosses the sea. Each space with a Locomotive drawn on it requires a Locomotive card. The other spaces are paid like a gray route. For the London to Amsterdam ferry, Alice therefore discards two Locomotives.",
     title=('Ferries', 'Ferries'), section='europe', refs=VREF,
     hl=ER('lon-ams') + EIC['lon-ams'] + ECITY('lon') + ECITY('ams'),
     beats=[beat("Ses cases avec", "Each space with", hl=EIC['lon-ams'] + EIC['lon-die-a'] + EIC['lon-die-b']),
            beat("Les autres cases", "The other spaces", hl=ER('lon-die-a', 'lon-die-b') + EIC['lon-die-a'] + EIC['lon-die-b']),
            beat("Pour le ferry", "For the London", do=lambda: claim_eu('p1', 'lon-ams', fer_pay), hl=ER('lon-ams') + EIC['lon-ams'] + ['discard'])])
def eu_score(p, rid): points[p] += EU_POINTS[EU_RT[rid]['n']]; place_markers()
step('var-eu-ferry-2', 'variants',
     "Elle pose deux wagons sur le ferry. Deux cases rapportent deux points, comme d'habitude.",
     "She places two trains on the ferry. Two spaces score two points, as usual.",
     title=('Ferry pris', 'Ferry claimed'), section='europe', refs=VREF, zt=lambda: {'wc-p1': wc_text('p1')},
     hl=ER('lon-ams') + ['stock-p1'],
     beats=[beat("Elle pose", "She places", do=lambda: eu_wagons('p1', 'lon-ams'), hl=EW('p1', 'lon-ams')),
            beat("Deux cases", "Two spaces", do=lambda: eu_score('p1', 'lon-ams'), hl=EW('p1', 'lon-ams') + ['mk-p1'] + AIDC(2))])

# Tunnel : Paris – Zürich, 3 cases grises
tun_pay = [c for c in hands['p1'] if CARD_COLOR[c] == 'yellow'][:3]
revealed = []
def reveal3():
    for i in range(3):
        c = deck.pop(); revealed.append(c); put(c, 'reveal', x=10 + i * 80, y=40)
step('var-eu-tunnel', 'variants',
     "Un tunnel a des cases bordées de noir, et on ne sait jamais d'avance combien il coûtera. Alice veut le tunnel gris de Paris à Zurich et pose d'abord trois jaunes. Puis elle retourne les trois cartes du dessus de la pioche.",
     "A tunnel has spaces outlined in black, and its cost is never known in advance. Alice wants the gray tunnel from Paris to Zurich and first lays down three yellows. Then she turns over the top three cards of the draw pile.",
     title=('Tunnels', 'Tunnels'), section='europe', refs=VREF,
     hl=EFR['par-zur'] + EFR['zur-mun'],
     beats=[beat("Alice veut", "Alice wants", hl=EFR['par-zur'] + ER('par-zur') + ECITY('par') + ECITY('zur') + tun_pay),
            beat("Puis elle retourne", "Then she turns", do=reveal3, seq=[[c] for c in deck[-1:-4:-1]], hl=['deck', 'reveal'] + tun_pay)])
assert [CARD_COLOR[c] for c in revealed] == ['yellow', 'loco', 'blue']
extra = [c for c in hands['p1'] if CARD_COLOR[c] == 'yellow' and c not in tun_pay][:1] + [c for c in hands['p1'] if CARD_COLOR[c] == 'loco'][:1]
n_extra = sum(1 for c in revealed if CARD_COLOR[c] in ('yellow', 'loco'))
assert n_extra == 2 and len(extra) == 2
step('var-eu-tunnel-2', 'variants',
     "Chaque carte retournée qui est de la couleur jouée, ou une Locomotive, coûte une carte de plus. Ici, il y a un jaune et une Locomotive, donc deux cartes de plus. Alice ajoute un jaune et une Locomotive.",
     "Each revealed card that matches the color played, or is a Locomotive, costs one more card. Here there is a yellow and a Locomotive, so two more cards. Alice adds a yellow and a Locomotive.",
     title=('Le prix du tunnel', 'Tunnel cost'), section='europe', refs=VREF,
     hl=revealed[:2] + tun_pay, callouts=[CO(revealed[1], "+2 cartes", "+2 cards", 'top')],
     beats=[beat("Alice ajoute", "Alice adds", do=lambda: claim_eu('p1', 'par-zur', tun_pay, extra), hl=['discard', 'hand-p1'])])
def end_tunnel():
    for c in revealed: discard_pile.append(c)
    place_discard()
step('var-eu-tunnel-3', 'variants',
     "Elle pose ses trois wagons et marque quatre points. Les trois cartes retournées vont à la défausse. Si elle n'avait pas pu ou voulu payer, elle aurait repris ses cartes en main, et son tour se serait arrêté là.",
     "She places her three trains and scores four points. The three turned cards go to the discard pile. Had she been unable or unwilling to pay, she would have taken her cards back, and her turn would have ended there.",
     title=('Tunnel pris', 'Tunnel claimed'), section='europe', refs=VREF, zt=lambda: {'wc-p1': wc_text('p1')},
     hl=ER('par-zur'),
     beats=[beat("Elle pose", "She places", do=lambda: (eu_wagons('p1', 'par-zur'), eu_score('p1', 'par-zur')), hl=EW('p1', 'par-zur') + ['mk-p1']),
            beat("Les trois cartes", "The three turned", do=end_tunnel, hl=['discard']),
            beat("Si elle n'avait", "Had she been", hl=['hand-p1'])])

# Gare : à Essen, pour emprunter Amsterdam – Essen de Bruno
st_pay = [c for c in hands['p1'] if CARD_COLOR[c] == 'red'][:1]
def build_station(p, city, cards):
    k = len(eu_stations[p])
    assert k < 3 and len(cards) == EU_STATION_COST[k], (k, cards)
    assert len({CARD_COLOR[c] for c in cards} - {'loco'}) <= 1
    assert all(city != c for q in PIDS for c, _ in eu_stations[q]), 'une seule gare par ville'
    for c in cards: hands[p].remove(c); discard_pile.append(c)
    place_hand(p); place_discard()
    sid = f'st-{p}-{k}'
    eu_stations[p].append((city, sid))
    cx, cy = EU_CITIES[city][1]
    put(sid, 'map', x=cx - 32, y=cy + 4)   # côté Amsterdam : la route qu'elle prête
step('var-eu-station', 'variants',
     "Construire une gare est une quatrième action possible. On la pose dans une ville qui n'en a pas encore. La première coûte une carte, la deuxième deux cartes d'une même couleur, la troisième trois. Alice défausse un rouge et pose sa première gare à Essen.",
     "Building a train station is a fourth possible action. It goes in a city that has none yet. The first costs one card, the second two cards of one color, the third three. Alice discards a red and places her first station in Essen.",
     title=('Construire une gare', 'Building a station'), section='europe', refs=VREF,
     hl=['st-p1-0', 'st-p1-1', 'st-p1-2'],
     beats=[beat("On la pose", "It goes in", hl=ECITY('ess') + ['st-p1-0']),
            beat("Alice défausse", "Alice discards", do=lambda: build_station('p1', 'ess', st_pay), hl=ECITY('ess') + ['st-p1-0', 'discard'])])
assert not eu_connected('p1', 'lon', 'ber') and eu_connected('p1', 'lon', 'ber', borrowed=['ams-ess'])
step('var-eu-station-use', 'variants',
     "En fin de partie, chaque gare permet à son propriétaire d'emprunter, pour ses billets, une seule route adverse partant de la ville où elle est construite. Avec la route de Bruno entre Amsterdam et Essen, Alice relie Londres à Berlin. Chaque gare non construite rapporte quatre points.",
     "At the end of the game, each station lets its owner use, for their tickets, one opponent's route leaving the station's city. With Bruno's route between Amsterdam and Essen, Alice links London to Berlin. Each station left unbuilt scores four points.",
     title=('Utiliser une gare', 'Using a station'), section='europe', refs=VREF,
     hl=['st-p1-0'] + ECITY('ess'),
     beats=[beat("Avec la route", "With Bruno", hl=['st-p1-0', 'etk-lon-ber'] + EW('p1', 'lon-ams') + EW('p2', 'ams-ess') + EW('p1', 'ess-ber')),
            beat("Chaque gare", "Each station", hl=['st-p1-1', 'st-p1-2'], callouts=[CO('st-p1-2', "+4 points chacune", "+4 points each", 'top')])])
step('var-eu-scoring', 'variants',
     "Une route de huit cases rapporte vingt et un points. Le plus long chemin continu rapporte toujours dix points de bonus, mais les gares ne comptent pas dedans. À égalité, le joueur qui a réussi le plus de billets l'emporte, puis celui qui a utilisé le moins de gares.",
     "A route of eight spaces scores twenty-one points. The longest continuous path still earns the ten-point bonus, but stations do not count toward it. Ties go to the player with the most completed tickets, then the fewest stations used.",
     title=('Décompte', 'Scoring'), section='europe', refs=VREF, hl=['aid'],
     callouts=[CO('aid', "Europe : 8 cases → 21 points", "Europe: 8 spaces → 21 points", 'bottom')],
     beats=[beat("Le plus long chemin", "The longest", hl=['track'])])

# ================================================================ écriture
for p in PIDS: assert wagons[p] >= 0
sc = {
    '$schema': '../../schema/scenario.schema.json', 'schemaVersion': '0.1',
    'game': {
        'slug': 'les-aventuriers-du-rail', 'title': T('Les Aventuriers du Rail', 'Ticket to Ride'),
        'tagline': T("Les joueurs prennent des routes avec leurs cartes Wagon et relient les villes de leurs billets à travers l'Amérique du Nord.",
                     "Players claim routes with their Train cards and connect the cities on their tickets across North America."),
        'languages': ['fr', 'en'], 'players': [2, 5], 'durationMin': 45, 'age': 8, 'year': 2004,
        'publisher': 'Days of Wonder', 'designers': ['Alan R. Moon'],
        'sources': [
            {'id': 's1', 'label': "Ticket to Ride — Rules (Days of Wonder, réimpression 2024 de la règle 2004)",
             'url': 'https://cdn.svc.asmodee.net/production-daysofwonder/uploads/2024/07/7201-T2R-Rules-EN-20240423_LOWRES.pdf', 'accessed': '2026-12-06'},
            {'id': 's2', 'label': "Les Aventuriers du Rail — Règle du jeu (Days of Wonder, 2004)",
             'url': 'https://cdn.1j1ju.com/medias/4b/23/2a-les-aventuriers-du-rail-regle.pdf', 'accessed': '2026-12-06'},
            {'id': 's3', 'label': "Les Aventuriers du Rail — Règle, nouvelle édition (Days of Wonder, 2025)",
             'url': 'https://cdn.svc.asmodee.net/production-daysofwonder/uploads/2024/07/7221N_TICKET2RIDEV2_RULES_FR_20250507_WEB.pdf', 'accessed': '2026-12-06'},
            {'id': 's4', 'label': "Ticket to Ride Europe — résumé des règles (The Esoteric Order of Gamers, v1.2)",
             'url': 'https://www.orderofgamers.com/downloads/TicketToRideEurope_v1.2.pdf', 'accessed': '2026-12-06'},
            {'id': 's5', 'label': "Ticket to Ride: Europe — transcription de la règle (lehi-innovation)",
             'url': 'https://lehi-innovation.github.io/boardgame-rules/extracted/ticket-to-ride-europe-rules.txt', 'accessed': '2026-12-06'}]},
    'board': {'width': BOARD_W, 'height': BOARD_H, 'cardSize': CARD, 'tokenSize': 36},
    'players': PLAYERS, 'zones': zones, 'components': components,
    'chapters': [
        {'id': 'goal', 'title': T('But du jeu', 'Goal')},
        {'id': 'components', 'title': T('Matériel', 'Components')},
        {'id': 'setup', 'title': T('Mise en place', 'Setup')},
        {'id': 'turn', 'title': T('Tour de jeu', 'Playing a turn'), 'sections': [
            {'id': 'actions', 'title': T('Trois actions', 'Three actions')},
            {'id': 'draw', 'title': T('Piocher des cartes Wagon', 'Drawing Train cards')},
            {'id': 'claim', 'title': T('Prendre une route', 'Claiming a route')},
            {'id': 'tickets', 'title': T('Piocher des billets', 'Drawing tickets')},
            {'id': 'gray', 'title': T('Une route grise', 'A gray route')}]},
        {'id': 'special', 'title': T('Cas particuliers', 'Special cases')},
        {'id': 'end', 'title': T('Fin de partie', 'End of the game'), 'sections': [
            {'id': 'trigger', 'title': T('Dernier tour', 'Final round')},
            {'id': 'count', 'title': T('Décompte', 'Final scoring')}]},
        {'id': 'variants', 'title': T('Autres versions', 'Other editions'), 'sections': [
            {'id': 'europe', 'title': T('Europe', 'Europe')}]}],
    'steps': steps,
}
with open(OUT, 'w') as fh:
    json.dump(sc, fh, ensure_ascii=False, indent=1); fh.write('\n')
print(len(steps), 'étapes', dict(Counter(s['chapter'] for s in steps)), 'points', points)
