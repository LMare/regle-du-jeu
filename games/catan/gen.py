#!/usr/bin/env python3
"""Génère games/catan/scenario.json et rejoue la partie d'exemple en vérifiant les règles.

On modifie ce script, jamais scenario.json (il serait écrasé). Lancer : python3 games/catan/gen.py
"""
import json, copy, math, os, re
from collections import Counter

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'scenario.json')
def T(fr, en): return {'fr': fr, 'en': en}

# ================================================================ plateau
BOARD_W, BOARD_H = 1180, 800
R = 66                                    # rayon des hexagones
ISLAND = [8, 8, 600, 582]
ROWS = [3, 4, 5, 4, 3]
CARD = [46, 66]

# ---------------------------------------------------------------- géométrie des hexagones (topologie : clés de coins)
CORNER_ANGLE = {'n': -90, 'ne': -30, 'se': 30, 's': 90, 'sw': 150, 'nw': 210}
SIDE_CORNERS = {'ne': ('n', 'ne'), 'e': ('ne', 'se'), 'se': ('se', 's'), 'sw': ('s', 'sw'), 'w': ('sw', 'nw'), 'nw': ('nw', 'n')}
W = math.sqrt(3) * R
def center(c, r): return ((c - (ROWS[r] - 1) / 2) * W, r * 1.5 * R)
def corner(c, r, k):
    x, y = center(c, r); a = math.radians(CORNER_ANGLE[k])
    return (x + R * math.cos(a), y + R * math.sin(a))
def vkey(c, r, k):
    x, y = corner(c, r, k); return f'{round(x * 2) / 2},{round(y * 2) / 2}'
def ekey(c, r, s):
    a, b = SIDE_CORNERS[s]; return tuple(sorted((vkey(c, r, a), vkey(c, r, b))))
CELLS = [(c, r) for r, n in enumerate(ROWS) for c in range(n)]
V_HEXES, V_NB = {}, {}
for (c, r) in CELLS:
    for k in CORNER_ANGLE: V_HEXES.setdefault(vkey(c, r, k), set()).add((c, r))
    for s in SIDE_CORNERS:
        a, b = ekey(c, r, s); V_NB.setdefault(a, set()).add(b); V_NB.setdefault(b, set()).add(a)
def hex_nb(a, b):
    (x1, y1), (x2, y2) = center(*a), center(*b)
    return abs(math.hypot(x1 - x2, y1 - y2) - W) < 1

# ---------------------------------------------------------------- île (variable, inventée pour l'exemple)
TER = {  # terrain : couleur, emoji, ressource
    'forest': ('#2f7d3a', '🌲', 'wood'), 'pasture': ('#93c35a', '🐑', 'wool'), 'fields': ('#e3bd3c', '🌾', 'grain'),
    'hills': ('#c4643a', '🧱', 'brick'), 'mountains': ('#8b909c', '⛰️', 'ore'), 'desert': ('#e2cf9e', '🏜️', None)}
MAP = {
    (0, 0): ('forest', 11), (1, 0): ('fields', 6), (2, 0): ('pasture', 4),
    (0, 1): ('hills', 3), (1, 1): ('mountains', 9), (2, 1): ('forest', 5), (3, 1): ('fields', 8),
    (0, 2): ('pasture', 8), (1, 2): ('forest', 4), (2, 2): ('desert', None), (3, 2): ('hills', 11), (4, 2): ('mountains', 3),
    (0, 3): ('fields', 5), (1, 3): ('pasture', 10), (2, 3): ('mountains', 6), (3, 3): ('forest', 9),
    (0, 4): ('hills', 2), (1, 4): ('fields', 12), (2, 4): ('pasture', 10)}
assert Counter(t for t, _ in MAP.values()) == {'forest': 4, 'pasture': 4, 'fields': 4, 'hills': 3, 'mountains': 3, 'desert': 1}
assert sorted(n for _, n in MAP.values() if n) == [2, 3, 3, 4, 4, 5, 5, 6, 6, 8, 8, 9, 9, 10, 10, 11, 11, 12]
for a in MAP:
    for b in MAP:
        assert not (a < b and hex_nb(a, b) and MAP[a][1] in (6, 8) and MAP[b][1] in (6, 8)), ('6/8 voisins', a, b)
ROWN = 'abcde'
def hid(c, r): return f'hx-{ROWN[r]}{c}'
def nid(c, r): return f'num-{ROWN[r]}{c}'
def HX(c, r): return f'island@h{c},{r}'
def V(c, r, k): return f'island@v{c},{r},{k}'
TOKEN_Y = round(22 * R / 52)              # jeton numéroté sous le symbole du terrain

RES = ['wood', 'wool', 'grain', 'brick', 'ore']
RES_EMOJI = {'wood': '🪵', 'wool': '🐑', 'grain': '🌾', 'brick': '🧱', 'ore': '🪨'}
RES_COLOR = {'wood': '#2f7d3a', 'wool': '#7fb24a', 'grain': '#d9a91c', 'brick': '#c4643a', 'ore': '#6f7686'}

PLAYERS = [
    {'id': 'p1', 'name': T('Alice', 'Alice'), 'color': '#d1342f'},
    {'id': 'p2', 'name': T('Bruno', 'Bruno'), 'color': '#2f63c8'},
    {'id': 'p3', 'name': T('Chloé', 'Chloé'), 'color': '#f4f1e8'}]
PIDS = ['p1', 'p2', 'p3']
N_SET, N_CITY, N_ROAD = 5, 4, 15
S_SIZE, C_SIZE, R_SIZE = [28, 28], [42, 38], [42, 11]

# ================================================================ zones
zones = [
    dict(id='island', kind='area', layout='hex', label=T("Île de Catan", "Island of Catan"), rect=ISLAND,
         hex={'rows': ROWS, 'radius': R, 'rules': ['distance', 'connected']}),
    dict(id='common', kind='group', label=T("Réserve", "Bank"), rect=[8, 598, 600, 152]),
    dict(id='bank', kind='row', group='common', label=T("Cartes Ressource", "Resource cards"), rect=[18, 624, 312, 112]),
    dict(id='devdeck', kind='deck', group='common', label=T("Développement", "Development"), rect=[340, 624, 110, 112]),
    dict(id='specials', kind='row', group='common', label=T("Cartes spéciales", "Special cards"), rect=[460, 624, 138, 112]),
    dict(id='dice', kind='slot', label=T("Dés", "Dice"), rect=[620, 8, 120, 140]),
    dict(id='aid', kind='info', label=T("Fiche", "Player aid"), rect=[750, 8, 422, 140]),
]
DOM_Y = {'p1': 156, 'p2': 370, 'p3': 584}
SLOT_ZONES = set()
for p in PLAYERS:
    pid, y, nm = p['id'], DOM_Y[p['id']], p['name']
    zones += [
        dict(id=f'dom-{pid}', kind='group', owner=pid, label=T((f"Domaine d'{nm['fr']}" if nm['fr'][0] in 'AEIOUÉ' else f"Domaine de {nm['fr']}"), f"{nm['en']}'s domain"), rect=[620, y, 552, 208]),
        dict(id=f'hand-{pid}', kind='hand', secret=True, owner=pid, group=f'dom-{pid}', layout='row', label=T("Main", "Hand"), rect=[630, y + 24, 250, 104]),
        dict(id=f'dev-{pid}', kind='row', owner=pid, group=f'dom-{pid}', label=T("Cartes Développement", "Development cards"), rect=[888, y + 24, 274, 104]),
        dict(id=f'set-{pid}', kind='row', owner=pid, group=f'dom-{pid}', label=T("Colonies", "Settlements"), rect=[630, y + 134, 196, 68],
             slots=True, places={'count': N_SET, 'size': S_SIZE}),
        dict(id=f'city-{pid}', kind='row', owner=pid, group=f'dom-{pid}', label=T("Villes", "Cities"), rect=[834, y + 134, 214, 68],
             slots=True, places={'count': N_CITY, 'size': C_SIZE}),
        dict(id=f'road-{pid}', kind='pile', owner=pid, group=f'dom-{pid}', label=T("Routes", "Roads"), rect=[1056, y + 134, 106, 68]),
    ]
    SLOT_ZONES |= {f'set-{pid}', f'city-{pid}'}

AID_POINTS = T("🏠 Colonie : 1 point\n⛪ Ville : 2 points\n🏅 Carte spéciale : 2 points\n🏆 Pour gagner : 10 points pendant son tour",
               "🏠 Settlement: 1 point\n⛪ City: 2 points\n🏅 Special card: 2 points\n🏆 To win: 10 points on the player's own turn")
zones[[z['id'] for z in zones].index('aid')]['text'] = AID_POINTS

# ================================================================ composants
components, comp_ids = [], set()
def comp(**c):
    assert c['id'] not in comp_ids, c['id']
    comp_ids.add(c['id']); c.setdefault('image', None); components.append(c); return c['id']

for (c, r), (t, n) in MAP.items():
    comp(id=hid(c, r), kind='tile', shape='hex', size=[2 * R, 2 * R], color=TER[t][0], value=TER[t][1])
for (c, r), (t, n) in MAP.items():
    if n: comp(id=nid(c, r), kind='token', size=[38, 38], color='#f3e6c4', value=n, textColor='#c0281e' if n in (6, 8) else '#2b2118')
comp(id='robber', kind='pawn', size=[32, 32], color='#2e2e33', value='👤', label=T("Voleur", "Robber"))
comp(id='harbor', kind='token', shape='circle', size=[42, 42], color='#2b6f9e', value='3:1')
for r_ in RES: comp(id=f'bank-{r_}', kind='card', value=RES_EMOJI[r_], color=RES_COLOR[r_])
KNIGHT, ROADS, VP = ('⚔️', '#7b3fa0'), ('🛤️', '#2e8b57'), ('⭐', '#e08a1e')
DEV_BACK = dict(back='🃏')
for i in (1, 2, 3): comp(id=f'dev-x{i}', kind='card', value=KNIGHT[0], color=KNIGHT[1], **DEV_BACK)
for i in (1, 2, 3): comp(id=f'dev-k{i}', kind='card', value=KNIGHT[0], color=KNIGHT[1], badge='⚔️', **DEV_BACK)
comp(id='dev-roads', kind='card', value=ROADS[0], color=ROADS[1], **DEV_BACK)
for i in (1, 2): comp(id=f'dev-vp{i}', kind='card', value=VP[0], badge='1 ★', color=VP[1], **DEV_BACK)
comp(id='sp-road', kind='card', value='🛣️', badge='★★', color='#b8860b')
comp(id='sp-army', kind='card', value='🛡️', badge='★★', color='#b8860b')
for pid in PIDS:
    for i in range(1, N_SET + 1): comp(id=f's-{pid}-{i}', kind='pawn', shape='house', size=S_SIZE, owner=pid)
    for i in range(1, N_CITY + 1): comp(id=f'v-{pid}-{i}', kind='pawn', shape='city', size=C_SIZE, owner=pid)
    for i in range(1, N_ROAD + 1): comp(id=f'r-{pid}-{i}', kind='pawn', shape='rect', size=R_SIZE, owner=pid)
def die(color, v):
    i = f'die-{color}{v}'
    if i not in comp_ids: comp(id=i, kind='die', value=v, size=[40, 40], color='#d9a300' if color == 'y' else '#c62828')
    return i

# ================================================================ état et étapes
steps, state, prev = [], {}, None

def put(cid, zone, **kw):
    """Place un composant ; dans une zone à places fixes, garde sa place ou prend la première libre."""
    if zone in SLOT_ZONES and 'index' not in kw:
        old = state.get(cid)
        if old and old['zone'] == zone and 'index' in old: kw['index'] = old['index']
        else:
            used = {v.get('index') for k, v in state.items() if v['zone'] == zone and k != cid}
            kw['index'] = next(i for i in range(99) if i not in used)
    p = {'zone': zone}; p.update(kw); state[cid] = p
def drop(cid): state.pop(cid, None)
def match(it, k, v):
    """Motif de sequence : id exact, « préfixe* », « @zone » (arrive dans la zone), « @null » (retiré)."""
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
    return [t if isinstance(t, dict) else {'target': t, **({'style': style} if style else {})} for t in targets]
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
         camera=None, beats=(), seq=None, zt=None):
    """État de l'étape = ce qui a été posé avant l'appel (temps 0). Chaque temps (beat) applique son « do »
    au moment de sa phrase : à la fin pour un geste, au début pour une simple mise en valeur."""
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
    if camera: s['camera'] = camera
    if zt: s['zoneText'] = {'aid': T(*zt)}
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
    beats = expanded
    for b in beats:
        assert b['at'][0] in fr and b['at'][1] in en, (id, b['at'])
        if b.get('pre'):
            b = dict(b, hl=[t for t in b['hl'] if present(t)])
            if not b['hl']: continue
        # Mise en valeur au début de la phrase qui suit un geste : même instant, on la joint au geste.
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
    if refs: s['sourceRefs'] = refs
    steps.append(s); prev = copy.deepcopy(state)

def do_all(*fns):
    def run():
        for f in fns: f()
    return run

# ================================================================ mécanique du jeu
buildings = {}   # clé d'intersection -> (id, joueur, 'S'|'C')
roads = {}       # clé de côté -> (id, joueur)
hands = {p: [] for p in PIDS}
res_of = {}
card_n = Counter()
robber_at = None

def place_hand(p):
    for i, cid in enumerate(sorted(hands[p], key=lambda c: (RES.index(res_of[c]), c))):
        put(cid, f'hand-{p}', index=i)
def new_card(p, r_):
    """Carte prise dans la réserve (elle s'envole de la pile de la réserve)."""
    card_n[r_] += 1
    cid = comp(id=f'c-{r_}-{card_n[r_]}', kind='card', value=RES_EMOJI[r_], color=RES_COLOR[r_], source=f'bank-{r_}')
    res_of[cid] = r_; hands[p].append(cid); place_hand(p)
    return cid
def gain(p, *rs): return [new_card(p, r_) for r_ in rs]
def pay(p, *needs):
    """Cartes rendues à la réserve (elles retournent à leur pile)."""
    out = []
    for r_ in needs:
        cid = next(c for c in hands[p] if res_of[c] == r_)
        hands[p].remove(cid); drop(cid); out.append(cid)
    place_hand(p); return out
def give(src, dst, cid):
    hands[src].remove(cid); hands[dst].append(cid); place_hand(src); place_hand(dst)
def count(p, r_=None): return sum(1 for c in hands[p] if r_ is None or res_of[c] == r_)
COST = {'road': ('brick', 'wood'), 'settlement': ('brick', 'wood', 'wool', 'grain'),
        'city': ('ore', 'ore', 'ore', 'grain', 'grain'), 'dev': ('ore', 'wool', 'grain')}

def in_supply(p, prefix):
    return sorted((k for k, v in state.items() if k.startswith(prefix) and v['zone'] in (f'set-{p}', f'city-{p}', f'road-{p}')),
                  key=lambda k: state[k].get('index', 0))
def settle(p, v, free=False):
    vk = vkey(*v)
    assert vk not in buildings, ('intersection prise', v)
    for nb in V_NB[vk]: assert nb not in buildings, ('règle de distance', p, v)
    if not free: assert any(o == p and vk in ek for ek, (_, o) in roads.items()), ('colonie non reliée', v)
    cid = in_supply(p, f's-{p}-')[0]
    buildings[vk] = (cid, p, 'S'); put(cid, 'island', vertex=list(v)); return cid
def upgrade(p, v):
    vk = vkey(*v); sid, o, kind = buildings[vk]
    assert o == p and kind == 'S'
    cid = in_supply(p, f'v-{p}-')[0]
    put(sid, f'set-{p}', index=int(sid.rsplit('-', 1)[1]) - 1)      # la colonie revient dans les pièces du joueur
    buildings[vk] = (cid, p, 'C'); put(cid, 'island', vertex=list(v)); return cid
def road(p, e):
    ek = ekey(*e); assert ek not in roads
    ok = False
    for vtx in ek:
        if vtx in buildings and buildings[vtx][1] == p: ok = True
        elif (vtx not in buildings or buildings[vtx][1] == p) and any(o == p and vtx in k for k, (_, o) in roads.items()): ok = True
    assert ok, ('route non reliée', p, e)
    cid = in_supply(p, f'r-{p}-')[-1]                                   # la route du dessus de la pile
    roads[ek] = (cid, p); put(cid, 'island', edge=list(e)); return cid
def production(roll):
    out = []
    for (c, r), (t, n) in MAP.items():
        if n != roll or (c, r) == robber_at: continue
        for k in CORNER_ANGLE:
            b = buildings.get(vkey(c, r, k))
            if b: out += [(b[1], TER[t][2], (c, r))] * (2 if b[2] == 'C' else 1)
    return sorted(out)
def touching(*cells):
    """Colonies et villes posées autour de ces terrains."""
    return sorted({buildings[vkey(*c, k)][0] for c in cells for k in CORNER_ANGLE if vkey(*c, k) in buildings})
def adjacent_res(v): return sorted(TER[MAP[h][0]][2] for h in V_HEXES[vkey(*v)] if TER[MAP[h][0]][2])
def longest_road(p):
    mine = [k for k, (_, o) in roads.items() if o == p]; best = 0
    def dfs(v, used):
        nonlocal best
        best = max(best, len(used))
        if used and v in buildings and buildings[v][1] != p: return
        for k in mine:
            if k in used or v not in k: continue
            dfs(k[1] if k[0] == v else k[0], used | {k})
    for k in mine:
        for v in k: dfs(v, set())
    return best
def building_points(p): return sum(1 if b[2] == 'S' else 2 for b in buildings.values() if b[1] == p)
def set_robber(cell):
    global robber_at
    robber_at = cell; put('robber', 'island', cell=list(cell), y=TOKEN_Y)
def victims(cell, thief):
    return sorted({buildings[vkey(*cell, k)][1] for k in CORNER_ANGLE if vkey(*cell, k) in buildings} - {thief})
def set_dice(a, b):
    for k in [k for k in state if k.startswith('die-')]: drop(k)
    put(die('y', a), 'dice', index=0); put(die('r', b), 'dice', index=1)

# ================================================================ état initial
for (c, r) in MAP: put(hid(c, r), 'island', cell=[c, r])
for (c, r), (t, n) in MAP.items():
    if n: put(nid(c, r), 'island', cell=[c, r], y=TOKEN_Y)
set_robber((2, 2))
for r_ in RES: put(f'bank-{r_}', 'bank')
for i, d in enumerate(['dev-x1', 'dev-x2', 'dev-x3']): put(d, 'devdeck', index=i, faceUp=False)
put('sp-road', 'specials', index=0); put('sp-army', 'specials', index=1)
put('harbor', 'island', cell=[2, 0], x=round(W / 2 + 0.62 * R), y=round(0.12 * R))
for pid in PIDS:
    for i in range(1, N_SET + 1): put(f's-{pid}-{i}', f'set-{pid}', index=i - 1)
    for i in range(1, N_CITY + 1): put(f'v-{pid}-{i}', f'city-{pid}', index=i - 1)
    for i in range(1, N_ROAD + 1): put(f'r-{pid}-{i}', f'road-{pid}', index=i - 1)
set_dice(2, 5)

# ================================================================ goal
step('goal-island', 'goal',
     "Bienvenue sur l'île de Catan. Chaque joueur y fonde des colonies, les relie par des routes et les agrandit en villes.",
     "Welcome to the island of Catan. Each player founds settlements there, links them with roads and grows them into cities.",
     title=("L'île de Catan", 'The island of Catan'), hl=['island'])
step('goal-win', 'goal',
     "Chaque colonie et chaque ville rapporte des points de victoire. Le premier joueur qui atteint dix points pendant son tour gagne la partie.",
     "Every settlement and every city earns victory points. The first player to reach ten points during their own turn wins the game.",
     title=('Dix points pour gagner', 'Ten points to win'), hl=['aid'])

# ================================================================ components
LANDS = [hid(0, 0), hid(2, 0), hid(1, 0), hid(0, 1), hid(1, 1)]   # forêt, pré, champs, colline, montagne
step('components-terrain', 'components',
     "L'île est faite de dix-neuf tuiles Terrain. Il y a cinq paysages, la forêt, le pré, les champs, la colline et la montagne. Le désert, au centre, ne produit rien.",
     "The island is made of nineteen terrain hexes. There are five landscapes, forest, pasture, fields, hills and mountains. The desert, in the middle, produces nothing.",
     title=('Les terrains', 'Terrain hexes'), refs=['s1#p2', 's2#Matériel'], hl=['island'],
     beats=[beat("Il y a cinq paysages", "There are five landscapes", hl=LANDS),
            beat("Le désert", "The desert", hl=[hid(2, 2)])])
step('components-resources', 'components',
     "Chaque terrain produit sa ressource. La forêt donne du bois, le pré de la laine, les champs du blé, la colline de l'argile et la montagne du minerai. Les cartes Ressource attendent dans la réserve.",
     "Each terrain yields its resource. Forest gives lumber, pasture wool, fields grain, hills brick and mountains ore. The resource cards are kept in the bank.",
     title=('Les ressources', 'Resources'), refs=['s1#p3', 's2#Matériel'], hl=LANDS,
     beats=[beat("Les cartes Ressource", "The resource cards", hl=['bank'])])
step('components-numbers', 'components',
     "Sur chaque terrain, un jeton porte un nombre de deux à douze. À chaque tour, on lance les deux dés. Les six et les huit, écrits en rouge, sortent le plus souvent.",
     "Each terrain carries a token numbered from two to twelve. Every turn, the two dice are rolled. Sixes and eights, printed in red, come up most often.",
     title=('Jetons et dés', 'Number tokens and dice'), refs=['s1#p3'], hl=[nid(0, 0), nid(2, 0), nid(1, 2), nid(3, 3)],
     beats=[beat("À chaque tour", "Every turn", hl=['dice']),
            beat("Les six et les huit", "Sixes and eights", hl=[nid(1, 0), nid(3, 1), nid(0, 2), nid(2, 3)])])
step('components-blocks', 'components',
     "Autour de l'île, la réserve garde les cartes Ressource, la pioche des cartes Développement et les deux cartes spéciales. La fiche rappelle ce qui rapporte des points. Chaque joueur a aussi son domaine, avec sa main, ses cartes Développement et ses pièces.",
     "Around the island, the bank holds the resource cards, the development card deck and the two special cards. The player aid lists what scores points. Each player also has a domain, with their hand, development cards and pieces.",
     title=('Réserve et domaines', 'Bank and domains'), refs=['s1#p2'], hl=['common'],
     beats=[beat("La fiche", "The player aid", hl=['aid']),
            beat("Chaque joueur", "Each player", hl=['dom-p1', 'dom-p2', 'dom-p3'])])
step('components-pieces', 'components',
     "Les pièces d'un joueur sont à sa couleur. Les colonies sont de petites maisons, les villes des églises, plus grandes, et les routes de fines barres. Alice en a cinq, quatre et quinze.",
     "Each player's pieces are in their color. Settlements are small houses, cities are bigger churches, and roads are thin bars. Alice has five, four and fifteen of them.",
     title=('Colonies, villes, routes', 'Settlements, cities, roads'), refs=['s1#p2'], hl=['dom-p1'],
     beats=[beat("Les colonies", "Settlements", hl=['set-p1', 'city-p1', 'road-p1'])])

step('components-harbor', 'components',
     "Au bord de l'île, des ports permettent d'échanger moins cher avec la réserve. Ici, un seul est dessiné, un port trois contre un. Il touche deux intersections de la côte.",
     "Along the coast, harbors offer a better rate when trading with the bank. Only one is drawn here, a three-for-one harbor. It touches two intersections on the coast.",
     title=('Les ports', 'Harbors'), refs=['s1#p2', 's1#Harbors'], hl=['harbor'],
     beats=[beat("Il touche", "It touches", hl=['harbor', V(2, 0, 'ne'), V(2, 0, 'se')])])

# ================================================================ setup
step('setup-board', 'setup',
     "Pour préparer la partie, on pose le voleur, ce pion noir, sur le désert. Il bloque le terrain où il se trouve, on y reviendra. Les cartes Développement sont mélangées face cachée, et les deux cartes spéciales restent à portée de main.",
     "During setup, the robber, this black pawn, goes on the desert. It blocks the terrain it stands on, more on that later. The development cards are shuffled face down, and the two special cards stay within reach.",
     title=("Préparer l'île", 'Prepare the island'), refs=['s1#p3', 's2#Phase de placement'], hl=['robber', hid(2, 2)],
     beats=[beat("Les cartes Développement", "The development cards", hl=['devdeck', 'specials'])])

S1 = (1, 0, 's'); R1 = (1, 1, 'e')
s1 = r1 = None
def a_first():
    global s1; s1 = settle('p1', S1, free=True)
def a_first_road():
    global r1; r1 = road('p1', R1)
step('setup-first-alice', 'setup',
     "Chacun pose ensuite ses premières pièces, en deux tours. Au premier tour, c'est Alice qui commence. Elle pose une colonie sur une intersection, là où trois tuiles se touchent, puis une route sur un chemin, le côté d'une tuile, qui touche sa colonie.",
     "Then everyone places their first pieces, over two rounds. In the first round, Alice goes first. She places a settlement on an intersection, where three hexes meet, then a road on a path, the side of a hex, touching her settlement.",
     title=('Premier tour de placement', 'First placement round'), refs=['s2#Phase de placement', 's1#p3'], hl=['island'],
     beats=[beat("Au premier tour", "In the first round", hl=['dom-p1']),
            beat("Elle pose une colonie", "She places a settlement", do=do_all(a_first, a_first_road),
                 hl=['s-p1-1', 'r-p1-15', HX(1, 0), HX(1, 1), HX(2, 1), 'set-p1', 'road-p1'], seq=[['s-p1-*'], ['r-p1-*']])])
assert s1 == 's-p1-1' and r1 == 'r-p1-15'
def place(p, v, e):
    def run():
        settle(p, v, free=True); road(p, e)
    return run
step('setup-first-others', 'setup',
     "Bruno pose à son tour une colonie et une route. Puis Chloé fait de même, dans le sens des aiguilles d'une montre.",
     "Next, Bruno places a settlement and a road. Then Chloé does the same, going clockwise.",
     title=('Bruno, puis Chloé', 'Bruno, then Chloé'), refs=['s2#Phase de placement'], hl=['dom-p2'],
     beats=[beat("Bruno pose", "Next, Bruno places", do=place('p2', (1, 2, 's'), (0, 3, 'e')), hl=['dom-p2', 's-p2-1', 'r-p2-15'],
                 seq=[['s-p2-*'], ['r-p2-*']]),
            beat("Puis Chloé", "Then Chloé", do=place('p3', (3, 2, 's'), (2, 3, 'e')), hl=['dom-p3', 's-p3-1', 'r-p3-15'],
                 seq=[['s-p3-*'], ['r-p3-*']])])
step('setup-distance', 'setup',
     "Une colonie ne touche jamais une autre colonie, c'est la règle de distance. Les trois intersections voisines doivent rester vides, quelle que soit la couleur.",
     "A settlement never touches another settlement, that's the distance rule. All three neighboring intersections must stay empty, whatever the color.",
     title=('Règle de distance', 'Distance rule'), refs=['s1#p4', 's2#Colonie'], hl=[s1],
     beats=[beat("Les trois intersections", "All three neighboring", hl=[s1] + H(V(1, 0, 'se'), V(1, 0, 'sw'), V(1, 1, 'se'), style='danger'),
                 callouts=[CO(V(1, 1, 'se'), "Interdit : trop près", "Not allowed: too close", 'bottom')])])
assert all(vkey(*v) in V_NB[vkey(*S1)] for v in [(1, 0, 'se'), (1, 0, 'sw'), (1, 1, 'se')])
step('setup-second-chloe', 'setup',
     "Le second tour se joue dans l'autre sens. Chloé, la dernière à avoir joué, place donc aussitôt sa deuxième colonie et sa route.",
     "The second round goes the other way. So Chloé, who placed last, immediately places her second settlement and road.",
     title=("Second tour, à l'envers", 'Second round, reversed'), refs=['s2#Phase de placement'], hl=['dom-p3'],
     beats=[beat("Chloé, la dernière", "So Chloé", do=place('p3', (3, 1, 's'), (3, 2, 'e')), hl=['dom-p3', 's-p3-2', 'r-p3-14'],
                 seq=[['s-p3-*'], ['r-p3-*']])])
step('setup-second-others', 'setup',
     "Puis vient Bruno. Alice pose enfin la toute dernière colonie, avec sa route.",
     "Then comes Bruno. Finally, Alice places the very last settlement, with its road.",
     title=('Bruno, puis Alice', 'Bruno, then Alice'), refs=['s2#Phase de placement'], hl=['dom-p2'],
     beats=[beat("Puis vient Bruno", "Then comes Bruno", do=place('p2', (0, 1, 's'), (0, 1, 'sw')), hl=['dom-p2', 's-p2-2', 'r-p2-14'],
                 seq=[['s-p2-*'], ['r-p2-*']]),
            beat("Alice pose enfin", "Finally, Alice", do=place('p1', (2, 0, 's'), (2, 0, 'se')), hl=['dom-p1', 's-p1-2', 'r-p1-14'],
                 seq=[['s-p1-*'], ['r-p1-*']])])
S2 = {'p1': (2, 0, 's'), 'p2': (0, 1, 's'), 'p3': (3, 1, 's')}
assert adjacent_res(S2['p1']) == sorted(['wool', 'wood', 'grain'])
assert adjacent_res(S2['p2']) == sorted(['brick', 'wool', 'wood'])
assert adjacent_res(S2['p3']) == sorted(['grain', 'brick', 'ore'])
start = {}
def start_cards(*ps):
    def run():
        for p in ps: start[p] = gain(p, *adjacent_res(S2[p]))
    return run
step('setup-resources', 'setup',
     "Chacun reçoit alors une carte Ressource par terrain qui touche sa deuxième colonie. Alice prend ainsi une laine, un bois et un blé. Bruno et Chloé reçoivent eux aussi trois cartes.",
     "Everyone now takes one resource card for each terrain touching their second settlement. So Alice takes wool, lumber and grain. Bruno and Chloé also get three cards each.",
     title=('Ressources de départ', 'Starting resources'), refs=['s2#Phase de placement'],
     hl=['s-p1-2', *[HX(*h) for h in sorted(V_HEXES[vkey(*S2['p1'])])]],
     beats=[beat("Alice prend", "So Alice takes", do=start_cards('p1'), hl=['s-p1-2', *[HX(*h) for h in sorted(V_HEXES[vkey(*S2['p1'])])], 'hand-p1']),
            beat("Bruno et Chloé", "Bruno and Chloé", do=start_cards('p2', 'p3'), hl=['hand-p2', 'hand-p3', 'bank'],
                 seq=[['@hand-p2'], ['@hand-p3']])])

# ================================================================ turn
PHASES = ("🎲 1. Production : lancer les dés\n🤝 2. Commerce\n🔨 3. Construction\n🃏 1 carte Développement à tout moment",
          "🎲 1. Production: roll the dice\n🤝 2. Trade\n🔨 3. Build\n🃏 1 development card at any time")
step('turn-phases', 'turn',
     "La partie commence, et Alice, qui a ouvert la mise en place et posé la toute dernière colonie, joue la première. Chaque tour se joue en trois phases, dans l'ordre, d'abord la production, puis le commerce, enfin la construction. Pendant son tour, un joueur peut aussi jouer une carte Développement à tout moment.",
     "The game begins, and Alice, who opened the setup and placed the very last settlement, goes first. Each turn has three phases, in order, first production, then trade, and finally building. At any time during their turn, a player may also play one development card.",
     section='round', title=('Les trois phases', 'The three phases'), refs=['s1#p3', 's2#Phase de placement'],
     hl=['dom-p1'], zt=PHASES,
     beats=[beat("Chaque tour se joue", "Each turn has", hl=['aid'])])

def roll(a, b): return lambda: set_dice(a, b)
step('turn-roll', 'turn',
     "Alice lance les deux dés. Deux plus trois, cela fait cinq. Les deux terrains marqués 5 produisent, la forêt et les champs.",
     "Alice rolls the two dice. Two plus three makes five. The two terrains marked 5 produce, the forest and the fields.",
     section='production', title=('Lancer les dés', 'Roll the dice'), refs=['s1#p3'], hl=['dice'],
     beats=[beat("Alice lance", "Alice rolls", do=roll(2, 3), hl=['dice']),
            beat("Les deux terrains", "The two terrains", hl=['dice', hid(2, 1), hid(0, 3)])])
prod = production(5)
assert prod == sorted([('p1', 'wood', (2, 1)), ('p1', 'wood', (2, 1)), ('p2', 'grain', (0, 3))]), prod
step('turn-produce', 'turn',
     "Chaque colonie au bord d'un de ces terrains reçoit une carte. Alice a deux colonies près de la forêt, elle prend donc deux bois, et en a maintenant trois. La colonie de Bruno borde les champs, il reçoit donc un blé, même si ce n'est pas son tour.",
     "Every settlement next to one of these terrains earns a card. Alice has two settlements by the forest, so she takes two lumber, and now has three. Bruno has a settlement on the fields, so he gets one grain, even though it is not his turn.",
     section='production', title=('Production', 'Production'), refs=['s1#p3', 's1#p4'],
     hl=[hid(2, 1), hid(0, 3)] + touching((2, 1), (0, 3)),
     beats=[beat("Alice a deux colonies", "Alice has two", do=lambda: gain('p1', 'wood', 'wood'), hl=[hid(2, 1), 's-p1-1', 's-p1-2', 'hand-p1']),
            beat("La colonie de Bruno", "Bruno has a settlement", do=lambda: gain('p2', 'grain'), hl=[hid(0, 3), 's-p2-1', 'hand-p2'])])

assert count('p1', 'wood') == 3
w = [c for c in hands['p1'] if res_of[c] == 'wood'][:2]
b = next(c for c in hands['p3'] if res_of[c] == 'brick')
def trade():
    for c in w: give('p1', 'p3', c)
    give('p3', 'p1', b)
step('turn-trade', 'turn',
     "Vient le commerce. Il manque de l'argile à Alice, elle propose donc deux bois à Chloé contre une argile. Chloé accepte, et les cartes changent de main. Seul le joueur dont c'est le tour peut échanger, avec n'importe quel autre joueur.",
     "Next comes trade. Alice needs brick, so she offers Chloé two lumber for one brick. Chloé accepts, and the cards change hands. Only the player whose turn it is may trade, with any other player.",
     section='trade', title=('Commerce entre joueurs', 'Trading with players'), refs=['s1#p4'], hl=['hand-p1'],
     beats=[beat("Il manque", "Alice needs", hl=w + [b], arrows=[AR(w[1], b, 2.5), AR(b, w[1], 2.5)]),
            beat("Chloé accepte", "Chloé accepts", do=trade, hl=w + [b], seq=[w, [b]]),
            beat("Seul le joueur", "Only the player", hl=['dom-p1'])])

COSTS = ("🛣️ Route : 🧱🪵\n🏠 Colonie : 🧱🪵🐑🌾\n⛪ Ville : 🪨🪨🪨🌾🌾\n🃏 Carte Développement : 🪨🐑🌾",
         "🛣️ Road: 🧱🪵\n🏠 Settlement: 🧱🪵🐑🌾\n⛪ City: 🪨🪨🪨🌾🌾\n🃏 Development card: 🪨🐑🌾")
step('turn-costs', 'turn',
     "Vient enfin la construction, et chaque pièce ou carte a son prix, rappelé sur la fiche. Une route coûte une argile et un bois, une colonie une argile, un bois, une laine et un blé. Une ville coûte trois minerais et deux blés, une carte Développement un minerai, une laine et un blé.",
     "Last comes building, and everything has a price, shown on the player aid. A road costs brick and lumber, a settlement brick, lumber, wool and grain. A city costs three ore and two grain, a development card ore, wool and grain.",
     section='build', title=('Coûts de construction', 'Building costs'), refs=['s1#p4', 's1#p5'], hl=['aid'], zt=COSTS)
R3 = (2, 1, 'sw')
step('turn-road', 'turn',
     "Alice paie une argile et un bois à la réserve. Elle prend une route parmi ses pièces et prolonge son réseau. Une nouvelle route doit toujours toucher une route, une colonie ou une ville du même joueur.",
     "Alice pays one brick and one lumber to the bank. She takes a road from her pieces and extends her network. A new road must always touch one of its owner's roads, settlements or cities.",
     section='build', title=('Construire une route', 'Build a road'), refs=['s1#p4'], hl=['hand-p1'],
     beats=[beat("Alice paie", "Alice pays", do=lambda: pay('p1', *COST['road']), hl=['hand-p1', 'bank']),
            beat("Elle prend une route", "She takes a road", do=lambda: road('p1', R3), hl=['r-p1-13', 'road-p1']),
            beat("Une nouvelle route", "A new road", hl=['r-p1-13', 'r-p1-15', 's-p1-1'])])
step('turn-pass', 'turn',
     "Son tour fini, Alice passe les dés à son voisin de gauche, Bruno. Il commence son tour par la production.",
     "Once her turn is over, Alice passes the dice to the player on her left, Bruno. He starts his turn with production.",
     section='end-turn', title=('Passer les dés', 'Pass the dice'), refs=['s1#p3'], hl=['dice', 'dom-p1'],
     beats=[beat("Il commence", "He starts", hl=['dice', 'dom-p2'])], zt=PHASES)

# --- quelques tours plus tard : Alice a économisé (cartes reçues entre-temps)
for r_ in ['brick', 'wood', 'ore', 'ore', 'ore', 'grain', 'grain']: new_card('p1', r_)
assert sorted(res_of[c] for c in hands['p1']) == sorted(['wool', 'grain', 'brick', 'wood', 'ore', 'ore', 'ore', 'grain', 'grain'])
set_dice(6, 4)
S3 = (2, 1, 's')
step('turn-settlement', 'turn',
     "Quelques tours plus tard, Alice a économisé. Elle paie une argile, un bois, une laine et un blé. Puis elle pose une colonie au bout de sa route, en respectant la règle de distance.",
     "A few turns later, Alice has saved up. She pays one brick, one lumber, one wool and one grain. Then she places a settlement at the end of her road, following the distance rule.",
     section='grow', title=('Construire une colonie', 'Build a settlement'), refs=['s1#p4', 's2#Colonie'], hl=['hand-p1'], full=True,
     zt=COSTS,
     beats=[beat("Elle paie", "She pays", do=lambda: pay('p1', *COST['settlement']), hl=['hand-p1', 'bank']),
            beat("Puis elle pose", "Then she places", do=lambda: settle('p1', S3), hl=['s-p1-3', 'r-p1-13', 'set-p1'])])
c1 = None
def a_city():
    global c1; c1 = upgrade('p1', S1)
step('turn-city', 'turn',
     "Dans la foulée, Alice paie trois minerais et deux blés. Elle remplace une de ses colonies par une ville. La colonie revient parmi ses pièces, et la ville vaut deux points.",
     "Right after, Alice pays three ore and two grain. She replaces one of her settlements with a city. The settlement goes back to her pieces, and the city is worth two points.",
     section='grow', title=('Construire une ville', 'Build a city'), refs=['s1#p4', 's1#Cities'], hl=['hand-p1'],
     beats=[beat("Dans la foulée", "Right after", do=lambda: pay('p1', *COST['city']), hl=['hand-p1', 'bank']),
            beat("Elle remplace", "She replaces", do=a_city, hl=['v-p1-1', 's-p1-1', 'set-p1', 'city-p1'], seq=[['s-p1-1'], ['v-p1-1']])])
assert hands['p1'] == [] and c1 == 'v-p1-1'
prod = production(9)
assert prod == sorted([('p1', 'ore', (1, 1)), ('p1', 'ore', (1, 1)), ('p3', 'wood', (3, 3))]), prod
step('turn-city-produce', 'turn',
     "Une ville produit deux fois plus. Au tour suivant, Bruno lance les dés et fait neuf. La montagne 9 donne deux minerais à la ville d'Alice. La forêt 9, elle, ne donne qu'un bois à la colonie de Chloé.",
     "A city produces twice as much. On the next turn, Bruno rolls a nine. The mountain marked 9 gives two ore to Alice's city. The forest marked 9 gives only one lumber to Chloé's settlement.",
     section='grow', title=('Une ville produit double', 'A city produces double'), refs=['s1#p4'], hl=[c1],
     beats=[beat("Au tour suivant", "On the next turn", do=roll(4, 5), hl=['dice']),
            beat("La montagne 9", "The mountain marked 9", do=lambda: gain('p1', 'ore', 'ore'), hl=[hid(1, 1), c1, 'hand-p1']),
            beat("La forêt 9", "The forest marked 9", do=lambda: gain('p3', 'wood'), hl=[hid(3, 3), 's-p3-1', 'hand-p3'])])

# ================================================================ special : plus tard dans la partie
# Nouvelles constructions entre-temps (Alice au port, Chloé), mains et cartes Développement de ce moment.
for p in PIDS:
    for c in list(hands[p]): drop(c)
    hands[p] = []
road('p1', (2, 0, 'e')); S_PORT = settle('p1', (2, 0, 'ne'))   # la colonie revenue dans ses pièces repart sur l'île
road('p3', (3, 2, 'se'))
gain('p1', 'wool', 'wool', 'wool', 'grain', 'brick', 'wood', 'ore')
gain('p2', 'ore', 'wool', 'grain')
gain('p3', 'grain', 'grain', 'brick', 'brick', 'wood', 'ore', 'ore', 'wool', 'wool')
for k in ('dev-x1', 'dev-x2'): drop(k)
put('dev-k1', 'dev-p2', index=0); put('dev-k2', 'dev-p2', index=1)
put('dev-roads', 'dev-p3', index=0, faceUp=False)
put('dev-k3', 'devdeck', index=9, faceUp=False)
assert count('p1') == 7 and count('p3') == 9
step('special-seven', 'special',
     "Plus tard, Bruno fait sept. Personne ne produit. Chaque joueur qui a plus de sept cartes Ressource en défausse la moitié, arrondie à l'inférieur.",
     "Later, Bruno rolls a seven. Nobody produces. Every player holding more than seven resource cards discards half of them, rounded down.",
     section='seven', title=('Un sept aux dés', 'Rolling a seven'), refs=['s1#p5', 's2#7 aux dés'], hl=['dice'], full=True, zt=PHASES,
     beats=[beat("Plus tard", "Later", do=roll(3, 4), hl=['dice']),
            beat("Chaque joueur", "Every player", hl=['hand-p1', 'hand-p3'])])
DISC = ['wood', 'ore', 'ore', 'wool']
assert len(DISC) == count('p3') // 2
step('special-discard', 'special',
     "Chloé a neuf cartes, elle en rend donc quatre de son choix à la réserve. Alice en a sept, pas plus, elle garde donc tout.",
     "Chloé has nine cards, so she returns four of her choice to the bank. Alice has seven, not more, so she keeps them all.",
     section='seven', title=('Défausser la moitié', 'Discard half'), refs=['s1#p5', 's2#7 aux dés'], hl=['hand-p3'],
     beats=[beat("Chloé a neuf", "Chloé has nine", do=lambda: pay('p3', *DISC), hl=['hand-p3', 'bank']),
            beat("Alice en a sept", "Alice has seven", hl=['hand-p1'])])
assert count('p3') == 5
step('special-robber', 'special',
     "Ensuite, Bruno doit déplacer le voleur sur un autre terrain. Il choisit la montagne 9, à côté de la ville d'Alice. Tant que le voleur y reste, ce terrain ne produit rien.",
     "Then Bruno must move the robber to another terrain. He picks mountain 9, next to Alice's city. As long as the robber stays there, that terrain produces nothing.",
     section='seven', title=('Le voleur', 'The robber'), refs=['s1#p5', 's2#Pion Voleurs'], hl=['robber'],
     beats=[beat("Il choisit", "He picks", do=lambda: set_robber((1, 1)), hl=['robber', hid(1, 1), c1]),
            beat("Tant que le voleur", "As long as", hl=[hid(1, 1), 'robber'])])
assert all(h != (1, 1) for _, _, h in production(9))
assert victims((1, 1), 'p2') == ['p1']
stolen = next(c for c in hands['p1'] if res_of[c] == 'ore')
step('special-steal', 'special',
     "Pour finir, Bruno vole une carte au hasard à un joueur qui a une colonie ou une ville au bord de ce terrain. Seule Alice en a une, et Bruno lui prend un minerai.",
     "Finally, Bruno steals one random card from a player with a settlement or city next to that terrain. Only Alice has one, and Bruno takes an ore from her.",
     section='seven', title=('Voler une carte', 'Steal a card'), refs=['s1#p5'], hl=[hid(1, 1), c1],
     beats=[beat("Seule Alice", "Only Alice", do=lambda: give('p1', 'p2', stolen), hl=[stolen, 'hand-p1', 'hand-p2'])])

def buy_dev():
    put('dev-k3', 'dev-p2', index=2, faceUp=False)
step('special-buy-dev', 'special',
     "Toujours pendant son tour, Bruno paie un minerai, une laine et un blé. Il pioche une carte Développement et la garde cachée. Il ne peut pas la jouer pendant le tour où il l'achète.",
     "Still on his turn, Bruno pays one ore, one wool and one grain. He draws a development card and keeps it hidden. He cannot play it on the turn he buys it.",
     section='dev', title=('Acheter une carte', 'Buy a card'), refs=['s1#p4', 's1#p5'], hl=['hand-p2'],
     beats=[beat("Toujours pendant", "Still on his turn", do=lambda: pay('p2', *COST['dev']), hl=['hand-p2', 'bank']),
            beat("Il pioche", "He draws", do=buy_dev, hl=['dev-k3', 'devdeck'])])
assert victims((3, 2), 'p2') == ['p1', 'p3']
stolen2 = next(c for c in hands['p3'] if res_of[c] == 'brick')
step('special-knight', 'special',
     "Au tour suivant, Bruno joue cette carte, un Chevalier, et la retourne devant lui. Comme après un sept, il déplace le voleur sur la colline 11. Alice et Chloé sont toutes deux installées au bord de cette colline, et Bruno choisit de voler Chloé.",
     "On his next turn, Bruno plays this card, a Knight, and turns it face up in front of him. Just as with a seven, he moves the robber onto the hills marked 11. Alice and Chloé both have pieces next to these hills, and Bruno chooses to rob Chloé.",
     section='dev', title=('Le Chevalier', 'The Knight'), refs=['s1#p5', 's2#Cartes Chevalier'], hl=['dev-k3'],
     beats=[beat("Au tour suivant", "On his next turn", do=lambda: put('dev-k3', 'dev-p2', index=2), hl=['dev-k3']),
            beat("Comme après un sept", "Just as with", do=lambda: set_robber((3, 2)), hl=['robber', hid(3, 2)]),
            beat("Alice et Chloé", "Alice and Chloé", do=lambda: give('p3', 'p2', stolen2), hl=[hid(3, 2), stolen2, 'hand-p3', 'hand-p2'])])
assert sum(1 for k in ('dev-k1', 'dev-k2', 'dev-k3') if state[k]['zone'] == 'dev-p2' and state[k].get('faceUp', True)) == 3
step('special-army', 'special',
     "Avec ce Chevalier, Bruno en a joué trois, le minimum pour la carte Armée la plus puissante. Il est le premier, il la prend donc, et elle vaut deux points. Un joueur qui jouera plus de Chevaliers la lui reprendra.",
     "With this Knight, Bruno has now played three, the minimum for the Largest Army card. He is the first, so he takes it, and it is worth two points. A player who plays more Knights will take it from him.",
     section='dev', title=('Armée la plus puissante', 'Largest Army'), refs=['s1#p5', 's2#Armée la plus puissante'],
     hl=['dev-k1', 'dev-k2', 'dev-k3'],
     beats=[beat("Il est le premier", "He is the first", do=lambda: put('sp-army', 'dev-p2', index=3), hl=['sp-army', 'specials', 'dev-p2'])])
RC4, RC5 = (3, 3, 'sw'), (3, 1, 'se')
def chloe_roads():
    road('p3', RC4); road('p3', RC5)
step('special-road-building', 'special',
     "Vient le tour de Chloé. Elle joue une carte Progrès, Construction de routes. Elle pose alors deux routes sans rien payer. Une carte Progrès est retirée du jeu une fois jouée.",
     "Now it is Chloé's turn. She plays a progress card, Road Building. She then places two roads without paying anything. A progress card is removed from the game once played.",
     section='dev', title=('Construction de routes', 'Road Building'), refs=['s1#p5', 's1#Progress Cards'], hl=['dom-p3'],
     beats=[beat("Elle joue", "She plays", do=lambda: put('dev-roads', 'dev-p3', index=0), hl=['dev-roads']),
            beat("Elle pose alors", "She then places", do=chloe_roads, hl=['dev-roads', 'r-p3-12', 'r-p3-11', 'road-p3'],
                 seq=[['r-p3-12'], ['r-p3-11']]),
            beat("Une carte Progrès", "A progress card", do=lambda: drop('dev-roads'), hl=['dev-p3'])])
assert longest_road('p3') == 5 and longest_road('p1') < 5 and longest_road('p2') < 5
CHAIN = [k for k, v in state.items() if k.startswith('r-p3-') and v['zone'] == 'island']
step('special-longest-road', 'special',
     "La route de Chloé compte maintenant cinq routes d'affilée, sans compter les embranchements. Chloé prend donc la carte Route la plus longue, qui vaut deux points.",
     "Chloé's road now has five pieces in a row, not counting branches. So Chloé takes the Longest Road card, worth two points.",
     section='dev', title=('Route la plus longue', 'Longest Road'), refs=['s1#p4', 's2#Route commerciale la plus longue'], hl=CHAIN,
     beats=[beat("Chloé prend", "So Chloé takes", do=lambda: put('sp-road', 'dev-p3', index=0), hl=CHAIN + ['sp-road', 'specials'])])
step('special-dev-cards', 'special',
     "Il existe d'autres cartes Progrès. La carte Invention donne deux ressources au choix, et la carte Monopole oblige les autres joueurs à céder toutes leurs cartes d'une ressource à celui qui la joue. Quant aux cartes Point de victoire, elles restent cachées jusqu'à la victoire.",
     "There are other progress cards. Year of Plenty gives two resources of the player's choice, and Monopoly makes every other player hand over all their cards of one resource. Victory point cards stay hidden until their owner wins.",
     section='dev', title=('Les autres cartes', 'The other cards'), refs=['s1#p5', 's2#Cartes Progrès'], hl=['aid', 'devdeck'],
     zt=("⚔️ Chevalier : déplace le voleur\n🛤️ Construction de routes : 2 routes\n🎁 Invention : 2 ressources\n💰 Monopole · ⭐ Point de victoire : 1",
         "⚔️ Knight: move the robber\n🛤️ Road Building: 2 roads\n🎁 Year of Plenty: 2 resources\n💰 Monopoly · ⭐ Victory point: 1"))

assert count('p1', 'wool') >= 3
ore_card = None
def harbor_trade():
    global ore_card
    pay('p1', 'wool', 'wool', 'wool')
def harbor_take():
    global ore_card
    ore_card = new_card('p1', 'ore')
step('special-harbor', 'special',
     "On peut aussi commercer avec la réserve, qui échange toujours quatre cartes identiques contre une au choix. Alice a une colonie sur un port trois contre un. Elle ne donne donc que trois laines, et prend un minerai.",
     "Players can also trade with the bank, which always swaps four identical cards for one of their choice. Alice has a settlement on a three-for-one harbor. So she gives only three wool, and takes one ore.",
     section='maritime', title=('Commerce maritime et ports', 'Maritime trade and harbors'), refs=['s1#p4', 's1#Maritime Trade'],
     hl=['bank'],
     beats=[beat("Alice a une colonie", "Alice has a settlement", hl=['harbor', S_PORT]),
            beat("Elle ne donne donc", "So she gives", do=do_all(harbor_trade, harbor_take), hl=['harbor', S_PORT, 'hand-p1', 'bank'],
                 seq=[['@null'], ['@hand-p1']])])

# ================================================================ end
for p in PIDS:
    for c in list(hands[p]): drop(c)
    hands[p] = []
road('p2', (0, 2, 'nw')); settle('p2', (0, 2, 'nw'))
road('p2', (0, 3, 'se')); settle('p2', (0, 3, 's'))
upgrade('p2', (1, 2, 's')); upgrade('p2', (0, 1, 's'))
upgrade('p1', (2, 0, 's'))
upgrade('p3', (3, 2, 's'))
put('dev-vp1', 'dev-p2', index=4, faceUp=False); put('dev-vp2', 'dev-p2', index=5, faceUp=False)
gain('p1', 'grain', 'ore', 'wool'); gain('p2', 'brick', 'wood'); gain('p3', 'wood', 'wood', 'grain')
SPECIAL = {'p1': 0, 'p2': 2, 'p3': 2}   # Armée la plus puissante (Bruno), Route la plus longue (Chloé)
assert state['sp-army']['zone'] == 'dev-p2' and state['sp-road']['zone'] == 'dev-p3'
pts = {p: building_points(p) + SPECIAL[p] for p in PIDS}
assert pts == {'p1': 6, 'p2': 8, 'p3': 5}, pts
assert longest_road('p2') < 5 or longest_road('p2') <= longest_road('p3')
set_dice(6, 2)
NUM_FR = {5: 'cinq', 6: 'six', 8: 'huit', 10: 'dix'}
NUM_EN = {5: 'five', 6: 'six', 8: 'eight', 10: 'ten'}
SCORE = lambda b: (f"🔴 Alice : {pts['p1']} points\n🔵 Bruno : {pts['p2'] + b} points{' 🏆' if b else ''}\n⚪ Chloé : {pts['p3']} points",
                   f"🔴 Alice: {pts['p1']} points\n🔵 Bruno: {pts['p2'] + b} points{' 🏆' if b else ''}\n⚪ Chloé: {pts['p3']} points")
B_BUILD = [k for k, v in state.items() if (k.startswith('s-p2-') or k.startswith('v-p2-')) and v['zone'] == 'island']
step('end-count', 'end',
     f"La partie touche à sa fin, au tour de Bruno. Une colonie vaut un point, une ville deux, une carte spéciale deux. Alice a {NUM_FR[pts['p1']]} points, Bruno {NUM_FR[pts['p2']]} et Chloé {NUM_FR[pts['p3']]}.",
     f"The game is nearly over, and it is Bruno's turn. A settlement is worth one point, a city two, a special card two. Alice has {NUM_EN[pts['p1']]} points, Bruno {NUM_EN[pts['p2']]} and Chloé {NUM_EN[pts['p3']]}.",
     title=('Compter les points', 'Counting points'), refs=['s1#p4', 's1#p5'], hl=['island'], full=True, zt=SCORE(0),
     beats=[beat("Une colonie vaut", "A settlement is", hl=B_BUILD + ['sp-army']),
            beat("Alice a", "Alice has", hl=['aid'])])
VP_N = 2
assert pts['p2'] + VP_N == 10
step('end-win', 'end',
     "Bruno révèle alors ses deux cartes Point de victoire. Il a dix points pendant son tour, il gagne donc la partie. Un joueur qui atteint dix points hors de son tour doit attendre son propre tour pour gagner.",
     "Bruno then reveals his two victory point cards. He has ten points on his own turn, so he wins the game. A player who reaches ten points outside their turn must wait for their own turn to win.",
     title=('Victoire', 'Victory'), refs=['s1#p5'], hl=['dev-vp1', 'dev-vp2'], zt=SCORE(VP_N),
     beats=[beat("Bruno révèle", "Bruno then reveals", do=lambda: (put('dev-vp1', 'dev-p2', index=4), put('dev-vp2', 'dev-p2', index=5)),
                 hl=['dev-vp1', 'dev-vp2']),
            beat("Il a dix points", "He has ten points", hl=['aid', 'dom-p2'])])

# ================================================================ écriture
for p in PIDS:   # pièces : jamais plus que le stock d'un joueur
    on = [k for k, v in state.items() if k.startswith(('s-' + p, 'v-' + p, 'r-' + p)) and v['zone'] == 'island']
    assert len(on) <= N_SET + N_CITY + N_ROAD
sc = {
    '$schema': '../../schema/scenario.schema.json', 'schemaVersion': '0.1',
    'game': {
        'slug': 'catan', 'title': T('Catan', 'Catan'),
        'tagline': T("Chaque joueur colonise l'île, récolte des ressources, construit routes, colonies et villes, et tente d'être le premier à dix points.",
                     "Players settle the island, gather resources, build roads, settlements and cities, and race to be the first to ten points."),
        'languages': ['fr', 'en'], 'players': [3, 4], 'durationMin': 75, 'age': 10, 'year': 1995,
        'publisher': 'Kosmos / Catan GmbH', 'designers': ['Klaus Teuber'],
        'sources': [
            {'id': 's1', 'label': "Catan — Game Rules & Almanac, 5e édition (Catan GmbH, 2015)",
             'url': 'https://world-of-board-games.com.sg/docs/Catan-5ed.pdf', 'accessed': '2026-12-04'},
            {'id': 's2', 'label': "CATAN — Almanach, version française (Kosmos, 2022)",
             'url': 'https://storage.googleapis.com/media-dtl-storage/Manuals/CATAN_Console_Edition_Almanac_FR.pdf', 'accessed': '2026-12-04'}]},
    'board': {'width': BOARD_W, 'height': BOARD_H, 'cardSize': CARD, 'tokenSize': 36},
    'players': PLAYERS, 'zones': zones, 'components': components,
    'chapters': [
        {'id': 'goal', 'title': T('But du jeu', 'Goal')},
        {'id': 'components', 'title': T('Matériel', 'Components')},
        {'id': 'setup', 'title': T('Mise en place', 'Setup')},
        {'id': 'turn', 'title': T('Tour de jeu', 'Playing a turn'), 'sections': [
            {'id': 'round', 'title': T('Un tour', 'A turn')},
            {'id': 'production', 'title': T('Production', 'Production')},
            {'id': 'trade', 'title': T('Commerce', 'Trade')},
            {'id': 'build', 'title': T('Construction', 'Building')},
            {'id': 'end-turn', 'title': T('Fin du tour', 'End of turn')},
            {'id': 'grow', 'title': T('Colonies et villes', 'Settlements and cities')}]},
        {'id': 'special', 'title': T('Cas particuliers', 'Special cases'), 'sections': [
            {'id': 'seven', 'title': T('Le sept', 'Rolling a seven')},
            {'id': 'dev', 'title': T('Cartes Développement', 'Development cards')},
            {'id': 'maritime', 'title': T('Commerce maritime', 'Maritime trade')}]},
        {'id': 'end', 'title': T('Fin de partie', 'End of the game')}],
    'steps': steps,
}
with open(OUT, 'w') as fh:
    json.dump(sc, fh, ensure_ascii=False, indent=1); fh.write('\n')
print(len(steps), 'étapes', dict(Counter(s['chapter'] for s in steps)), 'points', pts)
