#!/usr/bin/env python3
"""Génère games/la-guerre-des-moutons/scenario.json et rejoue la partie d'exemple en vérifiant les règles.

On modifie ce script, jamais scenario.json (il serait écrasé). Lancer : python3 games/la-guerre-des-moutons/gen.py

Organisation :
  1. matériel et mécanique (cartes en quarts, raccords, prés, enclos, forêts, loups, multipioche) ;
  2. le plan de la partie (qui pose quelle carte, où) : une première passe le rejoue sans rien écrire,
     pour dessiner les cartes de fin de partie et savoir ce que chacun pioche ;
  3. le tutoriel, étape par étape, qui rejoue ce plan et vérifie chaque coup.
"""
import json, copy, os, re, random
from collections import Counter

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'scenario.json')
def T(fr, en): return {'fr': fr, 'en': en}

# ================================================================ matériel
SIDES = ['n', 'e', 's', 'w']
DIR = {'n': (0, -1), 'e': (1, 0), 's': (0, 1), 'w': (-1, 0)}
OPP = {'n': 's', 's': 'n', 'e': 'w', 'w': 'e'}
DIAG = {'ne': ('n', 'e'), 'se': ('e', 's'), 'sw': ('s', 'w'), 'nw': ('w', 'n')}   # demi-diagonales entre deux quarts
SHEEP = {  # couleur de mouton : teinte, motif (daltonisme), noms
    'R': ('#d64545', 'spots', T('rouge', 'red')),
    'B': ('#3d85c6', 'stripes', T('bleu', 'blue')),
    'J': ('#e8c21e', 'checks', T('jaune', 'yellow')),
    'N': ('#2d2d2d', 'zigzag', T('noir', 'black')),
}
MEADOW = set(SHEEP)                       # un quart de pré = sa couleur de mouton ; 'F' forêt ; 'V' village
TERRAINS = [
    {'id': 'pre', 'label': T('Pré', 'Meadow'), 'color': '#a3d16b', 'pattern': 'grass', 'fence': True},
    {'id': 'foret', 'label': T('Forêt', 'Forest'), 'color': '#2f6b45', 'pattern': 'trees', 'fence': False},
    {'id': 'village', 'label': T('Village', 'Village'), 'color': '#e8c993', 'pattern': 'houses', 'fence': True},
]

TILES = {}       # id -> {'q': {côté: 'R'|'B'|'J'|'N'|'F'|'V'}, 'open': [...], 'kind': 'land'|'village'|'wolf'|'hunter'|'shepherd'}

def part(code):
    if code == 'F': return {'terrain': 'foret'}
    if code == 'V': return {'terrain': 'village'}
    col, mark, _ = SHEEP[code]
    return {'terrain': 'pre', 'icon': 'sheep', 'color': col, 'mark': mark}

def design(cid):
    t = TILES[cid]
    if t['kind'] == 'village': return {'split': 'none', 'fill': {'terrain': 'village', 'icon': '⛲'}}
    if t['kind'] == 'wolf': return {'split': 'none', 'fill': {'terrain': 'foret', 'icon': '🐺'}}
    if t['kind'] == 'hunter': return {'split': 'none', 'fill': {'terrain': 'foret', 'icon': '🏹'}}
    if t['kind'] == 'shepherd': return {'split': 'none', 'fill': dict(part(t['q']['n']), count=4)}
    d = {'split': 'diagonals', 'quarters': {s: part(t['q'][s]) for s in SIDES}}
    if t['open']: d['open'] = sorted(t['open'])
    return d

def special(cid, kind, code):
    TILES[cid] = {'q': {s: code for s in SIDES}, 'open': [], 'kind': kind}

def land(cid, quarters, opens=()):
    q = dict(zip(SIDES, quarters))
    assert not ('F' in quarters and 'V' in quarters), (cid, 'aucune carte ne porte à la fois de la forêt et du village [s1 p.6]')
    for o in opens:
        a, b = DIAG[o]
        assert q[a] == q[b] and q[a] in MEADOW, (cid, 'clôture absente entre deux quarts différents', o)
    TILES[cid] = {'q': q, 'open': list(opens), 'kind': 'land'}

special('vil', 'village', 'V')
special('wolf', 'wolf', 'F')
special('hunter', 'hunter', 'F')
special('hunter2', 'hunter', 'F')
special('q-p1', 'shepherd', 'R')          # carte « ? » d'Alice : berger rouge au dos
special('q-p2', 'shepherd', 'B')          # carte « ? » de Bruno : berger bleu au dos

# ================================================================ mécanique (plateau : case -> carte du dessus)
def nb(cell, s): return (cell[0] + DIR[s][0], cell[1] + DIR[s][1])

class Table:
    def __init__(self):
        self.top, self.under = {}, {}          # case -> carte visible ; case -> carte recouverte (loup sous un chasseur)
    def touching(self, cell):
        return [self.top[nb(cell, s)] for s in SIDES if nb(cell, s) in self.top]
    def legal(self, cid, cell, cover=False):
        """Règles de pose : contre une carte posée, dessins identiques sur les côtés qui se touchent."""
        t = TILES[cid]
        if cover:
            assert t['kind'] == 'hunter' and TILES[self.top.get(cell, 'vil')]['kind'] == 'wolf', ('seul un chasseur recouvre un loup', cid, cell)
        else:
            assert cell not in self.top, ('case prise', cid, cell)
            assert self.touching(cell), ('carte posée sans toucher le paysage', cid, cell)
        for s in SIDES:
            o = self.top.get(nb(cell, s))
            if o: assert TILES[o]['q'][OPP[s]] == t['q'][s], ('dessins différents', cid, cell, s, o)
        if len(self.top) == 1:
            assert 'vil' in self.touching(cell), 'la première carte touche la place du village'
        if t['kind'] == 'wolf':
            for f in self.forests_of(cid, cell):
                assert not f['hunter'], ('un chasseur garde cette forêt, aucun loup ne peut y entrer', cell)
    def place(self, cid, cell, cover=False):
        self.legal(cid, cell, cover)
        if cover: self.under[cell] = self.top[cell]
        self.top[cell] = cid
        return len(self.touching(cell))      # multipioche : autant de cartes que de cartes touchées

    # --- régions : quarts reliés dans une carte (demi-diagonale ouverte, forêt continue, carte d'une seule pièce)
    #     et d'une carte à l'autre par les côtés.
    def regions(self, extra=None):
        top = dict(self.top)
        if extra: top[extra[1]] = extra[0]
        parent = {}
        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]; x = parent[x]
            return x
        def union(a, b): parent[find(a)] = find(b)
        for cell, cid in top.items():
            for s in SIDES: parent[(cell, s)] = (cell, s)
        for cell, cid in top.items():
            t = TILES[cid]
            for d, (a, b) in DIAG.items():
                qa, qb = t['q'][a], t['q'][b]
                if qa != qb or qa == 'V': continue
                if t['kind'] != 'land' or qa == 'F' or d in t['open']: union((cell, a), (cell, b))
            for s in ('e', 's'):
                o = nb(cell, s)
                if o in top and t['q'][s] != 'V': union((cell, s), (o, OPP[s]))
        groups = {}
        for node in parent: groups.setdefault(find(node), []).append(node)
        out = []
        for nodes in groups.values():
            cell, s = nodes[0]
            code = TILES[top[cell]]['q'][s]
            if code == 'V': continue
            out.append({'code': code, 'nodes': sorted(nodes), 'root': find(nodes[0]),
                        'closed': all(nb(c, s_) in top for c, s_ in nodes)})
        node_region = {n: r for r in out for n in r['nodes']}
        for r in out:
            cids = {top[c] for c, _ in r['nodes']}
            r['cards'] = cids
            if r['code'] == 'F':
                r['wolf'] = any(TILES[c]['kind'] == 'wolf' for c in cids)        # un loup recouvert n'est plus là
                r['hunter'] = any(TILES[c]['kind'] == 'hunter' for c in cids)
            else:
                r['sheep'] = len(r['nodes'])                                       # un mouton par quart de pré
                forests = set()
                for c, s in r['nodes']:                                            # forêt voisine dans la même carte
                    for a, b in DIAG.values():
                        o = b if s == a else a if s == b else None
                        if o and TILES[top[c]]['q'][o] == 'F': forests.add(node_region[(c, o)]['root'])
                r['forests'] = forests
        by_root = {r['root']: r for r in out}
        for r in out:
            if r['code'] != 'F': r['threat'] = any(by_root[f]['wolf'] for f in r['forests'])
        return out
    def forests_of(self, cid, cell):
        rs = self.regions(extra=(cid, cell))
        return [r for r in rs if r['code'] == 'F' and (cell, 'n') in r['nodes']]
    def region_at(self, cell, s):
        return next(r for r in self.regions() if (cell, s) in r['nodes'])
    def enclosures(self, code):
        """Enclos fermés d'une couleur, du plus grand au plus petit ; ceux qu'un loup menace valent 0."""
        rs = [r for r in self.regions() if r['code'] == code and r['closed']]
        return sorted(rs, key=lambda r: (-(0 if r['threat'] else r['sheep']), r['nodes']))
    def score(self, code):
        es = self.enclosures(code)
        return 0 if not es or es[0]['threat'] else es[0]['sheep']

# ================================================================ plan de la partie
# Chaque coup : (joueur, carte, case, dessin). Dessin 'NESW' : une lettre par côté (R B J N pré de cette couleur,
# F forêt, V village) ; '.' = recopié de la carte voisine déjà posée ; '?' = tiré au hasard (cartes de fin de partie).
# Les cartes sont nommées d'après leur case (t-32 = colonne 3, ligne 2), village au centre en (3, 3).
VIL = (3, 3)
COLS, ROWS = 7, 6
PLAN = [
    # tour de jeu
    ('p1', 't-32', (3, 2), 'RR.J', ['ne']),     # contre la fontaine : côté village
    ('p2', 't-42', (4, 2), 'NBJ.', []),          # pré rouge contre pré rouge
    ('p1', 't-43', (4, 3), '.JV.', ['ne']),      # touche deux cartes : multipioche
    ('p2', 't-22', (2, 2), 'J.BF', []),          # tours suivants (en une étape)
    ('p1', 't-52', (5, 2), 'FBF.', []),
    ('p2', 't-34', (3, 4), '.JNJ', []),
    ('p1', 't-21', (2, 1), 'JR.F', []),
    ('p2', 't-23', (2, 3), '..VB', ['nw']),
    ('p1', 't-31', (3, 1), 'VJ..', ['sw']),      # ferme l'enclos rouge
    ('p2', 't-13', (1, 3), 'F.FF', []),          # ferme l'enclos bleu, bordé de forêt
    # cas particuliers
    ('p1', 'wolf', (1, 2), None, []),
    ('p2', 'hunter', (1, 2), 'cover', []),
    ('p1', 'hunter2', (5, 1), None, []),
    ('p2', 'q-p2', (6, 2), None, []),            # Bruno dévoile sa couleur
    ('p2', 't-53', (5, 3), '.F?.', []),          # son coup gratuit
]
END_PRE = [('p1', (4, 1)), ('p2', (1, 1))]     # le sac se vide
END_POST = [(2, 4), (4, 4), (3, 0), (1, 4), (0, 3), (2, 0), (3, 5), (5, 4), (2, 5), (4, 5), (1, 0), (4, 0), (0, 2), (1, 5), (5, 5)]
assert all(0 <= c < 7 and 0 <= r < 6 for c, r in END_POST)   # Alice finit sa main
SEED = 7

def make_tile(table, cid, cell, spec, opens, rng):
    q = []
    for s, ch in zip(SIDES, spec):
        o = table.top.get(nb(cell, s))
        if ch == '.':
            assert o, (cid, 'côté', s, 'sans voisine à recopier')
            q.append(TILES[o]['q'][OPP[s]])
        elif ch == '?':
            q.append(TILES[o]['q'][OPP[s]] if o else '?')
        else:
            if o: assert TILES[o]['q'][OPP[s]] == ch, (cid, s, 'ne correspond pas à', o)
            q.append(ch)
    for i, ch in enumerate(q):                 # côtés libres : jamais forêt et village sur la même carte
        if ch == '?':
            pool = [c for c in 'RBJNFFVV' if not (c == 'F' and 'V' in q) and not (c == 'V' and 'F' in q)]
            q[i] = rng.choice(pool)
    if opens == '?':
        opens = [d for d, (a, b) in DIAG.items() if q[SIDES.index(a)] == q[SIDES.index(b)] in MEADOW and rng.random() < 0.5]
    land(cid, q, opens)

def full_plan():
    """Première passe : rejoue le plan, dessine les cartes de fin, compte les pioches de chacun."""
    rng = random.Random(SEED)
    tb = Table(); tb.top[VIL] = 'vil'
    plays = []
    hand = {'p1': 4, 'p2': 4}
    drawn = {'p1': 0, 'p2': 0}
    def play(p, cid, cell, spec, opens, bag_open=True):
        cover = spec == 'cover'
        if cid not in TILES: make_tile(tb, cid, cell, spec, opens, rng)
        n = tb.place(cid, cell, cover)
        k = n if bag_open else 0
        if cid != 'q-p2': hand[p] -= 1
        hand[p] += k; drawn[p] += k
        plays.append((p, cid, cell, cover, k))
    for p, cid, cell, spec, opens in PLAN: play(p, cid, cell, spec, opens)
    for p, cell in END_PRE: play(p, f't-{cell[0]}{cell[1]}', cell, '????', '?')
    post = iter(END_POST)
    while hand['p1'] > 0:                                    # sac vide : Alice pose sa main, Bruno a abandonné
        cell = next(post)
        play('p1', f't-{cell[0]}{cell[1]}', cell, '????', '?', bag_open=False)
    return plays, drawn, hand

PLAYS, DRAWN, LEFT = full_plan()
print('pioches', DRAWN, 'mains finales', LEFT, 'coups', Counter(p for p, *_ in PLAYS))
NEED = {p: [cid for q, cid, *_ in PLAYS if q == p and cid != 'q-p2'] for p in ('p1', 'p2')}
N_FILLERS = 4 + DRAWN['p2'] - len(NEED['p2'])            # cartes que Bruno garde en main quand il abandonne
assert 4 + DRAWN['p1'] == len(NEED['p1']), 'Alice doit finir avec la main vide'
assert N_FILLERS == LEFT['p2'] >= 1
rng = random.Random(SEED + 1)
for i in range(N_FILLERS):
    land(f'x{i + 1}', [rng.choice('RBJNF' if i % 2 else 'RBJNV') for _ in SIDES])

# ================================================================ plateau (repère 1165 × 672, cartes 100 × 100)
BOARD_W, BOARD_H, CARD = 1165, 672, 100
SMALL = 0.8                               # cartes en main, dans le sac et devant les joueurs
TX, TY = 15, 15
zones = [
    dict(id='table', kind='area', layout='cells', match='parts', label=T('Table', 'Table'),
         rect=[TX, TY, 20 + COLS * CARD, 42 + ROWS * CARD]),
    dict(id='reserve', kind='group', label=T('Réserve', 'Supply'), rect=[750, 15, 400, 150]),
    dict(id='bag', kind='deck', group='reserve', label=T('Sac', 'Bag'), rect=[760, 41, 130, 114]),
    dict(id='markers', kind='row', group='reserve', label=T('Marqueurs de berger', 'Shepherd markers'), rect=[900, 41, 240, 114],
         slots=True, places={'count': 4, 'size': [44, 44], 'shape': 'circle'}, gap=12),
]
DOM_Y = {'p1': 180, 'p2': 365}
for pid, nm in (('p1', 'Alice'), ('p2', 'Bruno')):
    y = DOM_Y[pid]
    zones += [
        dict(id=f'dom-{pid}', kind='group', owner=pid, label=T((f"Domaine d'{nm}" if nm[0] in 'AEIOUÉ' else f'Domaine de {nm}'), f"{nm}'s area"), rect=[750, y, 400, 170]),
        dict(id=f'secret-{pid}', kind='slot', secret=True, owner=pid, group=f'dom-{pid}', label=T('Couleur', 'Color'), rect=[760, y + 26, 110, 134]),
        dict(id=f'hand-{pid}', kind='hand', secret=True, owner=pid, group=f'dom-{pid}', layout='fan', label=T('Main', 'Hand'), rect=[880, y + 26, 260, 134]),
    ]
zones += [
    dict(id='score', kind='info', label=T('Score', 'Score'), rect=[750, 550, 400, 107],
         text=T('Le plus grand enclos fermé\nde sa couleur : 1 point par mouton.', 'Largest closed field\nof their color: 1 point per sheep.')),
    dict(id='showcase', kind='area', layout='free', hidden=True, rect=[TX, TY, 20 + COLS * CARD, 42 + ROWS * CARD]),   # vitrine du matériel (devant)
]

# ================================================================ composants
components, comp_ids = [], set()
def comp(**c):
    assert c['id'] not in comp_ids, c['id']
    comp_ids.add(c['id']); c.setdefault('image', None); components.append(c); return c['id']
PLAYERS = [{'id': 'p1', 'name': T('Alice', 'Alice'), 'color': '#8e5bd6'},
           {'id': 'p2', 'name': T('Bruno', 'Bruno'), 'color': '#2a9d8f'}]
for cid in TILES:
    c = dict(id=cid, kind='tile', design=design(cid))
    if TILES[cid]['kind'] == 'shepherd': c['back'] = '?'
    comp(**c)
MARKERS = ['R', 'B', 'J', 'N']
for i, m in enumerate(MARKERS):
    comp(id=f'm-{m.lower()}', kind='token', size=[44, 44], color=SHEEP[m][0], value='🧑‍🌾', label=SHEEP[m][2])

# ================================================================ état et étapes (même mécanique d'écriture que les autres générateurs)
steps, state, prev = [], {}, None

def put(cid, zone, **kw):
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
def beat(fr, en, do=None, hl=None, end=None, seq=None, callouts=None, arrows=None, camera=None, zt=None):
    return dict(at=(fr, en), do=do, hl=hl, end=do is not None if end is None else end, seq=seq,
                callouts=callouts, arrows=arrows, camera=camera, zt=zt)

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
    if zt: s['zoneText'] = {'score': T(*zt)}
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
        if callable(b['hl']): b = dict(b, hl=b['hl']())       # mise en valeur calculée au moment du temps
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
            if b['seq']: e['sequence'] = resolve_seq(b['seq']() if callable(b['seq']) else b['seq'], d)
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

# ================================================================ la partie, coup par coup
table = Table()
hands = {'p1': [], 'p2': []}
bag = []
next_play = iter(PLAYS)
fillers = [f'x{i + 1}' for i in range(N_FILLERS)]

def layout_hand(p):
    for i, cid in enumerate(hands[p]): put(cid, f'hand-{p}', index=i, faceUp=(p == 'p1'), scale=SMALL)
def layout_bag():
    for cid in bag: put(cid, 'bag', faceUp=False, scale=SMALL)    # sans index : une carte tirée ne décale pas les autres
def draw(p, k):
    """Pioche dans le sac : la carte tirée est la prochaine que ce joueur posera (le sac est mélangé)."""
    got = []
    for _ in range(k):
        want = [c for c in NEED[p] if c not in hands[p] and c not in table.top.values() and c not in table.under.values()]
        cid = want[0] if want else fillers.pop(0)
        bag.remove(cid); hands[p].append(cid); got.append(cid)
    layout_hand(p); layout_bag()
    return got
def cell_of(cid):
    return next(c for c, x in list(table.top.items()) + list(table.under.items()) if x == cid)
def Q(cid, *sides): return [f'{cid}:{s}' for s in sides]
def region_targets(r):
    """Quarts d'une région (une carte d'une seule pièce est ciblée en entier)."""
    out = []
    for c, s in r['nodes']:
        cid = table.top[c]
        t = cid if TILES[cid]['kind'] != 'land' else f'{cid}:{s}'
        if t not in out: out.append(t)
    return out

last = {}
def play(p, cid, draws=True):
    """Pose la carte prévue par le plan (vérifiée par Table.place), puis pioche autant que de cartes touchées."""
    q, pc, cell, cover, k = next(next_play)
    assert (q, pc) == (p, cid), ('plan', (q, pc), (p, cid))
    n = table.place(cid, cell, cover)
    assert k == (n if draws else 0)
    if cid in hands[p]: hands[p].remove(cid)
    put(cid, 'table', cell=list(cell), **({'cover': True} if cover else {}))
    layout_hand(p)
    last.update(p=p, cid=cid, n=n)
    return n
def P(p, cid):
    return lambda: play(p, cid)
def D(p, k=None):
    return lambda: draw(p, last['n'] if k is None else k)

# ================================================================ état de départ : vitrine du matériel
SHOW = ['t-22', 't-31', 't-42', 't-32', 'vil', 'wolf', 'hunter', 'q-p1', 'q-p2']
bag[:] = [c for c in TILES if c not in SHOW and c not in ('q-p1', 'q-p2', 'vil')]
for i, m in enumerate(MARKERS): put(f'm-{m.lower()}', 'markers', index=i)
layout_bag()
def show(cid, x, y, scale=1, faceUp=True):
    put(cid, 'showcase', x=x, y=y, scale=scale, **({} if faceUp else {'faceUp': False}))
# Repère de la vitrine : 720 × 642 (la table, recouverte).
show('t-22', 70, 170, 2.6); show('t-31', 390, 170, 2.6)

# ================================================================ components
step('components-tile', 'components',
     "Le jeu se joue avec des cartes carrées. Leurs deux diagonales découpent chaque carte en quatre quarts, un par côté. "
     "Chaque quart est du pré, de la forêt ou du village, mais jamais forêt et village sur la même carte.",
     "The game is played with square tiles. Their two diagonals cut each tile into four quarters, one per side. "
     "Each quarter is meadow, forest or village, but never forest and village on the same tile.",
     title=('Les cartes terrain', 'Landscape tiles'), refs=['s1#p2', 's1#p3', 's1#p6'], hl=['t-22', 't-31'], full=True,
     beats=[beat("Leurs deux diagonales", "Their two diagonals", hl=Q('t-22', 'n', 'e', 's', 'w')),
            beat("Chaque quart est", "Each quarter is", hl=Q('t-22', 's', 'w') + Q('t-31', 'n'),
                 callouts=[CO('t-22:s', 'Pré', 'Meadow', 'bottom'), CO('t-22:w', 'Forêt', 'Forest', 'left'),
                           CO('t-31:n', 'Village', 'Village', 'top')])])

def sheep_show():
    bag.append('t-31'); layout_bag()
    show('t-22', 30, 470, 1.4); show('t-42', 240, 190, 2.4)
step('components-sheep', 'components',
     "Chaque quart de pré porte un mouton. Il y a quatre couleurs de moutons, chacune avec son motif. "
     "Rouge à pois, bleu à rayures, jaune à carreaux, et noir en zigzag.",
     "Each meadow quarter holds one sheep. Sheep come in four colors, each with its own pattern. "
     "Red with spots, blue with stripes, yellow with checks, and black with zigzags.",
     title=('Les moutons', 'Sheep'), refs=['s1#p2', 's1#p3'], hl=['t-22:s'],
     beats=[beat("Il y a quatre couleurs", "Sheep come in four colors", do=sheep_show, end=False, hl=['t-42']),
            beat("Rouge à pois", "Red with spots", hl=Q('t-42', 'w', 'e', 's', 'n'),
                 callouts=[CO('t-42:w', 'Rouge · pois', 'Red · spots', 'left'), CO('t-42:e', 'Bleu · rayures', 'Blue · stripes', 'right'),
                           CO('t-42:s', 'Jaune · carreaux', 'Yellow · checks', 'bottom'), CO('t-42:n', 'Noir · zigzag', 'Black · zigzags', 'top')])])

def fence_show():
    show('t-42', 30, 40, 1.2); show('t-22', 100, 300, 2.2); show('t-32', 400, 300, 2.2)
fence_show()
step('components-fences', 'components',
     "Les diagonales sont des clôtures entre deux quarts. Au bord d'une forêt, ce n'est qu'une lisière. "
     "Parfois, une clôture manque. Les deux quarts forment alors un seul pré, et leurs moutons ont toujours la même couleur.",
     "The diagonals are fences between two quarters. At the edge of a forest, it is just the tree line. "
     "Sometimes a fence is missing. The two quarters then form a single meadow, and their sheep always share the same color.",
     title=('Clôtures', 'Fences'), refs=['s1#p3'], hl=Q('t-22', 's', 'e'), callouts=[CO('t-22:e', 'Clôture', 'Fence', 'top')],
     beats=[
            beat("Au bord d'une forêt", "At the edge of a forest", hl=Q('t-22', 'w', 's'),
                 callouts=[CO('t-22:w', 'Lisière', 'Tree line', 'top')]),
            beat("Parfois, une clôture manque", "Sometimes a fence is missing", hl=Q('t-32', 'n', 'e'),
                 callouts=[CO('t-32:n', 'Un seul pré, deux moutons', 'One meadow, two sheep', 'top')])])

def special_show():
    bag.extend(['t-42', 't-22', 't-32']); layout_bag()
    show('vil', 60, 90, 1.6); show('wolf', 280, 90, 1.6); show('hunter', 500, 90, 1.6)
    show('q-p1', 170, 370, 1.6, faceUp=False); show('q-p2', 390, 370, 1.6)
step('components-special', 'components',
     "Quelques cartes sont spéciales. La place du village, avec sa fontaine, commence le paysage. "
     "Le loup et le chasseur sont des cartes de forêt, il y en a quatre de chaque. "
     "Enfin, chaque carte point d'interrogation cache au dos un berger et quatre moutons d'une même couleur.",
     "A few tiles are special. The village square, with its fountain, starts the landscape. "
     "The wolf and the hunter are forest tiles, four of each. "
     "Finally, each question mark tile hides a shepherd and four sheep of one color on its back.",
     title=('Cartes spéciales', 'Special tiles'), refs=['s1#p2', 's1#p4'], hl=['bag'],
     beats=[beat("Quelques cartes sont spéciales", "A few tiles are special", do=special_show, seq=[['t-*'], ['vil', 'wolf', 'hunter', 'q-*']],
                 hl=['bag'], end=True),
            beat("La place du village", "The village square", hl=['vil']),
            beat("Le loup et le chasseur", "The wolf and the hunter", hl=['wolf', 'hunter']),
            beat("Enfin, chaque carte", "Finally, each question mark", hl=['q-p1', 'q-p2'],
                 callouts=[CO('q-p1', 'Face « ? »', '“?” side', 'bottom'), CO('q-p2', 'Dos : berger', 'Back: shepherd', 'bottom')])])

def to_bag():
    for c in ('wolf', 'hunter'): bag.append(c)
    layout_bag()
step('components-blocks', 'components',
     "Autour de la table, toutes les cartes de paysage vont dans le sac, avec les loups et les chasseurs. "
     "Les quatre marqueurs de berger attendent à côté. "
     "Chaque joueur aura devant lui sa couleur secrète et sa main de cartes.",
     "Around the table, all the landscape tiles go into the bag, along with the wolves and hunters. "
     "The four shepherd markers wait next to it. "
     "Each player will have their secret color and their hand of tiles in front of them.",
     title=('Sur la table', 'On the table'), refs=['s1#p2', 's1#p3'], hl=['bag'],
     beats=[beat("Autour de la table", "Around the table", do=to_bag, hl=['bag', 'wolf', 'hunter']),
            beat("Les quatre marqueurs", "The four shepherd markers", hl=['markers']),
            beat("Chaque joueur aura", "Each player will have", hl=['dom-p1', 'dom-p2'])])

# ================================================================ setup
step('setup-village', 'setup',
     "On pose d'abord la place du village au centre de la table. Tout le paysage va pousser autour d'elle.",
     "First, the village square goes in the middle of the table. The whole landscape will grow around it.",
     refs=['s1#p2'], hl=['table'],
     beats=[beat("On pose d'abord", "First, the village", do=lambda: (put('vil', 'table', cell=list(VIL)), table.top.__setitem__(VIL, 'vil')),
                 hl=['vil', 'table'])])

def deal_colors():
    put('q-p1', 'secret-p1', faceUp=False, scale=SMALL); put('q-p2', 'secret-p2', faceUp=False, scale=SMALL)
step('setup-color', 'setup',
     "Chaque joueur reçoit au hasard une carte point d'interrogation et la pose devant lui sans montrer son dos. "
     "Lui seul connaît sa couleur. Ici, Alice est rouge et Bruno est bleu.",
     "Each player gets a random question mark tile and places it in front of them, without showing its back. "
     "No one else knows that color. Here, Alice is red and Bruno is blue.",
     refs=['s1#p2', 's2#p1'], hl=['q-p1', 'q-p2'],
     beats=[beat("Chaque joueur reçoit", "Each player gets", do=deal_colors, hl=['secret-p1', 'secret-p2'], seq=[['q-p1'], ['q-p2']]),
            beat("Lui seul connaît", "No one else knows", hl=['secret-p1', 'secret-p2'],
                 callouts=[CO('q-p1', 'Alice : rouge, en secret', 'Alice: red, secretly', 'left'),
                           CO('q-p2', 'Bruno : bleu, en secret', 'Bruno: blue, secretly', 'left')])])

step('setup-hand', 'setup',
     "Puis chacun pioche quatre cartes dans le sac et les garde en main, cachées des autres. "
     "Dans cet exemple, on voit la main d'Alice, mais celle de Bruno reste cachée.",
     "Then everyone draws four tiles from the bag and keeps them in hand, hidden from the others. "
     "In this example, Alice's hand is shown, while Bruno's stays hidden.",
     refs=['s1#p3'], hl=['bag'],
     beats=[beat("Puis chacun pioche", "Then everyone draws", do=do_all(lambda: draw('p1', 4), lambda: draw('p2', 4)),
                 hl=['bag', 'hand-p1', 'hand-p2'], seq=[['@hand-p1'], ['@hand-p2']]),
            beat("Dans cet exemple", "In this example", hl=['hand-p1'])])
assert hands['p1'] == NEED['p1'][:4] and hands['p2'] == NEED['p2'][:4]

# ================================================================ turn
step('turn-first', 'turn',
     "Alice commence. Sa première carte doit toucher la place du village par un côté village, elle la pose donc juste au-dessus de la fontaine. "
     "Cette carte n'en touche qu'une autre, alors Alice en pioche une dans le sac.",
     "Alice starts. Her first tile must touch the village square with a village side, so she places it just above the fountain. "
     "It touches only one tile, so she draws one from the bag.",
     section='lay', title=('Première carte', 'First tile'), refs=['s1#p3', 's2#p1'], hl=['hand-p1', 'vil'],
     beats=[beat("Alice commence", "Alice starts", do=P('p1', 't-32'), hl=['t-32:s', 'vil']),
            beat("Cette carte n", "It touches only", do=D('p1'), hl=['bag', 'hand-p1'])])

step('turn-pass', 'turn',
     "Et si Alice n'avait eu aucun côté village dans sa main ? Elle aurait passé son tour, sans piocher.",
     "And what if Alice had no village side in her hand? She would have passed her turn, without drawing.",
     section='lay', title=('Pas de côté village', 'No village side'), refs=['s1#p3'], hl=['hand-p1', 'vil'])

step('turn-match', 'turn',
     "Au tour de Bruno. Les côtés qui se touchent doivent avoir le même dessin, pré contre pré de la même couleur, forêt contre forêt, village contre village. "
     "Bruno pose donc sa carte pour que son pré rouge touche le pré rouge d'Alice. Chacun peut poser des prés de toutes les couleurs. Puis il pioche une carte.",
     "Bruno's turn. Touching sides must show the same picture, meadow against meadow of the same color, forest against forest, village against village. "
     "So Bruno places his tile so that its red meadow touches Alice's red meadow. Anyone may lay meadows of any color. Then he draws a tile.",
     section='lay', title=('Les dessins correspondent', 'Matching sides'), refs=['s1#p3', 's2#p1'], hl=['hand-p2', 't-32'],
     beats=[beat("Bruno pose donc", "So Bruno places", do=P('p2', 't-42'), hl=['t-32:e', 't-42:w']),
            beat("Chacun peut poser", "Anyone may lay", hl=['t-42']),
            beat("Puis il pioche", "Then he draws", do=D('p2'), hl=['bag', 'hand-p2'])])
assert TILES['t-32']['q']['e'] == TILES['t-42']['q']['w'] == 'R'

step('turn-multi', 'turn',
     "Alice glisse sa carte dans le coin, entre la fontaine et la carte de Bruno. "
     "Village contre village, jaune contre jaune, tout correspond. "
     "Sa carte touche deux cartes, elle en pioche donc deux. "
     "C'est la multipioche, on pioche autant de cartes que la carte posée en touche, d'une à quatre.",
     "Alice slips her tile into the corner, between the fountain and Bruno's tile. "
     "Village against village, yellow against yellow, everything matches. "
     "Her tile touches two tiles, so she draws two. "
     "That's the multi-draw, players draw as many tiles as the placed tile touches, from one to four.",
     section='multi', title=('Multipioche', 'Multi-draw'), refs=['s1#p3', 's2#p1'], hl=['hand-p1'],
     beats=[beat("Alice glisse", "Alice slips", do=P('p1', 't-43'), hl=['t-43']),
            beat("Village contre village", "Village against village", hl=['t-43:w', 'vil', 't-43:n', 't-42:s']),
            beat("Sa carte touche", "Her tile touches", do=D('p1'), hl=['t-43', 'vil', 't-42', 'bag', 'hand-p1'],
                 callouts=[CO('t-43', '2 cartes touchées : 2 cartes piochées', '2 tiles touched: draw 2', 'bottom')])])
assert last['n'] == 2

SKIP = [('p2', 't-22'), ('p1', 't-52'), ('p2', 't-34'), ('p1', 't-21'), ('p2', 't-23')]
moves = []
def later():
    for p, c in SKIP:
        play(p, c); moves.extend([[c], draw(p, last['n'])])
step('turn-later', 'turn',
     "Les tours s'enchaînent ainsi, voici les cinq suivants. Chacun à son tour pose une carte, puis pioche.",
     "Turns go on like this. Here are the next five. Each player in turn places a tile, then draws.",
     section='multi', title=('Tour après tour', 'Turn after turn'), refs=['s1#p3'], hl=['table'],
     beats=[beat("Chacun à son tour", "Each player in turn", do=later, hl=['table', 'bag'],
                 seq=lambda: moves)])

# ---- enclos
red_open = table.region_at((3, 2), 'n')
assert red_open['code'] == 'R' and not red_open['closed'] and red_open['sheep'] == 3
step('turn-open', 'turn',
     "Voici le pré rouge au-dessus de la fontaine. Il a déjà trois moutons, mais son côté du haut donne sur un espace vide. "
     "Tant qu'un pré touche une place vide, il n'est pas fermé.",
     "Here is the red meadow above the fountain. It already has three sheep, but its top side faces an empty space. "
     "As long as a meadow touches an empty space, it is not closed.",
     section='fields', title=('Un pré ouvert', 'An open meadow'), refs=['s1#p3'], hl=region_targets(red_open),
     callouts=[CO('t-32:n', 'Ouvert : espace vide', 'Open: empty space', 'top', [60, -50])])

def close_red(): play('p1', 't-31')
step('turn-close', 'turn',
     "Alice pose une carte au-dessus, qui prolonge ce pré jusqu'à un autre mouton rouge. "
     "Le pré est maintenant entouré de tous côtés par des clôtures et du village, c'est un enclos fermé. "
     "Sa carte touche deux cartes, elle en pioche deux.",
     "Alice places a tile above it, which extends this meadow to another red sheep. "
     "The meadow is now surrounded on all sides by fences and village, so it is a closed field. "
     "Her tile touches two tiles, so she draws two.",
     section='fields', title=('Un enclos fermé', 'A closed field'), refs=['s1#p3'], hl=['hand-p1', 't-21:e'] + region_targets(red_open),
     beats=[beat("Alice pose une carte", "Alice places a tile", do=close_red, hl=['t-31']),
            beat("Le pré est maintenant", "The meadow is now", hl=lambda: region_targets(table.region_at((3, 2), 'n'))),
            beat("Sa carte touche", "Her tile touches", do=D('p1'), hl=lambda: ['bag', 'hand-p1', 't-31'] + region_targets(table.region_at((3, 2), 'n')))])
red = table.region_at((3, 2), 'n')
assert red['closed'] and red['sheep'] == 6 and not red['forests'] and last['n'] == 2

step('turn-count', 'turn',
     "Les prés se raccordent toujours couleur contre couleur, donc un enclos n'a qu'une couleur de moutons. "
     "Celui-ci compte six moutons rouges. C'est une belle affaire pour Alice, qui est rouge.",
     "Meadows always connect color to color, so a field holds only one color of sheep. "
     "This one has six red sheep. That's great news for Alice, who is red.",
     section='fields', title=('Compter les moutons', 'Counting sheep'), refs=['s1#p5', 's2#p2'], hl=region_targets(red),
     beats=[beat("Celui-ci compte", "This one has", hl=region_targets(red),
                 callouts=[CO('t-31:w', '6 moutons rouges', '6 red sheep', 'top', [0, -30])]),
            beat("C'est une belle affaire", "That's great news", hl=['q-p1'])])

def blue_and_forest():
    b = table.region_at((2, 3), 'n')
    return region_targets(b) + [t for r in table.regions() if r['root'] in b['forests'] for t in region_targets(r)]
def close_blue():
    play('p2', 't-13'); draw('p2', last['n'])
step('turn-forest', 'turn',
     "Au tour de Bruno. Il pose une carte de forêt qui ferme un pré bleu, puis il pioche une carte. "
     "Un enclos peut être bordé de forêt, il reste fermé. "
     "Celui-ci compte quatre moutons bleus. Mais gare aux loups qui vivent dans les forêts.",
     "Bruno's turn. He places a forest tile that closes a blue meadow, then he draws a tile. "
     "A field may border a forest, it is still closed. "
     "This one has four blue sheep. But beware of the wolves living in the forests.",
     section='fields', title=('Bordé de forêt', 'Bordering a forest'), refs=['s1#p4', 's2#p2'], hl=['hand-p2'],
     beats=[beat("Il pose une carte de forêt", "He places a forest tile", do=close_blue, hl=['t-13', 'hand-p2'],
                 seq=[['t-13'], ['@hand-p2']]),
            beat("Un enclos peut être", "A field may border", hl=lambda: blue_and_forest()),
            beat("Celui-ci compte", "This one has", hl=lambda: region_targets(table.region_at((2, 3), 'n')),
                 callouts=[CO('t-23:w', '4 moutons bleus', '4 blue sheep', 'top', [0, -30])])])
blue = table.region_at((2, 3), 'n')
assert blue['code'] == 'B' and blue['closed'] and blue['sheep'] == 4 and blue['forests'] and not blue['threat']
assert table.score('R') == 6 and table.score('B') == 4

# ================================================================ special
step('special-wolf', 'special',
     "Place aux loups. C'est au tour d'Alice. Elle ne sait pas qui est bleu, mais cet enclos bleu n'est pas à elle. "
     "Elle crie « Loup ! » et pose son loup contre la forêt qui borde l'enclos. Le loup touche deux cartes, elle en pioche deux.",
     "Now for the wolves. It's Alice's turn. She doesn't know who is blue, but this blue field isn't hers. "
     "She shouts “Wolf!” and places her wolf against the forest bordering the field. The wolf touches two tiles, so she draws two.",
     section='wolf', title=('Loup !', 'Wolf!'), refs=['s1#p4', 's2#p2'], hl=['hand-p1', 'wolf', 't-23:w', 't-13:e'],
     beats=[beat("Elle crie", "She shouts", do=P('p1', 'wolf'), hl=['wolf', 't-22:w', 't-13:n']),
            beat("Le loup touche", "The wolf touches", do=D('p1'), hl=['wolf', 'bag', 'hand-p1'])])
assert last['n'] == 2
forest = next(r for r in table.regions() if r['code'] == 'F' and 'wolf' in r['cards'])
assert forest['wolf'] and {'t-22', 't-13'} <= forest['cards']

step('special-forest', 'special',
     "Une forêt, ce sont tous les morceaux de forêt qui se touchent, d'une carte à l'autre. "
     "Le loup rôde donc dans toute cette forêt.",
     "A forest is all the forest pieces that touch each other, from one tile to the next. "
     "So the wolf prowls through this whole forest.",
     section='wolf', title=('Une forêt', 'A forest'), refs=['s1#p4'], hl=region_targets(forest))

blue = table.region_at((2, 3), 'n')
assert blue['threat'] and table.score('B') < 4 and table.score('R') == 6
step('special-threat', 'special',
     "Le loup menace tous les enclos qui bordent sa forêt. Tant qu'il est là, l'enclos bleu de Bruno ne vaut plus rien. "
     "L'enclos rouge d'Alice ne touche aucune forêt, il ne risque rien.",
     "The wolf threatens every field that borders its forest. As long as it is there, Bruno's blue field is worth nothing. "
     "Alice's red field touches no forest, so it is safe.",
     section='wolf', title=('Enclos menacé', 'Threatened field'), refs=['s1#p4', 's2#p2'],
     hl=['wolf'] + H(*region_targets(blue), style='danger'),
     callouts=[CO('t-23:w', 'Menacé : 0 point', 'Threatened: 0 points', 'bottom', [0, 30])],
     beats=[beat("L'enclos rouge d'Alice", "Alice's red field", hl=region_targets(red),
                 callouts=[CO('t-31:w', 'À l\'abri', 'Safe', 'top', [0, -30])])])

step('special-hunter', 'special',
     "Bruno réplique aussitôt, même si ce n'est pas son tour. Il crie « Chasseur ! » et pose son chasseur sur le loup. "
     "Le loup est chassé, et l'enclos bleu est de nouveau à l'abri. Le chasseur touche deux cartes, Bruno en pioche deux.",
     "Bruno strikes back right away, even though it's not his turn. He shouts “Hunter!” and places his hunter on top of the wolf. "
     "The wolf is gone, so the blue field is safe again. The hunter touches two tiles, so Bruno draws two.",
     section='hunter', title=('Chasseur !', 'Hunter!'), refs=['s1#p4', 's2#p2'], hl=['hand-p2', 'wolf'],
     beats=[beat("Il crie", "He shouts", do=P('p2', 'hunter'), hl=['hunter', 'wolf']),
            beat("Le loup est chassé", "The wolf is gone", hl=lambda: ['hunter'] + region_targets(table.region_at((2, 3), 'n'))),
            beat("Le chasseur touche", "The hunter touches", do=D('p2'), hl=['hunter', 'bag', 'hand-p2'])])
blue = table.region_at((2, 3), 'n')
assert not blue['threat'] and table.score('B') == 4 and last['n'] == 2

step('special-guard', 'special',
     "Un chasseur peut aussi garder une forêt où il n'y a pas de loup. Alice pose le sien contre la forêt de droite, puis pioche une carte. "
     "Désormais, aucun loup ne pourra entrer dans cette forêt.",
     "A hunter can also guard a forest with no wolf in it. Alice places hers against the forest on the right, then draws a tile. "
     "From now on, no wolf can enter this forest.",
     section='hunter', title=('Garder une forêt', 'Guarding a forest'), refs=['s1#p4', 's2#p2'], hl=['hand-p1'],
     beats=[beat("Alice pose le sien", "Alice places hers", do=do_all(P('p1', 'hunter2'), D('p1')), hl=['hunter2', 't-52:n', 'hand-p1'],
                 seq=[['hunter2'], ['@hand-p1']]),
            beat("Désormais", "From now on", hl=lambda: region_targets(next(r for r in table.regions() if r['code'] == 'F' and 'hunter2' in r['cards'])))])
guard = next(r for r in table.regions() if r['code'] == 'F' and 'hunter2' in r['cards'])
assert guard['hunter'] and not guard['wolf'] and last['n'] == 1
try:
    table.legal('wolf', (6, 1)); raise SystemExit('un loup ne devrait pas pouvoir entrer dans la forêt gardée')
except AssertionError:
    pass

step('special-anytime', 'special',
     "Loups et chasseurs se jouent à tout moment, même pendant le tour d'un autre joueur. "
     "On annonce à voix haute ce qu'on pose, et combien, par exemple « un loup et un chasseur ». "
     "Puis on pioche autant de cartes que les cartes posées en touchent.",
     "Wolves and hunters can be played at any time, even during another player's turn. "
     "Players announce out loud what they play, and how many, for example “one wolf and one hunter”. "
     "Then they draw as many tiles as the placed tiles touch.",
     section='hunter', title=('À tout moment', 'At any time'), refs=['s1#p5', 's2#p2'], hl=['hunter', 'hunter2'])

def reveal(): put('q-p2', 'secret-p2', scale=SMALL)
def lay_shepherd():
    play('p2', 'q-p2'); draw('p2', last['n'])
step('special-reveal', 'special',
     "Au tour de Bruno, qui décide de dévoiler sa couleur. Il retourne sa carte point d'interrogation, côté berger. "
     "Il la pose comme une carte normale, contre un pré bleu, puis il pioche une carte.",
     "Bruno's turn, and he decides to reveal his color. He flips his question mark tile to the shepherd side. "
     "He places it like any other tile, against a blue meadow, then draws a tile.",
     section='reveal', title=('Dévoiler sa couleur', 'Revealing a color'), refs=['s1#p4', 's2#p2'], hl=['q-p2'],
     beats=[beat("Il retourne", "He flips", do=reveal, hl=['q-p2']),
            beat("Il la pose", "He places it", do=lay_shepherd, hl=['q-p2', 't-52:e', 'bag', 'hand-p2'],
                 seq=[['q-p2'], ['@hand-p2']])])
assert last['n'] == 1

def bonus_play():
    play('p2', 't-53')
step('special-reveal-bonus', 'special',
     "En récompense, Bruno joue tout de suite une carte de plus. Elle touche deux cartes, il en pioche deux. "
     "Enfin, il prend le marqueur de berger bleu, pour que tout le monde se souvienne de la couleur de Bruno.",
     "As a reward, Bruno immediately plays one more tile. It touches two tiles, so he draws two. "
     "Finally, he takes the blue shepherd marker, so everyone remembers his color.",
     section='reveal', title=('Un coup de plus', 'One more play'), refs=['s1#p4', 's2#p2'], hl=['hand-p2'],
     beats=[beat("En récompense", "As a reward", do=bonus_play, hl=['t-53', 't-52', 't-43']),
            beat("Elle touche deux", "It touches two", do=D('p2'), hl=['bag', 'hand-p2']),
            beat("Enfin, il prend", "Finally, he takes", do=lambda: put('m-b', 'secret-p2'), hl=['m-b', 'markers', 'secret-p2', 't-53'])])
assert last['n'] == 2

# ================================================================ end
end_moves = []
def end_pre():
    for p, cell in END_PRE:
        c = f't-{cell[0]}{cell[1]}'
        play(p, c); end_moves.extend([[c], draw(p, last['n'])])
step('end-empty', 'end',
     "Plus tard dans la partie, le sac finit par se vider. On ne pioche plus, mais on continue à poser ses cartes.",
     "Later in the game, the bag runs out. Nobody draws anymore, but players keep placing their tiles.",
     title=('Le sac est vide', 'The bag is empty'), refs=['s1#p5'], hl=['bag', 'table'],
     beats=[beat("Plus tard dans la partie", "Later in the game", do=end_pre, hl=['bag', 'table'],
                 seq=lambda: end_moves)])
assert not bag, bag

SCORE0 = ("Bonus : 1er à finir +6, 2e +3, 3e +1", "Bonus: 1st to finish +6, 2nd +3, 3rd +1")
step('end-quit', 'end',
     "On peut abandonner quand on pense ne plus pouvoir améliorer sa situation, ni gêner celle des autres. "
     "Bruno abandonne et ne pose plus rien, il est le premier à finir. Ça lui rapporte six points de bonus. "
     "Le deuxième à finir en gagne trois, le troisième un seul.",
     "A player may give up when they think they can no longer improve their position or hinder anyone else's. "
     "Bruno gives up and lays no more tiles, so he is the first to finish. That earns him a six-point bonus. "
     "The second to finish gets three, the third just one.",
     title=('Abandonner', 'Giving up'), refs=['s1#p5', 's2#p2'], hl=['dom-p2'],
     zt=(SCORE0[0] + "\nBruno : +6", SCORE0[1] + "\nBruno: +6"),
     beats=[beat("Ça lui rapporte", "That earns him", hl=['score'])])

post = [c for q, c, cell, cov, k in PLAYS if q == 'p1' and cell in END_POST]
assert sorted(post) == sorted(hands['p1'])
def alice_out():
    for c in post: play('p1', c, draws=False)
step('end-last', 'end',
     "Alice, elle, continue à jouer. Elle pose ses dernières cartes, une par tour, sans piocher. "
     "Une fois sa main vide, elle finit deuxième et gagne trois points de bonus. "
     "La partie s'arrête quand chacun a fini, en abandonnant ou en posant sa dernière carte.",
     "Alice, however, keeps playing. She places her last tiles, one per turn, without drawing. "
     "Once her hand is empty, she finishes second and earns a three-point bonus. "
     "The game ends once everyone has finished, by giving up or laying their last tile.",
     title=('Les dernières cartes', 'The last tiles'), refs=['s1#p5'], hl=['hand-p1'],
     beats=[beat("Elle pose ses dernières", "She places her last", do=alice_out, hl=['hand-p1', 'table'], seq=[[c] for c in post]),
            beat("Une fois sa main vide", "Once her hand is empty", hl=['hand-p1', 'score'])],
     zt=(SCORE0[0] + "\nBruno : +6\nAlice : +3", SCORE0[1] + "\nBruno: +6\nAlice: +3"))
assert not hands['p1'] and len(table.top) + len(table.under) == len(PLAYS) + 1

# Décompte final
red_final, blue_final = table.enclosures('R'), table.enclosures('B')
assert table.score('R') == 6 and table.score('B') == 4, (table.score('R'), table.score('B'))
assert red_final[0]['nodes'] == red['nodes']
step('end-count-alice', 'end',
     "La partie est finie, chacun dévoile sa couleur. On marque un point par mouton dans son plus grand enclos fermé de sa couleur, "
     "s'il n'est menacé par aucun loup. Alice compte six moutons rouges, plus trois points de bonus, soit neuf points.",
     "The game is over, and everyone reveals their color. Each player scores one point per sheep in their largest closed field of their color, "
     "if no wolf threatens it. Alice has six red sheep, plus a three-point bonus, for nine points.",
     title=('Décompte', 'Scoring'), refs=['s1#p5', 's2#p2'], hl=['q-p1'],
     beats=[beat("La partie est finie", "The game is over", do=lambda: put('q-p1', 'secret-p1', scale=SMALL), hl=['q-p1', 'm-b']),
            beat("Alice compte", "Alice has", hl=region_targets(red_final[0]) + ['q-p1'],
                 callouts=[CO('t-31:w', '6 moutons rouges + 3 de bonus = 9', '6 red sheep + 3 bonus = 9', 'top', [0, -30])])])

step('end-count-bruno', 'end',
     "Bruno compte quatre moutons bleus. Le loup est recouvert par le chasseur, donc l'enclos de Bruno compte. "
     "Avec six points de bonus, Bruno a dix points et gagne la partie, grâce à son abandon au bon moment.",
     "Bruno has four blue sheep. The wolf is covered by the hunter, so his field counts. "
     "With his six-point bonus, Bruno has ten points and wins the game, thanks to giving up at the right time.",
     title=('Le vainqueur', 'The winner'), refs=['s1#p5', 's2#p2'], hl=region_targets(blue_final[0]) + ['m-b'],
     zt=("Alice : 6 moutons + 3 de bonus = 9\nBruno : 4 moutons + 6 de bonus = 10 🏆",
         "Alice: 6 sheep + 3 bonus = 9\nBruno: 4 sheep + 6 bonus = 10 🏆"),
     beats=[beat("Le loup est recouvert", "The wolf is covered", hl=region_targets(blue_final[0]) + ['hunter']),
            beat("Avec six points", "With his six-point", hl=['score', 'm-b'] + region_targets(blue_final[0]))])
assert 4 + 6 > 6 + 3

# Égalité : les autres enclos départagent.
other = [r for r in blue_final[1:] if not r['threat']]
assert other, 'il faut un second enclos bleu pour montrer le départage'
small, big = other[0], blue_final[0]
assert small['sheep'] == 2 and big['sheep'] == 4
SMALL_T, BIG_T = region_targets(small), region_targets(big)
step('end-tie', 'end',
     "Bruno a aussi un petit enclos bleu de deux moutons, à droite de la fontaine. "
     "Seul son plus grand enclos compte, ce petit enclos ne rapporte aucun point. "
     "Les autres enclos servent seulement à départager les joueurs en cas d'égalité.",
     "Bruno also has a small blue field with two sheep, to the right of the fountain. "
     "Only his largest field counts, so this small one scores no points. "
     "Other fields are only used to break a tie between players.",
     title=('Égalité', 'Ties'), refs=['s1#p5'], hl=SMALL_T,
     callouts=[CO(SMALL_T[-1], '2 moutons : ne compte pas', '2 sheep: does not count', 'top', [0, -30])],
     beats=[beat("Seul son plus grand", "Only his largest", hl=BIG_T,
                 callouts=[CO('t-13:e', '4 moutons : compte', '4 sheep: counts', 'bottom', [0, 30])]),
            beat("Les autres enclos", "Other fields", hl=SMALL_T,
                 callouts=[CO(SMALL_T[-1], 'Départage en cas d\'égalité', 'Tie-breaker', 'top', [0, -30])])])
FINAL = copy.deepcopy(state)

# ================================================================ goal (montré sur le paysage final, placé en tête)
n_before = len(steps)
step('goal-intro', 'goal',
     "Dans La Guerre des Moutons, chaque joueur est un berger. À tour de rôle, les joueurs posent des cartes pour dessiner un paysage de prés, de forêts et de villages.",
     "In Wooly Bully, each player is a shepherd. Taking turns, players lay tiles to build a landscape of meadows, forests and villages.",
     full=True, hl=['table'])
step('goal-win', 'goal',
     "Chaque joueur cherche à enfermer le plus de moutons de sa couleur dans un même enclos. Ici, l'enclos rouge d'Alice compte six moutons. "
     "Mais chaque couleur reste secrète, et des loups rôdent dans les forêts.",
     "Each player's goal is to fence in as many sheep of their color as possible in a single field. Here, Alice's red field holds six sheep. "
     "But each color stays secret, and wolves prowl the forests.",
     hl=region_targets(red_final[0]),
     callouts=[CO('t-31:w', '6 moutons rouges', '6 red sheep', 'top', [0, -30])],
     beats=[beat("Mais chaque couleur", "But each color", hl=['q-p1', 'm-b', 'hunter'])])
goal = steps[n_before:]
del steps[n_before:]
steps[:0] = goal

# ================================================================ écriture
for s in steps:   # les mises en valeur différées (hl=lambda) ont été remplacées
    for b in s.get('beats', []):
        assert all(isinstance(h['target'], str) for h in b.get('highlight', [])), (s['id'], b['at'])
sc = {
    '$schema': '../../schema/scenario.schema.json', 'schemaVersion': '0.1',
    'game': {
        'slug': 'la-guerre-des-moutons', 'title': T('La Guerre des Moutons', 'Wooly Bully'),
        'tagline': T('Chaque berger pose ses cartes pour enfermer le plus de moutons de sa couleur… loin des loups !',
                     'Each shepherd lays tiles to fence in the most sheep of their color… far from the wolves!'),
        'languages': ['fr', 'en'], 'players': [2, 4], 'durationMin': 30, 'age': 7, 'year': 2002,
        'publisher': 'Asmodée', 'designers': ['Philippe des Pallières'],
        'sources': [
            {'id': 's1', 'label': 'Règle officielle Asmodée (2002)',
             'url': 'https://cdn.1j1ju.com/medias/2f/58/25-la-guerre-des-moutons-regle.pdf', 'accessed': '2026-12-04'},
            {'id': 's2', 'label': 'Wooly Bully Rulebook (English edition, with FAQ)',
             'url': 'https://cdn.1j1ju.com/medias/16/a7/06-wooly-bully-rulebook.pdf', 'accessed': '2026-12-06'},
            {'id': 's3', 'label': 'Fiche 1jour-1jeu',
             'url': 'https://en.1jour-1jeu.com/table-game/2002-la-guerre-des-moutons', 'accessed': '2026-12-04'}]},
    'terrains': TERRAINS,
    'board': {'width': BOARD_W, 'height': BOARD_H, 'cardSize': [CARD, CARD], 'tokenSize': 40},
    'players': PLAYERS, 'zones': zones, 'components': components,
    'chapters': [
        {'id': 'goal', 'title': T('But du jeu', 'Goal')},
        {'id': 'components', 'title': T('Matériel', 'Components')},
        {'id': 'setup', 'title': T('Mise en place', 'Setup')},
        {'id': 'turn', 'title': T('Tour de jeu', 'Playing a turn'), 'sections': [
            {'id': 'lay', 'title': T('Poser une carte', 'Laying a tile')},
            {'id': 'multi', 'title': T('Piocher', 'Drawing')},
            {'id': 'fields', 'title': T('Les enclos', 'Fields')}]},
        {'id': 'special', 'title': T('Cas particuliers', 'Special cases'), 'sections': [
            {'id': 'wolf', 'title': T('Le loup', 'The wolf')},
            {'id': 'hunter', 'title': T('Le chasseur', 'The hunter')},
            {'id': 'reveal', 'title': T('Dévoiler sa couleur', 'Revealing a color')}]},
        {'id': 'end', 'title': T('Fin de partie', 'End of the game')}],
    'steps': steps,
}
with open(OUT, 'w') as fh:
    json.dump(sc, fh, ensure_ascii=False, indent=1); fh.write('\n')
print(len(steps), 'étapes', dict(Counter(s['chapter'] for s in steps)),
      '| cartes posées', len(table.top), '| sac', len([c for c in TILES if c.startswith(('t-', 'x'))]),
      '| main de Bruno à la fin', len(hands['p2']), '| score R/B', table.score('R'), table.score('B'))
