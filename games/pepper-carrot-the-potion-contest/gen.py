#!/usr/bin/env python3
"""Génère games/pepper-carrot-the-potion-contest/scenario.json et rejoue la partie d'exemple en vérifiant les règles.

On modifie ce script, jamais scenario.json (il serait écrasé). Lancer : python3 games/pepper-carrot-the-potion-contest/gen.py
"""
import json, copy, os, re

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'scenario.json')
def T(fr, en): return {'fr': fr, 'en': en}

# ================================================================ mécanique (règles)
SIDES = 'nesw'
OPP = {'n': 's', 's': 'n', 'e': 'w', 'w': 'e'}
DIR = {'n': (0, -1), 's': (0, 1), 'e': (1, 0), 'w': (-1, 0)}

# Ingrédients : lettre → (nom, couleur, symbole, connecteurs de la tuile non tournée). Coude = 2 bords voisins, T = 3 bords.
ING = {
    'M': (T('Champignons', 'Mushrooms'), '#d8453b', '🍄', 'ne'),
    'F': (T('Fiole de cristaux', 'Crystal vial'), '#c23b9b', '💎', 'ne'),
    'P': (T('Potion verte', 'Green potion'), '#3f9a45', '🧪', 'ne'),
    'O': (T('Œil', 'Eye'), '#25a7a4', '👁️', 'new'),
    'C': (T("Corne d'ogre", 'Ogre horn'), '#3567c8', '📯', 'new'),
    'A': (T('Ailes de vampire nain', 'Dwarf vampire wings'), '#a9c23a', '🦇', 'new'),
}
# Nom dans une phrase : « sa potion », « her potion ».
NOUN = {'M': ('son champignon', 'her mushrooms'), 'F': ('sa fiole', 'her vial'), 'P': ('sa potion', 'her potion'),
        'O': ('son œil', 'her eye'), 'C': ('sa corne', 'her horn'), 'A': ('ses ailes', 'her wings')}

def links(ing, rot):
    """Côtés affichés qui portent un connecteur, pour une tuile tournée de rot degrés (sens horaire)."""
    k = (rot // 90) % 4
    return {SIDES[(SIDES.index(s) + k) % 4] for s in ING[ing][3]}

def own_side(shown, rot):
    """Côté de la tuile non tournée qui se retrouve affiché sur `shown` (cible '<tuile>:<côté>')."""
    k = (rot // 90) % 4
    return SIDES[(SIDES.index(shown) - k) % 4]

def ing_of(tid): return tid.split('-')[1][0].upper()

class Grid:
    """Plateau personnel : case (col, ligne) → [id de tuile, rotation cumulée]."""
    def __init__(self, cells, cols, rows):
        self.c = {tuple(map(int, k.split(','))): [v[0], v[2]] for k, v in cells.items()}
        for (k, v) in cells.items(): assert ing_of(v[0]) == v[1], (k, v)
        self.cols, self.rows = cols, rows
    def copy(self):
        g = copy.copy(self); g.c = {k: list(v) for k, v in self.c.items()}; return g
    def at(self, tid): return next(p for p, v in self.c.items() if v[0] == tid)
    def connected(self, a, b):
        for s, (dx, dy) in DIR.items():
            if (a[0] + dx, a[1] + dy) == b:
                ta, tb = self.c[a], self.c[b]
                return s in links(ing_of(ta[0]), ta[1]) and OPP[s] in links(ing_of(tb[0]), tb[1])
        return False
    def paths(self, recipe):
        """Chemins (listes de cases) qui réalisent la recette, dans un sens ou dans l'autre, sans fausse connexion."""
        res = []
        for seq in {tuple(recipe), tuple(reversed(recipe))}:
            def ext(path):
                if len(path) == len(seq):
                    for i in range(len(path)):
                        for j in range(i + 2, len(path)):
                            if self.connected(path[i], path[j]): return
                    res.append(list(path)); return
                last = path[-1]
                for dx, dy in DIR.values():
                    n = (last[0] + dx, last[1] + dy)
                    if n in self.c and n not in path and ing_of(self.c[n][0]) == seq[len(path)] and self.connected(last, n):
                        ext(path + [n])
            for p, v in self.c.items():
                if ing_of(v[0]) == seq[0]: ext([p])
        return res
    def done(self, recipes): return [k for k, r in recipes.items() if self.paths(r)]
    # Ordres
    def rotate(self, tid, d): self.c[self.at(tid)][1] += d
    def trade(self, t1, t2):
        a, b = self.at(t1), self.at(t2)
        assert abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1, 'Échanger : deux tuiles voisines'
        self.c[a], self.c[b] = self.c[b], self.c[a]
    def push_row(self, r, d=1):
        old = {c: self.c[(c, r)] for c in range(self.cols)}
        for c in range(self.cols): self.c[((c + d) % self.cols, r)] = old[c]

def path_links(g, path):
    """Connecteurs qui se touchent le long du chemin (cibles '<tuile>:<côté>')."""
    out = []
    for a, b in zip(path, path[1:]):
        s = next(s for s, (dx, dy) in DIR.items() if (a[0] + dx, a[1] + dy) == b)
        ta, tb = g.c[a], g.c[b]
        out += [f'{ta[0]}:{own_side(s, ta[1])}', f'{tb[0]}:{own_side(OPP[s], tb[1])}']
    return out

# Recettes (rangées du plateau principal, tirées au hasard à la mise en place)
R1 = {1: list('MFOP'), 2: list('OPMF'), 3: list('FOPM')}           # niveau 1 : 4 / 4 / 4
R2 = {1: list('CMFO'), 2: list('POCMF'), 3: list('FPOCMP')}         # niveau 2 : 4 / 5 / 6

# ================================================================ partie d'exemple (grilles trouvées par recherche, vérifiées plus bas)
ALICE0 = {"0,0": ["a-o2", "O", 90], "1,0": ["a-p3", "P", 0], "2,0": ["a-f1", "F", 0], "3,0": ["a-p2", "P", 270],
          "0,1": ["a-o3", "O", 270], "1,1": ["a-f2", "F", 0], "2,1": ["a-p1", "P", 90], "3,1": ["a-m2", "M", 0],
          "0,2": ["a-m1", "M", 270], "1,2": ["a-o1", "O", 0], "2,2": ["a-m3", "M", 0], "3,2": ["a-f3", "F", 90]}
BRUNO0 = {"0,0": ["b-m2", "M", 0], "1,0": ["b-f3", "F", 180], "2,0": ["b-m1", "M", 180], "3,0": ["b-p2", "P", 270],
          "0,1": ["b-o1", "O", 90], "1,1": ["b-f2", "F", 180], "2,1": ["b-p1", "P", 90], "3,1": ["b-o3", "O", 180],
          "0,2": ["b-p3", "P", 180], "1,2": ["b-m3", "M", 0], "2,2": ["b-f1", "F", 90], "3,2": ["b-o2", "O", 180]}
# Quelques tours plus tard
ALICE_END = {"0,0": ["a-f1", "F", 270], "1,0": ["a-f2", "F", 180], "2,0": ["a-f3", "F", 180], "3,0": ["a-m1", "M", 180],
             "0,1": ["a-o1", "O", 90], "1,1": ["a-p2", "P", 180], "2,1": ["a-m3", "M", 270], "3,1": ["a-o2", "O", 0],
             "0,2": ["a-p1", "P", 90], "1,2": ["a-o3", "O", 0], "2,2": ["a-m2", "M", 270], "3,2": ["a-p3", "P", 0]}
BRUNO_END = {"0,0": ["b-m2", "M", 270], "1,0": ["b-p3", "P", 0], "2,0": ["b-p2", "P", 180], "3,0": ["b-f1", "F", 270],
             "0,1": ["b-o1", "O", 180], "1,1": ["b-o3", "O", 270], "2,1": ["b-f2", "F", 270], "3,1": ["b-o2", "O", 270],
             "0,2": ["b-f3", "F", 0], "1,2": ["b-m1", "M", 90], "2,2": ["b-m3", "M", 90], "3,2": ["b-p1", "P", 180]}
# Niveau 2 (cas particuliers)
ALICE_L2 = {"0,0": ["a-o1", "O", 270], "1,0": ["a-c1", "C", 270], "2,0": ["a-f1", "F", 180], "3,0": ["a-p3", "P", 90], "4,0": ["a-p2", "P", 180],
            "0,1": ["a-m1", "M", 270], "1,1": ["a-p1", "P", 270], "2,1": ["a-c2", "C", 180], "3,1": ["a-m2", "M", 180], "4,1": ["a-f2", "F", 0],
            "0,2": ["a-c3", "C", 0], "1,2": ["a-o2", "O", 90], "2,2": ["a-m3", "M", 90], "3,2": ["a-o3", "O", 180], "4,2": ["a-f3", "F", 0]}
BRUNO_L2 = {"0,0": ["b-p1", "P", 90], "1,0": ["b-c2", "C", 180], "2,0": ["b-m3", "M", 0], "3,0": ["b-o2", "O", 90], "4,0": ["b-p3", "P", 270],
            "0,1": ["b-o1", "O", 180], "1,1": ["b-p2", "P", 0], "2,1": ["b-f2", "F", 90], "3,1": ["b-c1", "C", 90], "4,1": ["b-o3", "O", 270],
            "0,2": ["b-m2", "M", 0], "1,2": ["b-c3", "C", 90], "2,2": ["b-m1", "M", 180], "3,2": ["b-f3", "F", 270], "4,2": ["b-f1", "F", 180]}

# Cartes ordre : 5 Pivoter, 4 Échanger, 4 Pousser
ORDER = {'r': (T('Pivoter', 'Rotate'), '⟳', '#c7dc7a'), 't': (T('Échanger', 'Trade'), '⇄', '#f0d25a'), 'p': (T('Pousser', 'Push'), '⇉', '#b9b3e6')}
ORDERS = [f'o-r{i}' for i in range(1, 6)] + [f'o-t{i}' for i in range(1, 5)] + [f'o-p{i}' for i in range(1, 5)]
assert len(ORDERS) == 13

# ================================================================ plateau
BOARD_W, BOARD_H = 1145, 680
# Tuile = empreinte imprimée sur le plateau personnel. Les empreintes et leur espacement sont mesurés sur l'image
# du plateau (images/mesures.json, écrit par scripts/art-tools.py slots) : le quadrillage reprend le même espacement.
TILE, RTILE, CARD, PCARD, TOK = 61, 44, [64, 92], [44, 62], 30
MAT_MEASURES = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'images', 'mesures.json')))
_m = MAT_MEASURES['plateau-perso-1.webp']
GRID_GAP = round(sum(_m['pitch']) / 2 * TILE / (sum(_m['size']) / 2) - TILE)
PITCH = TILE + GRID_GAP
# Vitrines (zone cat) : composées pour un plateau de 1050 de large, recentrées.
DX = (BOARD_W - 1050) // 2
NAMES = {'p1': 'Alice', 'p2': 'Bruno'}
PLAYERS = [{'id': 'p1', 'name': T('Alice', 'Alice'), 'color': '#d64545'}, {'id': 'p2', 'name': T('Bruno', 'Bruno'), 'color': '#3b6fd1'}]
PL = {'p1': 'a', 'p2': 'b'}
# Bord gauche de la première case du quadrillage d'un plateau personnel (à droite du portrait de la sorcière).
GRID_X = 485

zones = []
def Z(id, kind, rect, label=None, **kw):
    z = {'id': id, 'kind': kind, 'rect': rect}
    if label: z['label'] = label
    z.update(kw); zones.append(z); return z

Z('main', 'group', [15, 15, 350, 330], T('Plateau principal', 'Main board'))
for i in range(3):
    Z(f'rec{i+1}', 'row', [25, 45 + i * 95, 330, 86], T(f'Recette {i+1}', f'Recipe {i+1}'), group='main', slots=True, gap=6)
Z('orders', 'group', [15, 360, 350, 310], T('Actions', 'Orders'))
Z('q-next', 'row', [25, 390, 156, 130], T('Tours suivants', 'Next turns'), group='orders', slots=True,
  places={'count': 2, 'size': CARD})
Z('q-cur', 'row', [196, 390, 104, 130], T('Action du tour', 'Current order'), group='orders', slots=True,
  places={'count': 1, 'size': CARD})
Z('deck', 'deck', [25, 532, 110, 130], T('Pioche', 'Draw pile'), group='orders')
Z('discard', 'discard', [150, 532, 110, 130], T('Défausse', 'Discard'), group='orders')
Z('tok-supply', 'area', [275, 532, 80, 130], T('Jetons', 'Tokens'), group='orders', layout='free')
for k, p in enumerate(PLAYERS):
    y0 = 15 + k * 330
    pid = p['id']
    nm = NAMES[pid]
    Z(f'mat-{pid}', 'group', [380, y0, 750, 300], T(f"Plateau d'{nm}" if nm[0] in 'AEIOU' else f"Plateau de {nm}", f"{nm}'s mat"), owner=pid)
    # Quadrillage décalé vers la droite : la place à gauche reçoit le portrait de la sorcière du plateau imprimé (images).
    Z(f'grid-{pid}', 'area', [GRID_X - 10, y0 + 30, 6 * PITCH - GRID_GAP + 20, 3 * PITCH - GRID_GAP + 20], layout='cells', group=f'mat-{pid}',
      gap=GRID_GAP, grid={'cols': 6, 'rows': 3, 'size': [TILE, TILE]})
    Z(f'tok-{pid}', 'slot', [990, y0 + 30, 56, 150], T('Jetons', 'Tokens'), group=f'mat-{pid}', layout='column', slots=True, gap=12, labelAlign='middle',
      places={'count': 3, 'size': [TOK, TOK], 'shape': 'circle'})
    Z(f'perso-{pid}', 'slot', [1060, y0 + 30, 62, 250], T('Perso', 'Personal'), group=f'mat-{pid}', layout='column', slots=True, labelAlign='middle',
      places={'count': 3, 'size': PCARD})
    # Tuiles face cachée avant la mise en place (dans les colonnes inutilisées au niveau 1)
    Z(f'pile-{pid}', 'pile', [GRID_X + 4 * PITCH, y0 + 40 + PITCH, PITCH + TILE, TILE + 4], hidden=True)
Z('pile-rec', 'pile', [262, 140, 70, 86], hidden=True)
Z('cat', 'area', [0, 0, BOARD_W, BOARD_H], hidden=True, layout='free')   # vitrine plein plateau (déclarée en dernier)
ZONE = {z['id']: z for z in zones}

# ================================================================ composants
terrains = [{'id': 'bois', 'label': T('Bois', 'Wood'), 'color': '#8a6239', 'pattern': 'none', 'fence': False}]
for L, (name, col, icon, _) in ING.items():
    terrains.append({'id': f'ing-{L.lower()}', 'label': name, 'color': col, 'pattern': 'none', 'fence': False})

components = []
def C(c): c.setdefault('image', None); components.append(c); return c

def tile_design(L):
    name, col, icon, base = ING[L]
    return {'split': 'none', 'fill': {'terrain': 'bois'}, 'hub': {'color': col, 'icon': icon}, 'links': list(base)}
def recipe_design(L):
    return {'split': 'none', 'fill': {'terrain': f'ing-{L.lower()}', 'icon': ING[L][2]}}

for pid, pre in PL.items():
    for L in 'MFOPC':
        for i in range(1, 4):
            C({'id': f'{pre}-{L.lower()}{i}', 'kind': 'tile', 'size': [TILE, TILE], 'owner': pid, 'back': '✦', 'design': tile_design(L)})
for L in 'MFOPC':
    for i in range(1, 4):
        C({'id': f'r-{L.lower()}{i}', 'kind': 'tile', 'size': [RTILE, RTILE], 'back': '✦', 'design': recipe_design(L)})

def order_fields(k, small=False):
    name, icon, col = ORDER[k]
    return [{'id': 'icon', 'x': 0.08, 'y': 0.06, 'w': 0.84, 'h': 0.52, 'fill': col, 'color': '#1d1d1d', 'text': icon, 'size': 0.36, 'bold': True},
            {'id': 'name', 'x': 0, 'y': 0.64, 'w': 1, 'h': 0.24, 'text': name, 'size': 0.15 if small else 0.14, 'bold': True}]
for oid in ORDERS:
    C({'id': oid, 'kind': 'card', 'size': CARD, 'back': '⚗', 'fields': order_fields(oid[2])})
for pid, pre in PL.items():
    for k in 'rtp':
        C({'id': f'po-{pre}-{k}', 'kind': 'card', 'size': PCARD, 'owner': pid, 'back': '✦', 'fields': order_fields(k, True)})
for pid, pre in PL.items():
    for n in (1, 2, 3):
        C({'id': f't-{pre}{n}', 'kind': 'token', 'size': [TOK, TOK], 'owner': pid, 'value': str(n)})

# Vitrine
C({'id': 'cat-bg', 'kind': 'tile', 'size': [BOARD_W, BOARD_H], 'fields': [{'id': 'bg', 'x': 0, 'y': 0, 'w': 1, 'h': 1, 'fill': '#1f2433'}]})
def label_tile(id, text, w=170, h=30, size=0.5, color='#f3ead2', fill='#1f2433', bold=True):
    return C({'id': id, 'kind': 'tile', 'size': [w, h], 'fields': [{'id': 'txt', 'x': 0, 'y': 0, 'w': 1, 'h': 1, 'fill': fill, 'color': color, 'text': text, 'size': size, 'bold': bold}]})
label_tile('cat-h-rec', T('Tuile recette', 'Recipe tile'), w=200)
label_tile('cat-h-pl', T('Tuile du joueur', "Player's tile"), w=200)
for L in 'MFOPCA':
    C({'id': f'cat-r-{L.lower()}', 'kind': 'tile', 'size': [RTILE, RTILE], 'design': recipe_design(L)})
    C({'id': f'cat-t-{L.lower()}', 'kind': 'tile', 'size': [TILE, TILE], 'design': tile_design(L)})
    label_tile(f'cat-n-{L.lower()}', ING[L][0], w=165, h=30, size=0.5)
for k in 'rtp':
    C({'id': f'cat-o-{k}', 'kind': 'card', 'size': CARD, 'fields': order_fields(k)})
# Exemples de liaison (vitrine) : deux paires, puis deux carrés de quatre tuiles (fausse connexion)
for id, L in [('lk-a1', 'M'), ('lk-a2', 'O'), ('lk-b1', 'M'), ('lk-b2', 'F')]:
    C({'id': id, 'kind': 'tile', 'size': [TILE, TILE], 'design': tile_design(L)})
for side in 'xy':
    for L in 'MFOP':
        C({'id': f'fc{side}-{L.lower()}', 'kind': 'tile', 'size': [TILE, TILE], 'design': tile_design(L)})
for side in 'xy':
    for i, L in enumerate('MFOP'):
        C({'id': f'fcr{side}-{L.lower()}', 'kind': 'tile', 'size': [RTILE, RTILE], 'design': recipe_design(L)})
COMP = {c['id']: c for c in components}

# ================================================================ placements
def cellp(pid, c, r, rot, face=True):
    p = {'zone': f'grid-{pid}', 'cell': [c, r], 'rotate': rot}
    if not face: p['faceUp'] = False
    return p
def grid_state(g, pid, face=True):
    return {v[0]: cellp(pid, c, r, v[1], face) for (c, r), v in g.c.items()}
def recipes_state(R, face=True):
    st, used = {}, {}
    for row, rec in R.items():
        for i, L in enumerate(rec):
            used[L] = used.get(L, 0) + 1
            st[f'r-{L.lower()}{used[L]}'] = {'zone': f'rec{row}', 'index': i, **({} if face else {'faceUp': False})}
    return st
def queue_state(cur, nxt1, nxt2, deck, discard):
    st = {cur: {'zone': 'q-cur', 'index': 0}, nxt1: {'zone': 'q-next', 'index': 1}, nxt2: {'zone': 'q-next', 'index': 0}}
    # Pioche : le dessus de la pioche est le dernier de la pile (dessiné au-dessus).
    for i, o in enumerate(reversed(deck)): st[o] = {'zone': 'deck', 'index': i, 'faceUp': False}
    for i, o in enumerate(discard): st[o] = {'zone': 'discard', 'index': i}
    assert len(st) == 13 and set(st) == set(ORDERS), 'les treize ordres sont toujours quelque part'
    return st
TOK_XY = {('a', n): (8, 26 + (n - 1) * 34) for n in (1, 2, 3)}
TOK_XY.update({('b', n): (42, 26 + (n - 1) * 34) for n in (1, 2, 3)})
def supply(pre, n):
    x, y = TOK_XY[(pre, n)]
    return {'zone': 'tok-supply', 'x': x, 'y': y}
def won(pre, n): return {'zone': f"tok-{'p1' if pre == 'a' else 'p2'}", 'index': n - 1}
def tokens_state(a_won=(), b_won=()):
    st = {}
    for pre, w in (('a', a_won), ('b', b_won)):
        for n in (1, 2, 3): st[f't-{pre}{n}'] = won(pre, n) if n in w else supply(pre, n)
    return st

# ================================================================ étapes
steps = []
cur = {}
def diff(before, after):
    d = {}
    for k, v in after.items():
        if before.get(k) != v: d[k] = copy.deepcopy(v)
    for k in before:
        if k not in after: d[k] = None
    return d

def dedupe(hl, state):
    """Pas deux contours au même endroit : une pièce dont la zone est déjà allumée ne l'est pas en plus."""
    keys = [h['target'] if isinstance(h, dict) else h for h in hl]
    zones_lit = {k for k in keys if k in ZONE}
    return [h for h, k in zip(hl, keys) if not (k in state and state[k].get('zone') in zones_lit)]


def step(id, chapter, fr, en, refs=None, section=None, title=None, state=None, now=None, beats=(), hl=(), camera=None,
         callouts=(), arrows=(), sequence=None):
    """now : changements du temps 0 ; beats : [(phrase fr, phrase en, changements, mises en valeur, end, sequence)]."""
    global cur
    s = {'id': id, 'chapter': chapter}
    if section: s['section'] = section
    if title: s['title'] = title
    s['narration'] = T(fr, en)
    before = cur
    if state is not None:
        cur = copy.deepcopy(state); s['state'] = copy.deepcopy(state)
    if now:
        cur = {**cur, **copy.deepcopy(now)}; cur = {k: v for k, v in cur.items() if v is not None}
    if state is None:
        d = diff(before, cur)
        if d: s['delta'] = d
    if sequence: s['sequence'] = sequence
    if hl: s['highlight'] = [h if isinstance(h, dict) else {'target': h} for h in hl]
    if camera: s['camera'] = camera
    if callouts: s['callouts'] = list(callouts)
    if arrows: s['arrows'] = list(arrows)
    bs = []
    for b in beats:
        bfr, ben, ch, bhl = b[:4]
        end = b[4] if len(b) > 4 else True
        seq = b[5] if len(b) > 5 else None
        bco = b[6] if len(b) > 6 else None
        assert bfr in fr and ben in en, (id, bfr, ben)
        prev = cur
        if ch:
            cur = {**cur, **copy.deepcopy(ch)}; cur = {k: v for k, v in cur.items() if v is not None}
        # Geste en fin de phrase : on allume d'abord, au début de la même phrase, ce qui va bouger, son origine et sa
        # destination, pour que l'œil soit au bon endroit quand la pièce part (sinon tout s'allume après coup).
        moved = [k for k in diff(prev, cur)]
        lead = bs[-1] if bs else None
        if end and ch and moved and fr.index(bfr) > 0 and en.index(ben) > 0 and not (lead and lead['at'] == T(bfr, ben) and not lead.get('end')):
            zones_of = lambda k: [z for z in {(prev.get(k) or {}).get('zone'), (cur.get(k) or {}).get('zone')} if z]
            changed_zone = [k for k in moved if (prev.get(k) or {}).get('zone') != (cur.get(k) or {}).get('zone')]
            # La pièce allumée suffit à montrer d'où elle part : on n'allume pas en plus sa zone de départ
            # (deux contours au même endroit), seulement sa destination.
            lit = [k for k in (moved if len(moved) <= 4 else []) if k in prev]
            origins = {prev[k]['zone'] for k in lit if prev[k].get('zone')}
            dests = [cur[k]['zone'] for k in changed_zone if k in cur]
            pre = [h for h in (bhl or []) if (h['target'] if isinstance(h, dict) else h) not in origins - set(dests)]
            pre += lit
            pre += dests if lit else [z for k in changed_zone for z in zones_of(k)]
            seen = []
            for h in pre:
                key = h['target'] if isinstance(h, dict) else h
                if key not in [x['target'] if isinstance(x, dict) else x for x in seen]: seen.append(h)
            pre_hl = [h if isinstance(h, dict) else {'target': h} for h in seen]
            # Le geste précédent finit sa phrase là où celle-ci commence : même instant. La voix passe déjà à cette
            # phrase-ci, donc ses mises en valeur remplacent celles du geste précédent (qui se voit en bougeant).
            def sent_end(text, i):
                m = re.compile(r'[.!?…]["»”]?\s+').search(text, i)
                return m.end() if m else len(text)
            if lead and lead.get('end') and all(sent_end(tx, tx.index(lead['at'][l])) == tx.index(x) for tx, x, l in ((fr, bfr, 'fr'), (en, ben, 'en'))):
                # Le geste qui se termine a été annoncé au début de sa propre phrase : rien de lui ne reste allumé.
                lead['highlight'] = dedupe(pre_hl, prev)
                lead.pop('callouts', None)
            else:
                bs.append({'at': T(bfr, ben), 'highlight': dedupe(pre_hl, prev)})
        bb = {'at': T(bfr, ben)}
        if end and ch: bb['end'] = True
        # Où suivre ce geste : la zone d'arrivée d'une pièce qui change de zone, la pièce elle-même si elle bouge sur place.
        bb['_dest'] = list(dict.fromkeys((cur[k]['zone'] if (prev.get(k) or {}).get('zone') != cur[k].get('zone') else k)
                                         for k in moved if k in cur))
        d = diff(prev, cur)
        if d: bb['delta'] = d
        if seq: bb['sequence'] = seq
        if bhl is not None: bb['highlight'] = dedupe([h if isinstance(h, dict) else {'target': h} for h in bhl], cur)
        if bco: bb['callouts'] = bco
        bs.append(bb)
    for bb in bs: bb.pop('_dest', None)
    if bs: s['beats'] = bs
    if chapter != 'goal': s['sourceRefs'] = refs or ['s1#p2']
    assert len(fr) < 320 and len(en) < 320, (id, len(fr), len(en))
    assert ':' not in fr.replace('://', '') and ':' not in en, (id, 'deux-points dans la narration')
    steps.append(s)
    return s

def CO(target, fr, en, position='bottom', offset=None):
    c = {'target': target, 'text': T(fr, en), 'position': position}
    if offset: c['offset'] = offset
    return c

def rotation_word(d):
    return ('vers la droite', 'clockwise') if d > 0 else ('vers la gauche', 'counterclockwise')

# ---------------------------------------------------------------- vérification de la partie d'exemple
A0, B0 = Grid(ALICE0, 4, 3), Grid(BRUNO0, 4, 3)
assert not A0.done(R1) and not B0.done(R1), 'aucune recette au départ'
# Tour 1 : Pivoter
A_ROT, B_ROT = ('a-p3', 90), ('b-m3', -90)
A1, B1 = A0.copy(), B0.copy(); A1.rotate(*A_ROT); B1.rotate(*B_ROT)
assert not A1.done(R1) and not B1.done(R1)
# Tour 2 : Échanger
A_TRADE, B_TRADE = ('a-f3', 'a-m2'), ('b-m3', 'b-f1')
A2, B2 = A1.copy(), B1.copy(); A2.trade(*A_TRADE); B2.trade(*B_TRADE)
assert not A2.done(R1), 'Alice ne réalise rien au tour 2'
assert B2.done(R1) == [2], B2.done(R1)
B_PATH = B2.paths(R1[2])[0]
assert [ing_of(B2.c[p][0]) for p in B_PATH] in (R1[2], R1[2][::-1])
assert {A_ROT[0]} and B_ROT[0] in [B2.c[p][0] for p in B_PATH] and all(t in [B2.c[p][0] for p in B_PATH] for t in B_TRADE)
# Tour 3 : Pousser (Alice, rangée du milieu vers la droite) ; Bruno passe
A_PUSH_ROW = 1
A3 = A2.copy(); A3.push_row(A_PUSH_ROW, 1)
assert A3.done(R1) == [1], A3.done(R1)
A_PATH = A3.paths(R1[1])[0]
A_PATH_IDS = [A3.c[p][0] for p in A_PATH]
if [ing_of(t) for t in A_PATH_IDS] != R1[1][::-1]: A_PATH = A_PATH[::-1]; A_PATH_IDS = A_PATH_IDS[::-1]
assert [ing_of(t) for t in A_PATH_IDS] == R1[1][::-1], 'narration : potion, œil, fiole, champignon'
assert A_ROT[0] in A_PATH_IDS and A_TRADE[0] in A_PATH_IDS
A_WRAP = A2.c[(3, A_PUSH_ROW)][0]          # tuile qui sort au bout et revient de l'autre côté
assert A_WRAP in A_PATH_IDS
# Aucune autre recette pour Bruno au tour 3 (il passe)
assert B2.done(R1) == [2]

# Fin : quelques tours plus tard
AE, BE = Grid(ALICE_END, 4, 3), Grid(BRUNO_END, 4, 3)
assert 2 not in AE.done(R1) and 3 not in BE.done(R1)
AE_ROT, BE_ROT = ('a-p2', -90), ('b-m2', 90)
AE1, BE1 = AE.copy(), BE.copy(); AE1.rotate(*AE_ROT); BE1.rotate(*BE_ROT)
assert 2 in AE1.done(R1) and 3 not in BE1.done(R1)
AE_PATH = AE1.paths(R1[2])[0]
assert AE_ROT[0] in [AE1.c[p][0] for p in AE_PATH]

# Niveau 2
AL2, BL2 = Grid(ALICE_L2, 5, 3), Grid(BRUNO_L2, 5, 3)
assert not AL2.done(R2) and not BL2.done(R2)
for p in AL2.c:
    for d in (90, -90):
        g = AL2.copy(); g.rotate(g.c[p][0], d); assert not g.done(R2), 'Pivoter ne suffit pas à Alice'
L2_ROW = 1
AL2b = AL2.copy(); AL2b.push_row(L2_ROW, 1)
assert AL2b.done(R2) == [1]
L2_PATH = AL2b.paths(R2[1])[0]
L2_WRAP = AL2.c[(4, L2_ROW)][0]
assert L2_WRAP in [AL2b.c[p][0] for p in L2_PATH]
BL2_ROT = ('b-p1', 90)
BL2b = BL2.copy(); BL2b.rotate(*BL2_ROT); assert not BL2b.done(R2)
# Recettes : trois tuiles de chaque ingrédient
for R, ings in ((R1, 'MFOP'), (R2, 'MFOPC')):
    allr = [x for r in R.values() for x in r]
    assert all(allr.count(L) == 3 for L in ings) and len(allr) == 3 * len(ings)

# Fausse connexion (vitrine) : M F / P O en carré, chemin M-F-O-P
FC = {'M': (0, 0, 90), 'F': (1, 0, 180), 'O': (1, 1, 0)}
FCX = Grid({f'{c},{r}': [f'fcx-{L.lower()}', L, rot] for L, (c, r, rot) in {**FC, 'P': (0, 1, 0)}.items()}, 2, 2)
FCY = Grid({f'{c},{r}': [f'fcy-{L.lower()}', L, rot] for L, (c, r, rot) in {**FC, 'P': (0, 1, 90)}.items()}, 2, 2)
assert not FCX.paths(R1[1]) and FCX.connected((0, 0), (0, 1)), 'à gauche : le champignon touche aussi la potion'
assert FCY.paths(R1[1]), 'à droite : la recette est réalisée'

# ---------------------------------------------------------------- textes communs
REFS_TURN = ['s1#p5']
QUEUE0 = dict(cur='o-r1', nxt1='o-t1', nxt2='o-p1',
              deck=['o-r2', 'o-t2', 'o-p2', 'o-r3', 'o-t3', 'o-p3', 'o-r4', 'o-t4', 'o-p4', 'o-r5'], discard=[])

def play_state(A, B, queue, a_won=(), b_won=(), R=R1):
    st = {}
    st.update(grid_state(A, 'p1')); st.update(grid_state(B, 'p2'))
    st.update(recipes_state(R)); st.update(queue_state(**queue)); st.update(tokens_state(a_won, b_won))
    return st

START = play_state(A0, B0, QUEUE0)

# ================================================================ chapitre goal
step('goal-contest', 'goal',
     "Chaque joueur incarne une jeune sorcière au concours de potions de Komona. Sur son plateau, il déplace ses ingrédients pour reproduire les trois recettes du plateau principal.",
     "Each player is a young witch at the Komona potion contest. On their own mat, they move their ingredients around to recreate the three recipes on the main board.",
     title=T('Le concours', 'The contest'),
     state=START, hl=['main', 'grid-p1'])
step('goal-win', 'goal',
     "On joue de un à quatre joueurs, tous en même temps, et chacun applique la même action. Le premier à réaliser ses trois recettes remporte le concours.",
     "One to four players play at the same time, and everyone carries out the same order. The first witch to complete her three recipes wins the contest.",
     title=T('Gagner', 'Winning'),
     hl=['q-cur', 'tok-p1', 'tok-p2'])

# ================================================================ chapitre components
step('comp-mainboard', 'components',
     "Le plateau principal montre trois recettes, une par rangée, numérotées de un à trois. Chaque recette est une suite d'ingrédients.",
     "The main board shows three recipes, one per row, numbered one to three. Each recipe is a sequence of ingredients.",
     title=T('Plateau principal', 'Main board'),
     refs=['s1#p8'], hl=['rec1', 'rec2', 'rec3'], camera=['main'])

# Vitrine des ingrédients : six colonnes
CAT_X = [BOARD_W / 6 * (k + 0.5) for k in range(6)]
cat_on = {'cat-bg': {'zone': 'cat', 'x': 0, 'y': 0},
          'cat-h-rec': {'zone': 'cat', 'x': 425 + DX, 'y': 70}, 'cat-h-pl': {'zone': 'cat', 'x': 425 + DX, 'y': 250}}
for k, L in enumerate('MFOPCA'):
    x = CAT_X[k]
    cat_on[f'cat-r-{L.lower()}'] = {'zone': 'cat', 'x': round(x - RTILE), 'y': 115, 'scale': 2}
    cat_on[f'cat-t-{L.lower()}'] = {'zone': 'cat', 'x': round(x - TILE * 0.8), 'y': 295, 'scale': 1.6}
    cat_on[f'cat-n-{L.lower()}'] = {'zone': 'cat', 'x': round(x - 82), 'y': 430}
step('comp-ingredients', 'components',
     "Chaque ingrédient a sa couleur et son dessin. Sur le plateau principal, la tuile recette dit seulement quel ingrédient il faut. Au niveau 1, on joue sans la corne d'ogre ni les ailes de vampire nain.",
     "Each ingredient has its own color and picture. On the main board, a recipe tile only says which ingredient is needed. At level 1, the game is played without the ogre horn and the dwarf vampire wings.",
     title=T('Ingrédients', 'Ingredients'),
     refs=['s1#p3'], now=cat_on, hl=['cat-h-pl'] + [f'cat-t-{L}' for L in 'mfopca'],
     beats=[("Sur le plateau principal", "On the main board", None, ['cat-h-rec'] + [f'cat-r-{L}' for L in 'mfopca'], False),
            ("Au niveau 1", "At level 1", None, [{'target': 'cat-t-c', 'style': 'danger'}, {'target': 'cat-t-a', 'style': 'danger'},
                                                    {'target': 'cat-r-c', 'style': 'danger'}, {'target': 'cat-r-a', 'style': 'danger'}], False)])
step('comp-connectors', 'components',
     "Les tuiles ingrédient ont des connecteurs, ces barres qui vont jusqu'au bord. Le champignon, la fiole et la potion en ont deux, en coude. L'œil, la corne et les ailes en ont trois, en T.",
     "The ingredient tiles have connectors, the bars that run to the edge. The mushrooms, the vial and the potion have two, forming a corner. The eye, the horn and the wings have three, forming a T.",
     title=T('Connecteurs', 'Connectors'),
     refs=['s1#p8'], hl=['cat-h-pl'] + [f'cat-t-{L}' for L in 'mfopca'],
     beats=[("Le champignon, la fiole", "The mushrooms, the vial", None, [f'cat-t-{L}:{s}' for L in 'mfp' for s in 'ne'] + [f'cat-t-{L}' for L in 'mfp'], False, None,
             [CO('cat-t-f', 'Coude : 2 connecteurs', 'Corner: 2 connectors')]),
            ("L'œil, la corne", "The eye, the horn", None, [f'cat-t-{L}:{s}' for L in 'oca' for s in 'new'] + [f'cat-t-{L}' for L in 'oca'], False, None,
             [CO('cat-t-c', 'T : 3 connecteurs', 'T: 3 connectors')])])
# Paires d'exemple : reliées / pas reliées
cat_off = {k: None for k in cat_on if k != 'cat-bg'}
LK = round(PITCH * 1.6)   # deux tuiles voisines, à l'espacement du plateau
pairs = {'lk-a1': {'zone': 'cat', 'x': 230 + DX, 'y': 230, 'rotate': 0, 'scale': 1.6}, 'lk-a2': {'zone': 'cat', 'x': 230 + DX + LK, 'y': 230, 'rotate': 0, 'scale': 1.6},
         'lk-b1': {'zone': 'cat', 'x': 590 + DX, 'y': 230, 'rotate': 0, 'scale': 1.6}, 'lk-b2': {'zone': 'cat', 'x': 590 + DX + LK, 'y': 230, 'rotate': 0, 'scale': 1.6}}
step('comp-link', 'components',
     "Deux tuiles voisines sont reliées quand leurs connecteurs se touchent, un de chaque côté du bord. Ici, le champignon et l'œil sont reliés. Là, le champignon pointe bien vers la fiole, mais la fiole n'a pas de connecteur en face. Elles ne sont pas reliées.",
     "Two neighboring tiles are linked when their connectors meet, one on each side of the edge. Here, the mushrooms and the eye are linked. There, the mushrooms point toward the vial, but the vial has no connector facing them. They are not linked.",
     title=T('Tuiles reliées', 'Linked tiles'),
     refs=['s1#p8'], now={**cat_off, **pairs}, hl=['lk-a1', 'lk-a2', 'lk-b1', 'lk-b2'],
     beats=[("Ici, le champignon", "Here, the mushrooms", None, ['lk-a1:e', 'lk-a2:w', 'lk-a1', 'lk-a2'], False, None,
             [CO('lk-a1', 'Reliées ✓', 'Linked ✓', 'top', [58, 0])]),
            ("Là, le champignon", "There, the mushrooms point", None, [{'target': 'lk-b1:e', 'style': 'danger'}, {'target': 'lk-b1', 'style': 'danger'}, {'target': 'lk-b2', 'style': 'danger'}], False, None,
             [CO('lk-b1', 'Pas reliées ✗', 'Not linked ✗', 'top', [58, 0])])])
ORD_HL = ['cat-o-r', 'cat-o-t', 'cat-o-p']
ORD_CO = [CO('cat-o-r', "Un quart de tour, dans un sens ou l'autre", 'A quarter turn, either way'), CO('cat-o-t', 'Deux tuiles voisines', 'Two neighboring tiles'),
          CO('cat-o-p', 'Rangée ou colonne, en boucle', 'Row or column, looping round')]
ocat = {f'cat-o-{k}': {'zone': 'cat', 'x': 150 + DX + i * 300, 'y': 150, 'scale': 2.2} for i, k in enumerate('rtp')}
step('comp-orders', 'components',
     "Il existe trois actions. Pivoter, c'est tourner une tuile d'un quart de tour, dans un sens ou dans l'autre. Échanger, c'est intervertir deux tuiles voisines sans les tourner. Pousser, c'est décaler une rangée ou une colonne d'une case, et la tuile qui sort revient de l'autre côté.",
     "There are three orders. Rotate turns one tile a quarter turn, in either direction. Trade swaps two neighboring tiles without turning them. Push slides a whole row or column by one space, and the tile that falls off comes back in at the other end.",
     title=T('Les trois actions', 'The three orders'),
     refs=['s1#p5', 's1#p6'], now={**{k: None for k in pairs}, **ocat}, hl=['cat-o-r', 'cat-o-t', 'cat-o-p'],
     beats=[("Pivoter, c'est", "Rotate turns", None, ORD_HL[:1], False, None, ORD_CO[:1]),
            ("Échanger, c'est", "Trade swaps", None, ORD_HL[1:2], False, None, ORD_CO[1:2]),
            ("Pousser, c'est", "Push slides", None, ORD_HL[2:], False, None, ORD_CO[2:])])
step('comp-queue', 'components',
     "Sous le plateau principal, la carte de droite est l'action du tour. Les deux autres annoncent les tours suivants. À côté se trouvent la pioche et la défausse.",
     "Below the main board, the card on the right is the current order. The other two show the orders for the next turns. Next to them are the draw pile and the discard pile.",
     title=T('File des actions', 'Order row'),
     refs=['s1#p5'], now={**{k: None for k in ocat}, 'cat-bg': None}, hl=['q-cur'],
     beats=[("Les deux autres", "The other two", None, ['q-next'], False),
            ("À côté se trouvent", "Next to them are", None, ['deck', 'discard'], False)], camera=['orders'])
step('comp-mats', 'components',
     "Chaque joueur a son plateau personnel, une grille de six colonnes sur trois rangées. Au niveau 1, on n'utilise que quatre colonnes. Les jetons un, deux et trois attendent dans la réserve, et chacun gagne celui de la recette qu'il réalise.",
     "Each player has their own mat, a grid of six columns by three rows. At level 1, only four columns are used. Tokens one, two and three wait in the supply, and each player earns the token of each recipe they complete.",
     title=T('Plateaux et jetons', 'Mats and tokens'),
     refs=['s1#p2', 's1#p8'], hl=['grid-p1', 'grid-p2'],
     beats=[("Les jetons un", "Tokens one", None, ['tok-p1', 'tok-p2', 'tok-supply'], False)])

# ================================================================ chapitre setup
SETUP0 = {}
for pid, pre in PL.items():
    for i, (p, v) in enumerate(sorted((A0 if pre == 'a' else B0).c.items(), key=lambda kv: kv[1][0])):
        SETUP0[v[0]] = {'zone': f'pile-{pid}', 'index': i, 'faceUp': False}
for i, rid in enumerate(sorted(recipes_state(R1))):
    SETUP0[rid] = {'zone': 'pile-rec', 'index': i, 'faceUp': False}
for i, o in enumerate(ORDERS):
    SETUP0[o] = {'zone': 'deck', 'index': i, 'faceUp': False}
SETUP0.update(tokens_state())
step('setup-level', 'setup',
     "On choisit d'abord un niveau. Pour une première partie, on prend le niveau 1. Chaque joueur garde alors douze tuiles, trois de chacun des quatre ingrédients, et on joue sans actions personnelles.",
     "Players first choose a level, and level 1 for a first game. Each player then keeps twelve tiles, three of each of the four ingredients, and the game is played without personal orders.",
     title=T('Niveau', 'Level'),
     refs=['s1#p3'], state=SETUP0, hl=['pile-p1', 'pile-p2'])
q0 = queue_state(**QUEUE0)
step('setup-orders', 'setup',
     "On mélange les treize cartes action. On en retourne trois sous le plateau principal, et le reste forme la pioche.",
     "The thirteen order cards are shuffled. Three of them are turned face up below the main board, and the rest form the draw pile.",
     title=T('Cartes action', 'Order cards'),
     refs=['s1#p2'], hl=['deck'],
     beats=[("On en retourne trois", "Three of them are turned", {k: q0[k] for k in ORDERS}, ['q-cur', 'q-next', 'deck'], True,
             [['o-r1'], ['o-t1'], ['o-p1']])])
gB = grid_state(B0, 'p2', face=False); gA = grid_state(A0, 'p1', face=False)
step('setup-neighbor', 'setup',
     "Personne ne prépare son propre plateau. Alice mélange face cachée les tuiles de Bruno, assis à sa droite, et les pose sur la grille de Bruno, quatre colonnes sur trois rangées. Bruno fait de même avec les tuiles d'Alice.",
     "Nobody sets up their own mat. Alice shuffles the tiles of Bruno, who sits on her right, face down, and lays them on Bruno's grid, four columns by three rows. Bruno does the same with Alice's tiles.",
     title=T('Tuiles des joueurs', "Players' tiles"),
     refs=['s1#p2'], hl=['pile-p1', 'pile-p2'],
     beats=[("Alice mélange", "Alice shuffles", gB, ['grid-p2'], True),
            ("Bruno fait de même", "Bruno does the same", gA, ['grid-p1'], True)])
step('setup-recipes', 'setup',
     "Un joueur mélange aussi les douze tuiles recette face cachée et en pose quatre sur chaque rangée du plateau principal.",
     "One player also shuffles the twelve recipe tiles face down and lays four on each row of the main board.",
     title=T('Recettes', 'Recipes'),
     refs=['s1#p2'], hl=['main'],
     beats=[("Un joueur mélange", "One player also", recipes_state(R1, face=False), ['rec1', 'rec2', 'rec3'], True)])
step('setup-reveal', 'setup',
     "Chacun retourne ses tuiles sur place, de gauche à droite, sans les tourner, pour que leur orientation reste due au hasard. Puis on retourne les tuiles recette, et la partie commence.",
     "Each player flips their tiles in place, from left to right, without turning them, so their orientation stays random. Then the recipe tiles are flipped, and the game begins.",
     title=T('Retourner les tuiles', 'Flip the tiles'),
     refs=['s1#p2'], hl=['grid-p1', 'grid-p2'],
     beats=[("Chacun retourne", "Each player flips", {**grid_state(A0, 'p1'), **grid_state(B0, 'p2')}, ['grid-p1', 'grid-p2'], True),
            ("Puis on retourne", "Then the recipe", recipes_state(R1), ['rec1', 'rec2', 'rec3'], True)])
assert cur == START, 'la mise en place mène à l’état de départ'

# ================================================================ chapitre turn
PH_CO = [CO('q-cur', '1. Action', '1. Order', 'right'), CO('main', '2. Vérification', '2. Check', 'right', [0, -60]),
         CO('deck', '3. Fin du tour', '3. Refresh', 'right')]
step('turn-phases', 'turn',
     "Un tour se joue en trois phases. D'abord l'action, que chacun applique sur son plateau. Puis la vérification des recettes. Enfin, la file des actions avance pour le tour suivant.",
     "A turn has three phases. First the order, which each player applies to their own mat. Then the recipes are checked. Finally the row of order cards is refreshed.",
     section='intro', title=T('Trois phases', 'Three phases'), refs=['s1#p5'], hl=['q-cur'],
     callouts=[PH_CO[0]],
     beats=[("Puis la vérification", "Then the recipes", None, ['main'], False, None, PH_CO[1:2]),
            ("Enfin, la file", "Finally the row", None, ['q-cur', 'q-next', 'deck'], False, None, PH_CO[2:])])

def maint(sid, section, queue_after, drawn, fr_extra='', en_extra='', title=T('Fin du tour', 'Refresh')):
    """Fin du tour (Maintenance) : l'action du tour part à la défausse, la file avance, on pioche."""
    q = queue_state(**queue_after)
    old_cur = [k for k, v in cur.items() if v.get('zone') == 'q-cur'][0]
    return step(sid, 'turn',
                "Fin du tour. La carte jouée part à la défausse. Les deux autres cartes avancent d'une place vers la droite. On retourne la première carte de la pioche sur la place libérée." + fr_extra,
                "Refresh phase. The current order goes to the discard pile. The other two cards move one space to the right. Then the top card of the draw pile is turned face up in the empty space." + en_extra,
                section=section, title=title, refs=['s1#p8'], hl=['q-cur'],
                beats=[("La carte jouée part", "The current order goes", {old_cur: q[old_cur]}, ['q-cur', 'discard'], True),
                       ("Les deux autres", "The other two", {k: q[k] for k in (queue_after['cur'], queue_after['nxt1'])}, ['q-cur', 'q-next'], True),
                       ("On retourne", "Then the top card", {drawn: q[drawn]}, ['q-next', 'deck'], True)],
                camera=['orders'])

# --- Tour 1 : Pivoter
step('t1-order', 'turn',
     "Au premier tour, l'action du tour est Pivoter. Chacun peut l'appliquer une fois sur son propre plateau, ou passer. Les deux cartes suivantes, Échanger puis Pousser, sont connues d'avance, ce qui permet de préparer ses coups.",
     "On the first turn, the current order is Rotate. Each player may apply it once to their own mat, or pass. The next two cards, Trade then Push, are known in advance, so players can plan their moves.",
     section='t1', title=T("L'action du tour", 'The current order'), refs=['s1#p5'], hl=['q-cur'],
     beats=[("Les deux cartes suivantes", "The next two cards", None, ['q-next'], False)])
pa = A0.at(A_ROT[0])
step('t1-alice', 'turn',
     "Alice prépare la suite, car elle sait que les actions Échanger puis Pousser vont arriver. Elle fait pivoter sa potion du haut d'un quart de tour dans le sens des aiguilles d'une montre, pour qu'un connecteur pointe vers le bas.",
     "Alice plans ahead, since she knows the Trade and Push orders are coming next. She rotates her potion in the top row a quarter turn clockwise, so that a connector points down.",
     section='t1', title=T('Alice pivote', 'Alice rotates'), refs=['s1#p5'], hl=['q-next'], camera=['grid-p1', 'q-next'],
     beats=[("Elle fait pivoter", "She rotates", {A_ROT[0]: cellp('p1', *pa, A1.c[pa][1])}, [A_ROT[0], f'{A_ROT[0]}:{own_side("s", A1.c[pa][1])}'], True)])
pb = B0.at(B_ROT[0])
step('t1-bruno', 'turn',
     "En même temps, Bruno applique la même action sur son plateau. Il fait pivoter son champignon du bas d'un quart de tour dans le sens inverse des aiguilles d'une montre.",
     "At the same time, Bruno applies the same order to his own mat. He rotates his mushrooms at the bottom a quarter turn counterclockwise.",
     section='t1', title=T('Bruno pivote', 'Bruno rotates'), refs=['s1#p5'], hl=[B_ROT[0]], camera=['grid-p2'],
     beats=[("Il fait pivoter", "He rotates", {B_ROT[0]: cellp('p2', *pb, B1.c[pb][1])}, [B_ROT[0]], True)])
step('t1-verif', 'turn',
     "Vérification. Chacun cherche sur son plateau une recette du plateau principal. Personne n'en a encore réalisé.",
     "Now comes the check phase. Each player looks for a recipe from the main board on their own mat. Nobody has completed one yet.",
     section='t1', title=T('Vérification', 'Check'), refs=['s1#p8'], hl=['rec1', 'rec2', 'rec3'],
     beats=[("Personne", "Nobody", None, ['grid-p1', 'grid-p2'], False)])
maint('t1-maint', 't1', dict(cur='o-t1', nxt1='o-p1', nxt2='o-r2', deck=QUEUE0['deck'][1:], discard=['o-r1']), 'o-r2')

# --- Tour 2 : Échanger
a1, a2 = A1.at(A_TRADE[0]), A1.at(A_TRADE[1])
step('t2-alice', 'turn',
     "Au deuxième tour, l'action est Échanger. Dans sa colonne de droite, Alice échange sa fiole et le champignon voisin. La fiole monte dans la rangée du milieu, et aucune tuile ne tourne.",
     "On the second turn, the order is Trade. In her right-hand column, Alice swaps her vial with the mushrooms next to it. The vial moves up into the middle row, and neither tile turns.",
     section='t2', title=T('Alice échange', 'Alice trades'), refs=['s1#p6'], hl=['q-cur', *A_TRADE], camera=['grid-p1'],
     beats=[("Dans sa colonne", "In her right-hand", {A_TRADE[0]: cellp('p1', *a2, A2.c[a2][1]), A_TRADE[1]: cellp('p1', *a1, A2.c[a1][1])}, list(A_TRADE), True)])
b1, b2 = B1.at(B_TRADE[0]), B1.at(B_TRADE[1])
step('t2-bruno', 'turn',
     "Bruno échange son champignon avec la fiole voisine, à droite.",
     "Bruno swaps his mushrooms with the vial next to them, on the right.",
     section='t2', title=T('Bruno échange', 'Bruno trades'), refs=['s1#p6'], hl=list(B_TRADE), camera=['grid-p2'],
     beats=[("Bruno échange", "Bruno swaps", {B_TRADE[0]: cellp('p2', *b2, B2.c[b2][1]), B_TRADE[1]: cellp('p2', *b1, B2.c[b1][1])}, list(B_TRADE), True)])
bp_ids = [B2.c[p][0] for p in B_PATH]
step('t2-verif', 'turn',
     "Vérification. Chez Bruno, l'œil, la potion, le champignon et la fiole se suivent, reliés de proche en proche. C'est la recette 2, dans l'ordre de sa rangée. Bruno prend son jeton numéro deux.",
     "Now comes the check phase. On Bruno's mat, the eye, the potion, the mushrooms and the vial follow one another, each linked to the next. That is recipe 2, in the order of its row. Bruno takes his token for recipe 2.",
     section='t2', title=T('Bruno réalise la recette 2', 'Bruno completes recipe 2'), refs=['s1#p8'], hl=['rec2'],
     beats=[("Chez Bruno", "On Bruno's mat", None, ['rec2', *bp_ids, *path_links(B2, B_PATH)], False),
            ("Bruno prend", "Bruno takes", {'t-b2': won('b', 2)}, ['tok-p2'], True)])
step('t2-path', 'turn',
     "Une recette réalisée, c'est un chemin. Chaque ingrédient est relié au suivant par des connecteurs qui se touchent, dans l'ordre de la recette. Le chemin peut tourner, et il se lit dans un sens ou dans l'autre.",
     "A completed recipe is a path. Each ingredient is linked to the next by connectors that meet, in the order of the recipe. The path may turn, and it can be read in either direction.",
     section='t2', title=T('Un chemin relié', 'A linked path'), refs=['s1#p8'], hl=[*bp_ids, *path_links(B2, B_PATH)], camera=['grid-p2'])
maint('t2-maint', 't2', dict(cur='o-p1', nxt1='o-r2', nxt2='o-t2', deck=QUEUE0['deck'][2:], discard=['o-r1', 'o-t1']), 'o-t2')

# --- Tour 3 : Pousser
ROW_OUT = {A_WRAP: cellp('p1', 4, A_PUSH_ROW, A2.c[(3, A_PUSH_ROW)][1])}
shift = {}
for c in range(3):
    tid, rot = A2.c[(c, A_PUSH_ROW)]
    shift[tid] = cellp('p1', c + 1, A_PUSH_ROW, rot)
row_ids = [A2.c[(c, A_PUSH_ROW)][0] for c in range(4)]
step('t3-alice', 'turn',
     "Au troisième tour, l'action est Pousser. Alice pousse la rangée du milieu d'une case vers la droite. La fiole sort au bout de la rangée, et Alice la remet dans la case libre, à gauche.",
     "On the third turn, the order is Push. Alice pushes the middle row one space to the right. The vial falls off the end of the row, and Alice puts it back in the empty space on the left.",
     section='t3', title=T('Alice pousse', 'Alice pushes'), refs=['s1#p6'], hl=['q-cur', *row_ids], camera=['grid-p1'],
     beats=[("Alice pousse", "Alice pushes", {**shift, **ROW_OUT}, row_ids, True),
            ("La fiole sort", "The vial falls", {A_WRAP: cellp('p1', 0, A_PUSH_ROW, A3.c[(0, A_PUSH_ROW)][1])}, row_ids, True)])
step('t3-bruno', 'turn',
     "Bruno, lui, ne veut pas déranger son plateau ce tour-ci. Il passe, et ne touche à rien.",
     "Bruno doesn't want to disturb his mat this turn. He passes and leaves everything as it is.",
     section='t3', title=T('Bruno passe', 'Bruno passes'), refs=['s1#p5'], hl=['grid-p2'], camera=['grid-p2'])
step('t3-verif', 'turn',
     "Vérification. Chez Alice, la potion, l'œil, la fiole et le champignon sont reliés. C'est la recette 1, prise par l'autre bout, et ça compte aussi. Alice prend son jeton numéro un.",
     "Now comes the check phase. On Alice's mat, the potion, the eye, the vial and the mushrooms are linked. That is recipe 1 taken from the other end, and it counts too. Alice takes her token for recipe 1.",
     section='t3', title=T('Alice réalise la recette 1', 'Alice completes recipe 1'), refs=['s1#p8'], hl=['rec1'],
     beats=[("Chez Alice", "On Alice's mat", None, ['rec1', *A_PATH_IDS, *path_links(A3, A_PATH)], False),
            ("Alice prend", "Alice takes", {'t-a1': won('a', 1)}, ['tok-p1'], True)])
maint('t3-maint', 't3', dict(cur='o-r2', nxt1='o-t2', nxt2='o-p2', deck=QUEUE0['deck'][3:], discard=['o-r1', 'o-t1', 'o-p1']), 'o-p2',
      fr_extra=" Et un nouveau tour commence.", en_extra=" And a new turn begins.")

# ================================================================ chapitre special
FC_X0, FC_Y0, FC_DX = 200 + DX, 250, 450
fc = {'cat-bg': {'zone': 'cat', 'x': 0, 'y': 0}}
for side, g, x0 in (('x', FCX, FC_X0), ('y', FCY, FC_X0 + FC_DX)):
    for (c, r), (tid, rot) in g.c.items():
        L = ing_of(tid)
        fc[f'fc{side}-{L.lower()}'] = {'zone': 'cat', 'x': x0 + c * round(PITCH * 1.5), 'y': FC_Y0 + r * round(PITCH * 1.5), 'rotate': rot, 'scale': 1.5}
    for i, L in enumerate(R1[1]):
        fc[f'fcr{side}-{L.lower()}'] = {'zone': 'cat', 'x': x0 + 4 + i * 52, 'y': 130}
FALSE_HL = [{'target': f'fcx-m:{own_side("s", FCX.c[(0, 0)][1])}', 'style': 'danger'}, {'target': f'fcx-p:{own_side("n", FCX.c[(0, 1)][1])}', 'style': 'danger'},
            {'target': 'fcx-m', 'style': 'danger'}, {'target': 'fcx-p', 'style': 'danger'}]
FALSE_CO = [CO('fcx-p', 'Fausse connexion ✗', 'False connection ✗', 'bottom', [54, 0]), CO('fcy-p', 'Recette réalisée ✓', 'Recipe complete ✓', 'bottom', [54, 0])]
step('special-false', 'special',
     "Une recette ne compte pas si deux de ses ingrédients sont reliés en dehors de l'ordre. À gauche, le champignon touche aussi la potion. C'est une fausse connexion. À droite, la potion est tournée autrement, et la recette 1 est réalisée.",
     "A recipe does not count if two of its ingredients are linked out of order. On the left, the mushrooms also touch the potion, which is a false connection. On the right, the potion is turned another way, and recipe 1 is complete.",
     section='links', title=T('Fausse connexion', 'False connection'), refs=['s1#p8'], now=fc,
     hl=[f'fcx-{L}' for L in 'mfop'] + [f'fcrx-{L}' for L in 'mfop'],
     beats=[("À gauche", "On the left", None, FALSE_HL, False, None, FALSE_CO[:1]),
            ("À droite", "On the right", None, [f'fcy-{L}' for L in 'mfop'] + [f'fcry-{L}' for L in 'mfop'] + path_links(FCY, FCY.paths(R1[1])[0]), False, None, FALSE_CO[1:])])
step('special-kept', 'special',
     "Une recette réalisée est acquise pour de bon. Ensuite, on peut déplacer ses tuiles pour préparer une autre recette. On peut aussi réaliser deux recettes au même tour et prendre les deux jetons.",
     "A completed recipe is kept for good. Afterwards, a player may move its tiles to work on another recipe. A player may also complete two recipes in the same turn and take both tokens.",
     section='links', title=T('Recette acquise', 'Recipe kept'), refs=['s1#p8'],
     now={k: None for k in fc}, hl=['tok-p1', 'tok-p2'])

# Pioche vide
RS_DISCARD = ['o-r1', 'o-t1', 'o-p1', 'o-r2', 'o-t2', 'o-p2', 'o-r3', 'o-t3', 'o-p3', 'o-r4']
RS = play_state(AE, BE, dict(cur='o-t4', nxt1='o-r5', nxt2='o-p4', deck=[], discard=RS_DISCARD), a_won=(1, 3), b_won=(1, 2))
RS_NEWDECK = ['o-r1', 'o-p2', 'o-t3', 'o-r4', 'o-t1', 'o-p3', 'o-r2', 'o-t4', 'o-p1', 'o-r3', 'o-t2']
assert sorted(RS_NEWDECK) == sorted(RS_DISCARD + ['o-t4'])
step('special-empty', 'special',
     "Plus tard dans la partie, la pioche est vide en fin de tour. On défausse l'action du tour, et les deux autres cartes avancent comme d'habitude.",
     "Later in the game, the draw pile is empty during the refresh phase. The current order is discarded and the other two cards move up as usual.",
     section='deck', title=T('Pioche vide', 'Empty draw pile'), refs=['s1#p8'], state=RS, hl=['deck'], camera=['orders'],
     beats=[("On défausse", "The current order", {'o-t4': {'zone': 'discard', 'index': 10}, 'o-r5': {'zone': 'q-cur', 'index': 0}, 'o-p4': {'zone': 'q-next', 'index': 1}},
             ['q-cur', 'q-next', 'discard'], True, [['o-t4'], ['o-r5', 'o-p4']])])
newdeck = {o: {'zone': 'deck', 'index': i, 'faceUp': False} for i, o in enumerate(reversed(RS_NEWDECK))}
drawn = RS_NEWDECK[0]
step('special-reshuffle', 'special',
     "On mélange alors la défausse face cachée, et elle devient la nouvelle pioche. Puis on retourne sa première carte sur la place libre.",
     "The discard pile is then shuffled face down and becomes the new draw pile. Its top card is turned face up in the empty space.",
     section='deck', title=T('On remélange', 'Reshuffle'), refs=['s1#p8'], hl=['discard', 'deck'], camera=['orders'],
     beats=[("On mélange", "The discard pile is then", newdeck, ['discard', 'deck'], True),
            ("Puis on retourne", "Its top card", {drawn: {'zone': 'q-next', 'index': 0}}, ['deck', 'q-next'], True)])

# Niveaux 2 et 3
L2_QUEUE = dict(cur='o-r4', nxt1='o-t3', nxt2='o-p2', deck=['o-r5', 'o-t4', 'o-p4', 'o-r1', 'o-t1', 'o-p1', 'o-r2', 'o-t2', 'o-p3', 'o-r3'], discard=[])
L2 = play_state(AL2, BL2, L2_QUEUE, R=R2)
for pid, pre in PL.items():
    for i, k in enumerate('rtp'):
        L2[f'po-{pre}-{k}'] = {'zone': f'perso-{pid}', 'index': i}
c_ids = [t for t in L2 if t.startswith('a-c') or t.startswith('b-c') or t.startswith('r-c')]
step('special-level2', 'special',
     "Au niveau 2, on ajoute la corne d'ogre. Chaque joueur a quinze tuiles sur une grille de cinq colonnes. Les recettes ont quatre, cinq et six ingrédients.",
     "At level 2, the ogre horn is added. Each player has fifteen tiles on a grid of five columns. The recipes have four, five and six ingredients.",
     section='levels', title=T('Niveau 2', 'Level 2'), refs=['s1#p4'], state=L2, hl=c_ids,
     beats=[("Chaque joueur", "Each player", None, ['grid-p1', 'grid-p2'], False),
            ("Les recettes", "The recipes", None, ['rec1', 'rec2', 'rec3'], False)])
step('special-level3', 'special',
     "Au niveau 3, que l'on ne montre pas ici, on ajoute aussi les ailes de vampire nain. La dernière colonne de la grille se remplit, et les recettes ont cinq, six et sept ingrédients.",
     "At level 3, not shown here, the dwarf vampire wings are added too. The last column of the grid fills up, and the recipes have five, six and seven ingredients.",
     section='levels', title=T('Niveau 3', 'Level 3'), refs=['s1#p4'], hl=['grid-p1'],
     callouts=[CO('grid-p1', 'Niveau 3 : 6 colonnes × 3 rangées', 'Level 3: 6 columns × 3 rows', 'bottom')])
step('special-personal', 'special',
     "Aux niveaux 2 et 3, chaque joueur a aussi trois actions personnelles, Pivoter, Échanger et Pousser. Pendant la phase action, à n'importe quel tour, il peut en jouer une au lieu de l'action du tour. Chacune ne sert qu'une fois dans la partie, mieux vaut donc la garder pour un tour où l'action du tour ne l'aide pas.",
     "At levels 2 and 3, each player also has three personal orders, Rotate, Trade and Push. During the order phase of any turn, a player may play one instead of the current order. Each one can be used only once per game, so it is best kept for a turn when the current order does not help.",
     section='levels', title=T('Actions personnelles', 'Personal orders'), refs=['s1#p7'], hl=['perso-p1', 'perso-p2'],
     beats=[("Pendant la phase action", "During the order phase", None, ['perso-p1', 'q-cur'], False)])
row2 = [AL2.c[(c, L2_ROW)][0] for c in range(5)]
shift2 = {}
for c in range(4):
    tid, rot = AL2.c[(c, L2_ROW)]
    shift2[tid] = cellp('p1', c + 1, L2_ROW, rot)
shift2[L2_WRAP] = cellp('p1', 5, L2_ROW, AL2.c[(4, L2_ROW)][1])
l2p = [AL2b.c[p][0] for p in L2_PATH]
step('special-personal-play', 'special',
     "Phase action, au niveau 2. L'action du tour est Pivoter, mais elle n'aide pas Alice. Elle joue à la place sa propre action Pousser, puis la retourne face cachée. Elle pousse la rangée du milieu vers la droite. La fiole sort au bout et revient à gauche.",
     "Order phase, at level 2. The current order is Rotate, but it does not help Alice. Instead, she plays her personal Push order and turns it face down. She pushes the middle row to the right. The vial falls off the end and comes back in on the left.",
     section='levels', title=T('Alice joue une action personnelle', 'Alice plays a personal order'), refs=['s1#p7'], hl=['q-cur'], camera=['grid-p1', 'perso-p1', 'q-cur'],
     beats=[("Elle joue à la place", "Instead, she plays", None, ['po-a-p', 'q-cur'], False),
            ("Elle joue à la place", "Instead, she plays", {'po-a-p': {'zone': 'perso-p1', 'index': 2, 'faceUp': False}}, ['po-a-p', 'q-cur'], True),
            ("Elle pousse", "She pushes", shift2, row2, True),
            ("La fiole sort", "The vial falls", {L2_WRAP: cellp('p1', 0, L2_ROW, AL2b.c[(0, L2_ROW)][1])}, row2, True)])
step('special-personal-check', 'special',
     "Son action Pousser remplace l'action du tour pour elle seule. Bruno, lui, applique Pivoter. Et Alice réalise la recette 1, qu'elle n'aurait pas eue en pivotant.",
     "Her Push order replaces the current order for her alone. Bruno applies Rotate. And Alice completes recipe 1, which she could not have done by rotating.",
     section='levels', title=T('Seulement pour elle', 'Only for her'), refs=['s1#p7', 's1#p8'], hl=['po-a-p'],
     beats=[("Bruno, lui", "Bruno applies", {BL2_ROT[0]: cellp('p2', *BL2.at(BL2_ROT[0]), BL2b.c[BL2.at(BL2_ROT[0])][1])}, [BL2_ROT[0], 'q-cur'], True),
            ("Et Alice", "And Alice", {'t-a1': won('a', 1)}, ['rec1', *l2p, *path_links(AL2b, L2_PATH), 'tok-p1', BL2_ROT[0]], True)])

# ================================================================ chapitre end
END_QUEUE = dict(cur='o-r1', nxt1='o-p2', nxt2='o-t3', deck=['o-r4', 'o-t1', 'o-p3', 'o-r2', 'o-t4', 'o-p1', 'o-r3', 'o-t2'], discard=['o-r5', 'o-p4'])
END0 = play_state(AE, BE, END_QUEUE, a_won=(1, 3), b_won=(1, 2))
step('end-later', 'end',
     "Revenons à la partie de niveau 1, quelques tours plus tard. Alice a déjà les recettes 1 et 3. Bruno a les recettes 1 et 2. L'action du tour est Pivoter.",
     "Back to the level 1 game, a few turns later. Alice already has recipes 1 and 3. Bruno has recipes 1 and 2. The current order is Rotate.",
     title=T('Quelques tours plus tard', 'A few turns later'), refs=['s1#p9'], state=END0, hl=['tok-p1', 'tok-p2'],
     beats=[("L'action du tour", "The current order", None, ['q-cur'], False)])
pe = AE.at(AE_ROT[0]); pbe = BE.at(BE_ROT[0])
ae_ids = [AE1.c[p][0] for p in AE_PATH]
step('end-win', 'end',
     "Alice fait pivoter sa potion dans le sens inverse des aiguilles d'une montre. Sa fiole, son champignon, sa potion et son œil sont maintenant reliés, c'est la recette 2. Avec son troisième jeton, Alice remporte le concours de potions.",
     "Alice rotates her potion counterclockwise. Her vial, mushrooms, potion and eye are now linked, which is recipe 2. With her third token, Alice wins the potion contest.",
     title=T('Alice gagne', 'Alice wins'), refs=['s1#p8', 's1#p9'], hl=[AE_ROT[0]], camera=['main', 'grid-p1', 'tok-p1'],
     now={BE_ROT[0]: cellp('p2', *pbe, BE1.c[pbe][1])},
     beats=[("Alice fait pivoter", "Alice rotates", {AE_ROT[0]: cellp('p1', *pe, AE1.c[pe][1])}, ['rec2', *ae_ids, *path_links(AE1, AE_PATH)], True),
            ("Avec son troisième jeton", "With her third token", {'t-a2': won('a', 2)}, ['tok-p1'], True)])
assert all(cur[f't-a{n}']['zone'] == 'tok-p1' for n in (1, 2, 3)) and cur['t-b3']['zone'] == 'tok-supply', 'Alice seule a trois jetons'
step('end-tie', 'end',
     "Si plusieurs joueurs réalisent leur troisième recette au même tour, celui qui a utilisé le moins d'actions personnelles gagne. S'ils sont encore à égalité, ils forment au hasard une nouvelle recette de cinq ingrédients, et le premier à la réaliser gagne. Si l'égalité persiste, ils gagnent ensemble.",
     "If several players complete their third recipe in the same turn, the one who used the fewest personal orders wins. If they are still tied, they make a random new recipe of five ingredients, and the first to complete it wins. If the tie remains, they share the win.",
     title=T('Égalité', 'Tie'), refs=['s1#p9'], hl=['tok-p1', 'perso-p1'],
     beats=[("S'ils sont encore", "If they are still", None, ['main'], False)])
step('end-handicap', 'end',
     "Pour équilibrer une partie entre joueurs d'expérience différente, un joueur très expérimenté peut jouer sans actions personnelles, et un joueur expérimenté avec une seule.",
     "To balance a game between players with different experience, a very experienced player may play without personal orders, and an experienced player with only one.",
     title=T('Handicap', 'Handicap'), refs=['s1#p9'], hl=['perso-p1', 'perso-p2'])
step('end-solo', 'end',
     "En solo, le joueur affronte la pioche. Il doit réaliser ses trois recettes avant qu'elle s'épuise pour la deuxième fois. Pour corser le jeu, on retire au hasard une carte action autre que Pivoter.",
     "In solo play, the player plays against the draw pile. They must complete their three recipes before it runs out for the second time. For a harder game, one random order card other than Rotate is removed.",
     title=T('Jeu solo', 'Solo play'), refs=['s1#p9'], hl=['deck', 'discard'], camera=['orders'])

# ================================================================ visuels officiels (CC BY 4.0, règle p.10)
# Images tirées de la règle (schémas, à plat), du dossier de presse (Champignons : disque d'un rendu 3D, ellipse
# remise en cercle) et d'une photo (plateaux personnels, perspective redressée) ; voir sources.md. Le dessin abstrait
# reste dessous : un composant sans image garde son dessin. Lecteur sans visuels : ?art=0.
ART_ING = {'O': 'oeil', 'A': 'ailes', 'C': 'corne', 'P': 'potion', 'F': 'fiole', 'M': 'champignons'}
ART_ORDER = {'r': 'rotate', 't': 'swap', 'p': 'push'}
COLOR_ING = {v[1]: k for k, v in ING.items()}
COLOR_ORDER = {v[2]: k for k, v in ORDER.items()}
for c in components:
    d = c.get('design') or {}
    if d.get('hub') and COLOR_ING.get(d['hub'].get('color')) in ART_ING:            # tuile ingrédient : le disque
        d['hub']['image'] = f"images/{ART_ING[COLOR_ING[d['hub']['color']]]}.webp"
    elif d.get('fill', {}).get('terrain', '').startswith('ing-'):                     # tuile recette : toute la face
        L = d['fill']['terrain'][4:].upper()
        if L in ART_ING: d['fill']['image'] = f'images/{ART_ING[L]}.webp'
    elif c['kind'] == 'card' and c.get('fields') and c['fields'][0]['id'] == 'icon':  # carte ordre
        k = COLOR_ORDER.get(c['fields'][0].get('fill'))
        if k: c['image'] = f'images/ordre-{ART_ORDER[k]}.webp'
# Plateaux personnels : photo redressée (perspective), cases recalées sur le quadrillage.
# Plateau entier (portrait compris) : l'image déborde à gauche du quadrillage, ses cases tombent sur les siennes.
for n, pid in enumerate(PL, 1):
    gz = ZONE[f'grid-{pid}']
    gz['image'] = f'images/plateau-perso-{n}.webp'
    # Échelle : une empreinte mesurée = une tuile. Le centre de la grille imprimée tombe sur le centre du quadrillage,
    # ce qui partage le petit écart d'espacement (horizontal ≠ vertical sur le vrai plateau) entre les bords.
    m = MAT_MEASURES[f'plateau-perso-{n}.webp']
    k = TILE / (sum(m['size']) / 2)
    cx = GRID_X + 2.5 * PITCH + TILE / 2
    cy = gz['rect'][1] + 10 + PITCH + TILE / 2
    W, H = m['image_size']
    gz['imageRect'] = [round(cx - (m['first_center'][0] + 2.5 * m['pitch'][0]) * k), round(cy - (m['first_center'][1] + m['pitch'][1]) * k),
                       round(W * k), round(H * k)]
CREDITS = T("Visuels : Pepper&Carrot: The Potion Contest, jeu de Guillermo H. Nuñez (Loyalist Games) ; ingrédients de Julieta García ; plateaux personnels d'Antti Hakosaari ; "
            "univers Pepper&Carrot de David Revoy. Licence CC BY 4.0. Images tirées de la règle officielle et d'une photo du matériel.",
            "Artwork: Pepper&Carrot: The Potion Contest, a game by Guillermo H. Nuñez (Loyalist Games); ingredients by Julieta García; personal mats by Antti Hakosaari; "
            "Pepper&Carrot universe by David Revoy. Licensed CC BY 4.0. Images taken from the official rulebook and a photo of the components.")

# ================================================================ scénario
scenario = {
    '$schema': '../../schema/scenario.schema.json',
    'schemaVersion': '0.1',
    'game': {
        'slug': 'pepper-carrot-the-potion-contest',
        'title': T('Pepper&Carrot: The Potion Contest', 'Pepper&Carrot: The Potion Contest'),
        'tagline': T("Chaque sorcière fait pivoter, échange et pousse ses ingrédients pour relier les trois recettes du concours avant les autres.",
                     'Each witch rotates, trades and pushes her ingredients to link the three contest recipes before the others.'),
        'languages': ['fr', 'en'], 'players': [1, 4], 'durationMin': 30, 'age': 8, 'year': 2018,
        'publisher': 'Loyalist Games', 'designers': ['Guillermo H. Nuñez'],
        'artRights': 'licence', 'credits': CREDITS,
        'sources': [
            {'id': 's1', 'label': 'Pepper&Carrot: The Potion Contest — Rules (Loyalist Games, 2017, CC-BY 4.0)', 'url': 'https://www.dropbox.com/s/g3fh9lslx7btcav/Rules_EN_small.pdf', 'accessed': '2026-12-06'},
            {'id': 's2', 'label': 'Pepper&Carrot: The Potion Contest — Reglas (Loyalist Games, 2017)', 'url': 'https://www.dropbox.com/s/n9japuhhwmm6s25/Reglas_ES_small.pdf', 'accessed': '2026-12-06'},
            {'id': 's4', 'label': 'Kickstarter — Pepper and Carrot Board Game (Loyalist Games, 2017)', 'url': 'https://www.kickstarter.com/projects/1898956467/pepper-and-carrot-board-game', 'accessed': '2026-12-06'},
            {'id': 's7', 'label': 'David Revoy — Pepper&Carrot derivation: a Board Game by Loyalist Games', 'url': 'https://www.davidrevoy.com/article617/board-game-on-kickstarter-by-loyalist-game', 'accessed': '2026-12-06'},
        ],
    },
    'terrains': terrains,
    'board': {'width': BOARD_W, 'height': BOARD_H, 'cardSize': CARD, 'tokenSize': TOK},
    'players': PLAYERS,
    'zones': zones,
    'components': components,
    'chapters': [
        {'id': 'goal', 'title': T('But du jeu', 'Goal')},
        {'id': 'components', 'title': T('Matériel', 'Components')},
        {'id': 'setup', 'title': T('Mise en place', 'Setup')},
        {'id': 'turn', 'title': T('Tour de jeu', 'Playing a turn'), 'sections': [
            {'id': 'intro', 'title': T('Un tour', 'A turn')},
            {'id': 't1', 'title': T('Tour 1 : Pivoter', 'Turn 1: Rotate')},
            {'id': 't2', 'title': T('Tour 2 : Échanger', 'Turn 2: Trade')},
            {'id': 't3', 'title': T('Tour 3 : Pousser', 'Turn 3: Push')}]},
        {'id': 'special', 'title': T('Cas particuliers', 'Special cases'), 'sections': [
            {'id': 'links', 'title': T('Relier les tuiles', 'Linking tiles')},
            {'id': 'deck', 'title': T('Pioche vide', 'Empty draw pile')},
            {'id': 'levels', 'title': T('Niveaux 2 et 3', 'Levels 2 and 3')}]},
        {'id': 'end', 'title': T('Fin de partie', 'End of the game')},
    ],
    'steps': steps,
}
with open(OUT, 'w', encoding='utf-8') as f:
    json.dump(scenario, f, ensure_ascii=False, indent=1)
    f.write('\n')
print(f'{OUT} : {len(steps)} étapes, {len(components)} composants')
