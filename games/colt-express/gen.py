#!/usr/bin/env python3
"""Génère games/colt-express/scenario.json et rejoue la partie d'exemple en vérifiant les règles.

On modifie ce script, jamais scenario.json (il serait écrasé). Lancer : python3 games/colt-express/gen.py
"""
import json, copy, os, re

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'scenario.json')
def T(fr, en): return {'fr': fr, 'en': en}
def nz(t): return {k: v or ' ' for k, v in t.items()}   # champ vide dans une langue

# ================================================================ mécanique (règles)
P = ['p1', 'p2', 'p3']
NAME = {'p1': 'Alice', 'p2': 'Bruno', 'p3': 'Chloé'}
COLOR = {'p1': '#3b6fd1', 'p2': '#3a3a3a', 'p3': '#c845b4'}   # couleurs des bandits : Doc bleu, Django noir, Belle violet
CHAR_COLOR = {'Doc': '#3b6fd1', 'Django': '#3a3a3a', 'Belle': '#c845b4', 'Ghost': '#e8e8e8', 'Tuco': '#d64545', 'Cheyenne': '#3f9a45'}
# Bandit joué par chacun (règle 2014 : pouvoirs en jeu). Choisis pour que leurs pouvoirs ne changent rien à la manche montrée.
CHAR = {'p1': 'Doc', 'p2': 'Django', 'p3': 'Belle'}
CHAR_ICON = {'Doc': '7', 'Django': '➹', 'Belle': '♛', 'Ghost': '👻', 'Tuco': '↕', 'Cheyenne': '👛'}
CARS = 4          # trois wagons + la Locomotive (autant de wagons que de joueurs)
LOCO = CARS - 1   # 0 = Wagon de queue (arrière, à gauche) … 3 = Locomotive (avant, à droite)
CAR = [T('le Wagon de queue', 'the caboose'), T('le wagon 2', 'car 2'), T('le wagon 3', 'car 3'), T('la Locomotive', 'the locomotive')]

# Cartes Action : 10 par bandit, les mêmes pour tous [s3 p.4]
ACT = {'move': (T('Déplacement', 'Move'), '⇄', 2), 'floor': (T("Changement d'étage", 'Floor Change'), '⇅', 2),
       'fire': (T('Tir', 'Fire'), '🔫', 2), 'rob': (T('Braquage', 'Robbery'), '$', 2),
       'punch': (T('Coup de poing', 'Punch'), '👊', 1), 'marshal': (T('Marshal', 'Marshal'), '★', 1)}
NAME2 = {'move': (T('Dépla-', 'Move'), T('cement', '')), 'floor': (T('Changement', 'Floor'), T("d'étage", 'Change')),
         'fire': (T('Tir', 'Fire'), T('', '')), 'rob': (T('Braquage', 'Robbery'), T('', '')),
         'punch': (T('Coup', 'Punch'), T('de poing', '')), 'marshal': (T('Marshal', 'Marshal'), T('', ''))}
def act_cards(p): return [f'a-{p}-{k}{i}' for k, (_, _, n) in ACT.items() for i in range(1, n + 1)]
def kind_of(cid): return re.sub(r'\d+$', '', cid.split('-')[2])
assert all(len(act_cards(p)) == 10 for p in P)

# Butin (répartition des wagons inventée pour l'exemple : le contenu imprimé n'est pas dans la règle)
PURSE = {'pu-1': 400, 'pu-2': 300, 'pu-3': 450, 'pu-4': 350, 'pu-5': 250, 'pu-6': 500, 's-p1': 250, 's-p2': 250, 's-p3': 250}
VALUE = {**PURSE, 'j-1': 500, 'j-2': 500, 'sb-1': 1000, 'sb-2': 1000}
assert all(250 <= v <= 500 for v in PURSE.values())
NEUTRALS = [f'nb-{i}' for i in range(1, 9)]


class Game:
    def __init__(self):
        self.pos, self.marshal, self.loot = {}, None, {}
        self.hand = {p: [] for p in P}; self.deck = {p: [] for p in P}; self.barrel = {p: [] for p in P}
        self.up = set()            # cartes posées face visible sur une pioche (Balles reçues pendant la manche)
        self.pile = []             # pile commune : [carte, face visible, place]
        self.done = 0              # cartes de la pile déjà jouées (les autres gardent leur place)
        self.turned = False        # pile retournée d'un bloc pour l'Action
        self.played = None         # carte retournée, en cours de résolution
        self.neutral = []          # Balles neutres en réserve
        self.sb2 = False           # deuxième Cagnotte dans la réserve
        self.rounds, self.round = [], None
        self.first = None
        self.revealed, self.flipped = set(), set()
        self.received = {p: 0 for p in P}
        self.slots = {}
        self.char_on = False

    # ---- règles
    def at(self, p): return tuple(self.pos[p])
    def bandits_at(self, car, lvl): return [p for p in P if p in self.pos and self.at(p) == (car, lvl)]
    def loot_at(self, car, lvl): return [l for l, v in self.loot.items() if v == ('t', car, lvl)]
    def give_neutral(self, p):
        if self.neutral:
            c = self.neutral.pop(); self.deck[p].append(c); self.up.add(c); self.received[p] += 1
    def marshal_hits(self):
        """Bandits à l'intérieur avec le Marshal : chacun reçoit une Balle neutre puis monte sur le toit [s1 p.4]."""
        return self.bandits_at(self.marshal, 'in')
    def flee(self, p):
        assert self.at(p) == (self.marshal, 'in')
        self.give_neutral(p); self.pos[p] = [self.marshal, 'roof']
    def check(self): assert not self.marshal_hits(), 'personne ne reste à l\'intérieur avec le Marshal'
    def move(self, p, to):
        car, lvl = self.at(p); d = abs(to - car)
        assert 0 <= to < CARS and (d == 1 if lvl == 'in' else 1 <= d <= 3), ('Déplacement', p, to)
        self.pos[p] = [to, lvl]
    def floor(self, p):
        car, lvl = self.at(p); self.pos[p] = [car, 'roof' if lvl == 'in' else 'in']
    def targets(self, p):
        """Cibles possibles d'un Tir [s1 p.4] : intérieur → intérieur d'un wagon voisin ; toit → premier toit occupé de chaque côté."""
        car, lvl = self.at(p)
        if lvl == 'in':
            res = [q for q in P if q in self.pos and self.pos[q][1] == 'in' and abs(self.pos[q][0] - car) == 1]
        else:
            res = []
            for d in (-1, 1):
                c = car + d
                while 0 <= c < CARS:
                    here = self.bandits_at(c, 'roof')
                    if here: res += here; break
                    c += d
        others = [q for q in res if CHAR[q] != 'Belle']        # Belle : seulement si personne d'autre n'est visable
        return others if others else res
    def fire(self, p, q):
        t = self.targets(p)
        if q is None: assert not t, ('Tir obligatoire', p, t); return
        assert q in t and self.barrel[p], ('Tir', p, q, t)
        b = self.barrel[p].pop(); self.deck[q].append(b); self.up.add(b); self.received[q] += 1
    def django_push(self, p, q):
        """Pouvoir de Django : la victime recule d'un wagon dans le sens du tir, sans jamais quitter le train [s1 p.5]."""
        assert CHAR[p] == 'Django'
        d = 1 if self.pos[q][0] > self.pos[p][0] else -1
        to = self.pos[q][0] + d
        if 0 <= to < CARS: self.pos[q] = [to, self.pos[q][1]]
    def rob(self, p, l):
        here = self.loot_at(*self.at(p))
        if l is None: assert not here; return
        assert l in here, ('Braquage', p, l); self.loot[l] = ('p', p)
    def punch(self, p, q, l, to):
        car, lvl = self.at(p)
        assert q != p and self.at(q) == (car, lvl), 'Coup de poing : même position'
        if l: assert self.loot[l] == ('p', q); self.loot[l] = ('t', car, lvl)
        assert abs(to - car) == 1 and 0 <= to < CARS
        self.pos[q] = [to, lvl]
    def move_marshal(self, to):
        assert abs(to - self.marshal) == 1 and 0 <= to < CARS; self.marshal = to
    def draw(self, p, n):
        for _ in range(n): self.hand[p].append(self.deck[p].pop())
    def play(self, p, kind, face=True):
        c = next(c for c in self.hand[p] if kind_of(c) == kind)
        self.hand[p].remove(c); self.pile.append([c, face, len(self.pile) + self.done]); return c
    def reveal(self):
        """On retourne la carte du dessus de la pile (la première posée)."""
        assert self.turned and self.played is None
        c, _, _ = self.pile.pop(0); self.done += 1; self.played = c; return c
    def resolve(self):
        """La carte jouée retourne sur la pioche de son propriétaire [s1 p.3]."""
        c = self.played; self.played = None; p = c.split('-')[1]; self.deck[p].append(c); self.up.discard(c); return c
    def score(self, p): return sum(VALUE[l] for l, v in self.loot.items() if v == ('p', p))

    # ---- placements
    def assign(self, key, ids):
        s = self.slots.setdefault(key, {})
        for k in list(s):
            if k not in ids: del s[k]
        for i in ids:
            if i not in s: s[i] = next(n for n in range(20) if n not in s.values())
        return s
    def state(self):
        st = {}
        for car in range(CARS):
            for lvl in ('roof', 'in'):
                z = f'{lvl}-{car}'
                bs = self.bandits_at(car, lvl); sl = self.assign(z + '#b', bs)
                for b in bs: st[f'b-{b}'] = {'zone': z, 'x': 12 + sl[b] * 44, 'y': 30 if lvl == 'roof' else 28}
                ls = self.loot_at(car, lvl); sl = self.assign(z + '#l', ls)
                for l in ls:
                    st[l] = {'zone': z, 'x': (12 + sl[l] * 34) if lvl == 'in' else (150 + sl[l] * 30), 'y': 84 if lvl == 'in' else 36}
        if self.marshal is not None: st['marshal'] = {'zone': f'in-{self.marshal}', 'x': 192, 'y': 28}
        for p in P:
            mine = [l for l, v in self.loot.items() if v == ('p', p)]
            sl = self.assign(f'loot-{p}', mine)
            for l in mine: st[l] = {'zone': f'loot-{p}', 'x': 62 + (sl[l] % 3) * 29, 'y': 30 + (sl[l] // 3) * 32}
            if self.char_on: st[f'ch-{p}'] = {'zone': f'loot-{p}', 'x': 8, 'y': 32, 'faceUp': p not in self.flipped}
            sl = self.assign(f'hand-{p}', self.hand[p])
            for c in self.hand[p]: st[c] = {'zone': f'hand-{p}', 'index': sl[c], 'faceUp': p == 'p1'}
            for i, c in enumerate(self.deck[p]): st[c] = {'zone': f'deck-{p}', 'index': i, 'faceUp': c in self.up}
            for i, c in enumerate(self.barrel[p]): st[c] = {'zone': f'barrel-{p}', 'index': i}
        for c, face, i in self.pile:
            st[c] = {'zone': 'pile', 'index': 20 - i, 'faceUp': False} if self.turned else {'zone': 'pile', 'index': i, 'faceUp': face}
        if self.played: st[self.played] = {'zone': 'played', 'index': 0}
        for i, c in enumerate(self.neutral): st[c] = {'zone': 'reserve', 'x': 25 + i, 'y': 72 + i * 1.5, 'index': i}
        if self.sb2: st['sb-2'] = {'zone': 'reserve', 'x': 33, 'y': 32}
        for i, c in enumerate(self.rounds): st[c] = {'zone': 'rounds', 'index': i, 'faceUp': False, 'scale': 0.3}
        if self.round: st[self.round] = {'zone': 'round', 'x': 15, 'y': 33}
        if self.first: st['first'] = {'zone': f'fp-{self.first}', 'x': 0, 'y': 0}
        for l in PURSE:
            if l in st: st[l]['faceUp'] = l in self.revealed
        return st


# ================================================================ plateau
BOARD_W, BOARD_H = 1100, 760
CARD, PAWN, LOOT = [44, 62], 32, 24
zones = []
def Z(id, kind, rect, label=None, **kw):
    z = {'id': id, 'kind': kind, 'rect': rect}
    if label: z['label'] = label
    z.update(kw); zones.append(z); return z

CX = [15 + c * 270 for c in range(CARS)]
CAR_LABEL = [T('Wagon de queue', 'Caboose'), T('Wagon 2', 'Car 2'), T('Wagon 3', 'Car 3'), T('Locomotive', 'Locomotive')]
for c in range(CARS):
    Z(f'car-{c}', 'group', [CX[c], 10, 255, 252], CAR_LABEL[c])
    Z(f'roof-{c}', 'area', [CX[c] + 10, 38, 235, 82], T('Toit', 'Roof'), group=f'car-{c}', layout='free')
    Z(f'in-{c}', 'area', [CX[c] + 10, 130, 235, 122], T('Intérieur', 'Inside'), group=f'car-{c}', layout='free')
Z('rounds', 'deck', [15, 275, 120, 165], T('Cartes Manche', 'Round cards'))
Z('round', 'area', [150, 275, 330, 165], T('Manche en cours', 'Current round'), layout='free')
Z('pile', 'pile', [495, 275, 230, 165], T('Pile commune', 'Common deck'), layout='stack')
Z('played', 'slot', [740, 275, 235, 165], T('Carte jouée', 'Card being played'), slots=True, places={'count': 1, 'size': CARD})
Z('reserve', 'area', [990, 275, 95, 165], T('Réserve', 'Supply'), layout='free', labelAlign='middle')
PX = [15 + k * 360 for k in range(3)]
for k, p in enumerate(P):
    x = PX[k]
    Z(f'dom-{p}', 'group', [x, 455, 350, 295], T(f'{NAME[p]} joue {CHAR[p]}', f'{NAME[p]} plays {CHAR[p]}'), owner=p)
    Z(f'hand-{p}', 'hand', [x + 10, 483, 330, 102], T('Main', 'Hand'), group=f'dom-{p}', layout='fan', secret=True, owner=p)
    Z(f'barrel-{p}', 'pile', [x + 10, 597, 80, 143], T('Barillet', 'Cylinder'), group=f'dom-{p}', layout='stack', owner=p, labelAlign='middle')
    Z(f'loot-{p}', 'area', [x + 100, 597, 150, 143], T('Butin', 'Loot'), group=f'dom-{p}', layout='free', owner=p)
    Z(f'deck-{p}', 'deck', [x + 260, 597, 80, 143], T('Pioche', 'Deck'), group=f'dom-{p}', owner=p, labelAlign='middle')
    Z(f'fp-{p}', 'slot', [x + 318, 458, 26, 26], hidden=True, layout='free')
Z('cat', 'area', [0, 0, BOARD_W, BOARD_H], hidden=True, layout='free')   # vitrine plein plateau (déclarée en dernier)
ZONE = {z['id']: z for z in zones}

# ================================================================ composants
components = []
def C(c): c.setdefault('image', None); components.append(c); return c

for p in P:
    C({'id': f'b-{p}', 'kind': 'pawn', 'shape': 'meeple', 'size': [28, 34], 'owner': p,
       'label': T(f"Bandit d'{NAME[p]}" if NAME[p][0] in 'AEIOU' else f'Bandit de {NAME[p]}', f"{NAME[p]}'s bandit")})
C({'id': 'marshal', 'kind': 'pawn', 'shape': 'meeple', 'size': [28, 34], 'color': '#d8a31a', 'value': '★', 'label': T('Marshal', 'Marshal')})
for l, v in PURSE.items():
    C({'id': l, 'kind': 'tile', 'size': [LOOT, LOOT], 'back': '💰', 'color': '#e9d9a8', 'value': str(v),
       'label': T('Bourse', 'Purse')})
for l in ('j-1', 'j-2'):
    C({'id': l, 'kind': 'token', 'shape': 'diamond', 'size': [LOOT + 2, LOOT + 2], 'color': '#d23c3c', 'value': '💎', 'label': T('Bijou', 'Jewel')})
for l in ('sb-1', 'sb-2'):
    C({'id': l, 'kind': 'tile', 'size': [30, 24], 'color': '#8a5a2b', 'value': '💼', 'label': T('Cagnotte', 'Strongbox')})

def action_fields(kind, color, big=False):
    name, icon, _ = ACT[kind]
    f = [{'id': 'band', 'x': 0, 'y': 0, 'w': 1, 'h': 0.14, 'fill': color},
         {'id': 'icon', 'x': 0.08, 'y': 0.2, 'w': 0.84, 'h': 0.5 if big else 0.62, 'fill': '#f6efdc', 'text': icon, 'size': 0.3, 'bold': True}]
    if big:
        n1, n2 = NAME2[kind]
        if not n2['fr'] or not n2['en']:
            f += [{'id': 'name', 'x': 0, 'y': 0.72, 'w': 1, 'h': 0.24, 'text': name, 'size': 0.085, 'bold': True}]
        else:
            f += [{'id': 'name', 'x': 0, 'y': 0.72, 'w': 1, 'h': 0.12, 'text': n1, 'size': 0.1, 'bold': True},
                  {'id': 'name2', 'x': 0, 'y': 0.84, 'w': 1, 'h': 0.12, 'text': nz(n2), 'size': 0.1, 'bold': True}]
    else:
        f += [{'id': 'foot', 'x': 0, 'y': 0.86, 'w': 1, 'h': 0.14, 'fill': color}]
    return f
for p in P:
    for c in act_cards(p):
        C({'id': c, 'kind': 'card', 'size': CARD, 'owner': p, 'back': '🚂', 'fields': action_fields(kind_of(c), COLOR[p]),
           'label': ACT[kind_of(c)][0]})
def bullet_fields(color, n):
    return [{'id': 'band', 'x': 0, 'y': 0, 'w': 1, 'h': 0.14, 'fill': color},
            {'id': 'icon', 'x': 0.08, 'y': 0.2, 'w': 0.84, 'h': 0.42, 'fill': '#f6efdc', 'text': '💥', 'size': 0.24},
            {'id': 'n', 'x': 0, 'y': 0.64, 'w': 1, 'h': 0.3, 'text': n, 'size': 0.24, 'bold': True}]
for p in P:
    for n in range(1, 7):
        C({'id': f'bl-{p}-{n}', 'kind': 'card', 'size': CARD, 'owner': p, 'back': '🚂', 'fields': bullet_fields(COLOR[p], str(n)),
           'label': T(f'Balle {n}', f'Bullet {n}')})
for c in NEUTRALS:
    C({'id': c, 'kind': 'card', 'size': CARD, 'back': '🚂', 'fields': bullet_fields('#e07b24', '★'), 'label': T('Balle neutre', 'Neutral Bullet')})
for p in P:
    ch = CHAR[p]
    C({'id': f'ch-{p}', 'kind': 'card', 'size': CARD, 'owner': p, 'back': '1000 $',
       'fields': [{'id': 'name', 'x': 0, 'y': 0, 'w': 1, 'h': 0.2, 'fill': COLOR[p], 'color': '#fff', 'text': ch, 'size': 0.13, 'bold': True},
                  {'id': 'icon', 'x': 0.1, 'y': 0.28, 'w': 0.8, 'h': 0.62, 'fill': '#f6efdc', 'text': CHAR_ICON[ch], 'size': 0.26, 'bold': True}],
       'label': T('Carte Personnage', 'Character card')})
C({'id': 'first', 'kind': 'token', 'size': [26, 26], 'color': '#d8a31a', 'value': '1', 'label': T('Premier Joueur', 'First Player')})

# Cartes Manche : une case par tour de table, puis l'événement [s1 p.5]
TURN_ICON = {'n': ('👁', '#f6efdc', '#1d1d1d'), 't': ('◠', '#2b2b2b', '#ffffff'), 'a': ('⏩', '#f6efdc', '#1d1d1d'), 's': ('↺', '#f6efdc', '#1d1d1d')}
EVENTS = {
    'angry': (T('Marshal', 'Angry'), T('en colère', 'Marshal')),
    'swivel': (T('Potence', 'Swivel'), T('tournante', 'Arm')),
    'braking': (T('Freinage', 'Braking'), T('', '')),
    'takeall': (T('Prenez', 'Take'), T('tout !', 'It All!')),
    'rebellion': (T('Rébellion des', "Passengers'"), T('passagers', 'Rebellion')),
    'pickpocket': (T('Vol', 'Pick-'), T('à la tire', 'pocketing')),
    'revenge': (T('Vengeance', "Marshal's"), T('du Marshal', 'Revenge')),
    'hostage': (T("Prise d'otage", 'Hostage-Taking'), T('du conducteur', 'of the Conductor')),
}
def round_fields(turns, event, station=False):
    f, x = [], 0.03
    for i, t in enumerate(turns):
        icon, fill, col = TURN_ICON[t]
        w = 0.2 if t == 'a' else 0.12
        f.append({'id': f't{i}', 'x': x, 'y': 0.08, 'w': w, 'h': 0.42, 'fill': fill, 'color': col, 'text': icon, 'size': 0.22, 'bold': True})
        x += w + 0.02
    e1, e2 = EVENTS[event]
    if e2['fr'] and e2['en']:
        f += [{'id': 'event', 'x': 0.68, 'y': 0.08, 'w': 0.3, 'h': 0.21, 'fill': '#fff4d6', 'text': e1, 'size': 0.11, 'bold': True},
              {'id': 'event2', 'x': 0.68, 'y': 0.29, 'w': 0.3, 'h': 0.21, 'fill': '#fff4d6', 'text': e2, 'size': 0.11, 'bold': True}]
    else:
        f += [{'id': 'event', 'x': 0.68, 'y': 0.08, 'w': 0.3, 'h': 0.42, 'fill': '#fff4d6', 'text': T((e1['fr'] + ' ' + e2['fr']).strip(), (e1['en'] + ' ' + e2['en']).strip()), 'size': 0.11, 'bold': True}]
    f += [
          {'id': 'art', 'x': 0, 'y': 0.58, 'w': 1, 'h': 0.42, 'fill': '#7a3b22' if station else '#b8c46a', 'color': '#fff' if station else '#1d1d1d',
           'text': T('Arrivée en gare', 'Train Station') if station else T('Carte Manche 2-4', 'Round card 2-4'), 'size': 0.14, 'bold': True}]
    return f
RW, RH = 300, 120
ROUND_CARDS = {'rc-1': ('nnts', 'angry'), 'rc-2': ('nnnn', 'braking'), 'rc-3': ('ntan', 'takeall'), 'rc-4': ('nnnnn', 'rebellion')}
for rid, (turns, ev) in ROUND_CARDS.items():
    C({'id': rid, 'kind': 'tile', 'size': [RW, RH], 'back': '🚂', 'fields': round_fields(turns, ev), 'label': T('Carte Manche', 'Round card')})
C({'id': 'rc-st', 'kind': 'tile', 'size': [RW, RH], 'back': '🚂', 'fields': round_fields('nntn', 'revenge', True), 'label': T('Arrivée en gare', 'Train Station')})

# ---- vitrine
C({'id': 'cat-bg', 'kind': 'tile', 'size': [BOARD_W, BOARD_H], 'fields': [{'id': 'bg', 'x': 0, 'y': 0, 'w': 1, 'h': 1, 'fill': '#1f2433'}]})
def info_tile(id, title, l1, l2, w=500, h=100, color='#f3ead2', head='#d8a31a', head_text='#1d1d1d'):
    return C({'id': id, 'kind': 'tile', 'size': [w, h], 'fields': [
        {'id': 'name', 'x': 0, 'y': 0, 'w': 1, 'h': 0.34, 'fill': head, 'color': head_text, 'text': title, 'size': 0.2, 'bold': True},
        {'id': 'l1', 'x': 0, 'y': 0.34, 'w': 1, 'h': 0.33, 'fill': color, 'text': l1, 'size': 0.17},
        {'id': 'l2', 'x': 0, 'y': 0.67, 'w': 1, 'h': 0.33, 'fill': color, 'text': l2, 'size': 0.17}]})
for k in ACT:
    C({'id': f'cat-a-{k}', 'kind': 'card', 'size': CARD, 'fields': action_fields(k, '#c9a227', big=True), 'label': ACT[k][0]})
C({'id': 'cat-rc', 'kind': 'tile', 'size': [RW, RH], 'fields': round_fields('ntan', 'takeall'), 'label': T('Carte Manche', 'Round card')})
EV_TXT = {
    'angry': (T('Marshal en colère', 'Angry Marshal'), T('Chaque bandit sur le toit du wagon du Marshal', "Each bandit on the roof of the Marshal's car"),
              T("reçoit une Balle neutre. Puis le Marshal recule d'un wagon.", 'takes a Neutral Bullet. Then the Marshal moves back one car.')),
    'swivel': (T('Potence tournante', 'Swivel Arm'), T('Tous les bandits sur un toit', 'All bandits on a roof'),
               T('vont sur le toit du Wagon de queue.', 'go to the roof of the caboose.')),
    'braking': (T('Freinage', 'Braking'), T("Tous les bandits sur un toit avancent d'un wagon", 'All bandits on a roof move one car'),
                T('vers la Locomotive.', 'toward the locomotive.')),
    'takeall': (T('Prenez tout !', 'Take It All!'), T('La deuxième Cagnotte est posée', 'The second Strongbox is placed'),
                T("à l'intérieur du wagon du Marshal.", "inside the Marshal's car.")),
    'rebellion': (T('Rébellion des passagers', "Passengers' Rebellion"), T("Chaque bandit à l'intérieur d'un wagon", 'Each bandit inside a car'),
                  T('reçoit une Balle neutre.', 'takes a Neutral Bullet.')),
    'pickpocket': (T('Vol à la tire', 'Pickpocketing'), T('Un bandit seul sur sa position', 'A bandit alone on their spot'),
                   T("peut y prendre une Bourse, s'il y en a une.", 'may take a Purse there, if there is one.')),
    'revenge': (T('Vengeance du Marshal', "Marshal's Revenge"), T('Chaque bandit sur le toit du wagon du Marshal', "Each bandit on the roof of the Marshal's car"),
                T('perd sa Bourse de plus faible valeur.', 'loses their lowest-value Purse.')),
    'hostage': (T("Prise d'otage du conducteur", 'Hostage-Taking of the Conductor'), T('Chaque bandit dans la Locomotive', 'Each bandit in or on the locomotive'),
                T('ou sur son toit gagne 250 $.', 'earns $250.')),
}
for k, (t, l1, l2) in EV_TXT.items():
    info_tile(f'cat-e-{k}', t, l1, l2, head='#e8c25a' if k in ('pickpocket', 'revenge', 'hostage') else '#b8c46a')
PW_TXT = {
    'Doc': (T('Doc', 'Doc'), T('Tire sept cartes au lieu de six', 'Draws seven cards instead of six'), T('en début de manche.', 'at the start of each round.')),
    'Ghost': (T('Ghost', 'Ghost'), T('Au premier tour de chaque manche, peut poser', 'On the first turn of each round, may play'), T('sa carte face cachée.', 'his card face down.')),
    'Cheyenne': (T('Cheyenne', 'Cheyenne'), T("Quand son Coup de poing fait tomber", 'When her Punch knocks loose'), T('une Bourse, elle peut la garder.', 'a Purse, she may keep it.')),
    'Tuco': (T('Tuco', 'Tuco'), T('Peut tirer à travers le toit sur un bandit', 'May fire through the roof at a bandit'), T("de son wagon, à l'autre étage.", 'in his car, on the other floor.')),
    'Django': (T('Django', 'Django'), T("Son Tir repousse la cible d'un wagon,", 'His shot pushes the target one car away,'), T('dans le sens du tir.', 'in the direction of the shot.')),
    'Belle': (T('Belle', 'Belle'), T("Ne peut pas être la cible d'un Tir ou d'un", "Can't be targeted by Fire or Punch"), T("Coup de poing si un autre bandit peut l'être.", 'if another bandit can be.')),
}
for k, (t, l1, l2) in PW_TXT.items():
    info_tile(f'cat-pw-{k.lower()}', t, l1, l2, head=CHAR_COLOR[k], head_text='#1d1d1d' if k == 'Ghost' else '#ffffff')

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

def H(items): return [h if isinstance(h, dict) else {'target': h} for h in items]
def D(t): return {'target': t, 'style': 'danger'}

def step(id, chapter, fr, en, refs=None, section=None, title=None, state=None, beats=(), hl=(), camera=None,
         callouts=(), arrows=(), sequence=None):
    """state : état complet du temps 0 ; beats : [(phrase fr, phrase en, état complet ou None, mises en valeur, end, sequence, bulles)]."""
    global cur
    s = {'id': id, 'chapter': chapter}
    if section: s['section'] = section
    if title: s['title'] = title
    s['narration'] = T(fr, en)
    before = cur
    if state is not None:
        cur = copy.deepcopy(state)
        if not steps: s['state'] = copy.deepcopy(state)
        else:
            d = diff(before, cur)
            if d: s['delta'] = d
    if sequence: s['sequence'] = sequence
    if hl: s['highlight'] = H(hl)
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
        if ch is not None: cur = copy.deepcopy(ch)
        moved = list(diff(prev, cur))
        lead = bs[-1] if bs else None
        # Geste en fin de phrase : on allume d'abord, au début de la même phrase, la pièce, son origine et sa destination.
        if end and moved and fr.index(bfr) > 0 and en.index(ben) > 0 and not (lead and lead['at'] == T(bfr, ben) and not lead.get('end')):
            changed_zone = [k for k in moved if (prev.get(k) or {}).get('zone') != (cur.get(k) or {}).get('zone')]
            lit = [k for k in (moved if len(moved) <= 4 else []) if k in prev]
            origins = {prev[k]['zone'] for k in lit if prev[k].get('zone')}
            dests = [cur[k]['zone'] for k in changed_zone if k in cur]
            pre = [h for h in (bhl or []) if (h['target'] if isinstance(h, dict) else h) not in origins - set(dests)]
            pre += lit
            pre += dests if lit else [z for k in changed_zone for z in
                                      [z for z in {(prev.get(k) or {}).get('zone'), (cur.get(k) or {}).get('zone')} if z]]
            seen = []
            for h in pre:
                key = h['target'] if isinstance(h, dict) else h
                if key not in [x['target'] if isinstance(x, dict) else x for x in seen]: seen.append(h)
            pre_hl = H(seen)
            def sent_end(text, i):
                m = re.compile(r'[.!?…]["»”]?\s+').search(text, i)
                return m.end() if m else len(text)
            if lead and lead.get('end') and all(sent_end(tx, tx.index(lead['at'][l])) == tx.index(x) for tx, x, l in ((fr, bfr, 'fr'), (en, ben, 'en'))):
                lead['highlight'] = dedupe(pre_hl, prev)
                lead.pop('callouts', None)
            else:
                bs.append({'at': T(bfr, ben), 'highlight': dedupe(pre_hl, prev)})
        def sent_end2(text, i):
            m = re.compile(r'[.!?…]["»”]?\s+').search(text, i)
            return m.end() if m else len(text)
        # Mise en valeur au début d'une phrase qui commence quand le geste précédent finit : même instant, on la met dans ce geste.
        if not (end and moved) and lead and lead.get('end') and all(
                sent_end2(tx, tx.index(lead['at'][l])) == tx.index(x) for tx, x, l in ((fr, bfr, 'fr'), (en, ben, 'en'))):
            if bhl is not None: lead['highlight'] = dedupe(H(bhl), cur)
            if bco: lead['callouts'] = bco
            continue
        bb = {'at': T(bfr, ben)}
        if end and moved: bb['end'] = True
        d = diff(prev, cur)
        if d: bb['delta'] = d
        if seq: bb['sequence'] = seq
        if bhl is not None: bb['highlight'] = dedupe(H(bhl), cur)
        if bco: bb['callouts'] = bco
        bs.append(bb)
    if bs: s['beats'] = bs
    if chapter != 'goal': s['sourceRefs'] = refs or ['s1#p3']
    assert len(fr) < 320 and len(en) < 320, (id, len(fr), len(en))
    assert ':' not in fr and ':' not in en, (id, 'deux-points dans la narration')
    steps.append(s)
    return s

def CO(target, fr, en, position='bottom', offset=None):
    c = {'target': target, 'text': T(fr, en), 'position': position}
    if offset: c['offset'] = offset
    return c

# ================================================================ mise en place (rejouée)
G = Game()
def setup_train(g):
    for l, car in [('pu-1', 0), ('j-1', 0), ('pu-2', 1), ('pu-3', 1), ('j-2', 1), ('pu-4', 2), ('pu-5', 2), ('pu-6', 2)]:
        g.loot[l] = ('t', car, 'in')
def setup_loco(g):
    g.marshal = LOCO; g.loot['sb-1'] = ('t', LOCO, 'in'); g.sb2 = True; g.neutral = list(NEUTRALS)
# Ordre des pioches (du dessous vers le dessus) : la main de départ d'Alice est le dessus de sa pioche.
DECK0 = {
    'p1': ['a-p1-fire1', 'a-p1-fire2', 'a-p1-move2',
           'a-p1-punch1', 'a-p1-rob2', 'a-p1-rob1', 'a-p1-floor2', 'a-p1-marshal1', 'a-p1-move1', 'a-p1-floor1'],
    'p2': ['a-p2-rob2', 'a-p2-fire2', 'a-p2-move2', 'a-p2-marshal1',
           'a-p2-punch1', 'a-p2-move1', 'a-p2-floor2', 'a-p2-fire1', 'a-p2-floor1', 'a-p2-rob1'],
    'p3': ['a-p3-fire2', 'a-p3-move2', 'a-p3-punch1', 'a-p3-move1',
           'a-p3-marshal1', 'a-p3-floor2', 'a-p3-fire1', 'a-p3-rob2', 'a-p3-rob1', 'a-p3-floor1'],
}
for p in P: assert sorted(DECK0[p]) == sorted(act_cards(p))
def setup_players(g):
    for p in P:
        g.deck[p] = list(DECK0[p]); g.barrel[p] = [f'bl-{p}-{n}' for n in range(1, 7)]; g.loot[f's-{p}'] = ('p', p)
    g.char_on = True
def setup_rounds(g): g.rounds = ['rc-st', 'rc-4', 'rc-3', 'rc-2', 'rc-1']
def setup_start(g):
    g.first = 'p1'
    g.pos = {'p1': [0, 'in'], 'p2': [1, 'in'], 'p3': [0, 'in']}   # impairs : Wagon de queue ; pairs : avant-dernier wagon
for f in (setup_train, setup_loco, setup_players, setup_rounds, setup_start): f(G)
START = G.state()

# ================================================================ chapitre goal
TRAIN = ['car-0', 'car-1', 'car-2', 'car-3']
step('goal-loot', 'goal',
     "Chaque joueur incarne un bandit qui attaque un train du Far West. Celui qui finit la partie avec le butin le plus riche gagne.",
     "Each player is a bandit robbing a train in the Wild West. Whoever ends the game with the richest loot wins.",
     title=T('Le hold-up', 'The hold-up'), state=START, hl=TRAIN)
step('goal-gunslinger', 'goal',
     "Les bandits se tirent aussi dessus. Celui qui a tiré le plus de balles devient l'As de la gâchette, et gagne mille dollars de plus.",
     "The bandits also shoot at each other. Whoever fired the most bullets becomes the Gunslinger, and earns an extra thousand dollars.",
     title=T('As de la gâchette', 'Gunslinger'), hl=[f'barrel-{p}' for p in P])

# ================================================================ chapitre components
step('comp-train', 'components',
     "Le train roule vers la droite, avec la Locomotive à l'avant et le Wagon de queue à l'arrière. Chaque wagon a deux étages, l'intérieur et le toit. La Locomotive compte comme un wagon.",
     "The train runs to the right, with the locomotive at the front and the caboose at the back. Each car has two floors, the inside and the roof. The locomotive counts as a car.",
     title=T('Le train', 'The train'), refs=['s1#p2', 's1#p4'], hl=['car-3', 'car-0'],
     beats=[("Chaque wagon a deux étages", "Each car has two floors", None, ['roof-1', 'in-1'], False,
             None, [CO('roof-1', 'Toit', 'Roof', 'top', [0, 0]), CO('in-1', 'Intérieur', 'Inside', 'bottom')]),
            ("La Locomotive compte", "The locomotive counts", None, ['car-3'], False)])
step('comp-loot', 'components',
     "Le butin est posé dans les wagons. Une Bourse vaut de deux cent cinquante à cinq cents dollars, et sa valeur reste cachée. Un Bijou vaut cinq cents dollars. La Cagnotte, dans la Locomotive, vaut mille dollars.",
     "The loot lies inside the cars. A Purse is worth two hundred and fifty to five hundred dollars, and its value stays hidden. A Jewel is worth five hundred dollars. The Strongbox, in the locomotive, is worth a thousand dollars.",
     title=T('Le butin', 'Loot'), refs=['s1#p2'], hl=['in-0', 'in-1', 'in-2'],
     beats=[("Une Bourse vaut", "A Purse is worth", None, ['pu-2', 'pu-3'], False, None, [CO('pu-2', 'Bourse : 250 à 500 $', 'Purse: $250 to $500')]),
            ("Un Bijou vaut", "A Jewel is worth", None, ['j-2'], False, None, [CO('j-2', 'Bijou : 500 $', 'Jewel: $500')]),
            ("La Cagnotte, dans", "The Strongbox, in", None, ['sb-1'], False, None, [CO('sb-1', 'Cagnotte : 1000 $', 'Strongbox: $1000')])])
step('comp-domain', 'components',
     "Chaque joueur a sa pioche de dix cartes Action, toutes de sa couleur. Son barillet est une pile de six cartes Balle, et la carte du dessus indique combien de balles il lui reste. Son butin se pose sur sa carte Personnage.",
     "Each player has a deck of ten Action cards, all in their color. Their cylinder is a pile of six Bullet cards, and the top one shows how many bullets are left. Their loot sits on their Character card.",
     title=T('Le domaine du joueur', "A player's area"), refs=['s1#p2', 's3#p4'], hl=['deck-p1'],
     beats=[("Son barillet est", "Their cylinder is", None, ['barrel-p1'], False),
            ("Son butin se pose", "Their loot sits", None, ['loot-p1'], False)])

cat_pos = {f'cat-a-{k}': {'zone': 'cat', 'x': 100 + i * 165, 'y': 230, 'scale': 2.4} for i, k in enumerate(ACT)}
CAT = {**START, 'cat-bg': {'zone': 'cat', 'x': 0, 'y': 0}, **cat_pos}
step('comp-actions-move', 'components',
     "Il existe six sortes de cartes Action. Le Déplacement fait changer de wagon. Le Changement d'étage fait passer de l'intérieur au toit, ou du toit à l'intérieur. La carte Marshal déplace le Marshal.",
     "There are six kinds of Action cards. The Move card takes a bandit to another car. The Floor Change card takes them from the inside to the roof, or back down. The Marshal card moves the Marshal.",
     title=T('Se déplacer', 'Moving'), refs=['s1#p4', 's3#p4'], state=CAT, hl=list(cat_pos),
     beats=[("Le Déplacement fait", "The Move card", None, ['cat-a-move'], False),
            ("Le Changement d'étage", "The Floor Change card", None, ['cat-a-floor'], False),
            ("La carte Marshal", "The Marshal card", None, ['cat-a-marshal'], False)])
step('comp-actions-fight', 'components',
     "Le Tir donne une balle à un autre bandit. Le Braquage fait ramasser un butin. Le Coup de poing fait tomber un butin d'un bandit, puis pousse ce bandit dans un wagon voisin.",
     "The Fire card gives a bullet to another bandit. With a Robbery, a bandit picks up a piece of loot. A Punch makes a bandit drop a piece of loot, then pushes them into a neighboring car.",
     title=T('Se battre et voler', 'Fighting and robbing'), refs=['s1#p4'], hl=['cat-a-fire'],
     beats=[("Le Braquage fait", "With a Robbery", None, ['cat-a-rob'], False),
            ("Le Coup de poing", "A Punch makes", None, ['cat-a-punch'], False)])
step('comp-round', 'components',
     "Les cartes Manche forment une pile, une carte par manche. Chacune dit comment se joue la manche, et se termine par un événement. La dernière est toujours une Arrivée en gare.",
     "The Round cards form a pile, one card per round. Each one shows how the round is played, and ends with an event. The last one is always a Train Station card.",
     title=T('Cartes Manche', 'Round cards'), refs=['s1#p2', 's1#p5'], state=START, hl=['rounds'])
step('comp-marshal', 'components',
     "Le Marshal protège le train, et reste toujours à l'intérieur. Un bandit qui se retrouve à l'intérieur avec lui reçoit une Balle neutre de la réserve, puis s'enfuit sur le toit. Une Balle reçue ne sert à rien et encombre la main de la victime.",
     "The Marshal guards the train, and always stays inside. A bandit who ends up inside with him takes a Neutral Bullet from the supply, then flees to the roof. A bullet that hits a bandit is useless and just clogs up their hand.",
     title=T('Le Marshal', 'The Marshal'), refs=['s1#p2', 's1#p4'], hl=['marshal'],
     beats=[("Un bandit qui se retrouve", "A bandit who ends up", None, [NEUTRALS[-1], 'roof-3'], False),
            ("Une Balle reçue", "A bullet that hits", None, ['hand-p1', 'deck-p1'], False)])

# ================================================================ chapitre setup
g = Game()
EMPTY = g.state()
step('setup-train', 'setup',
     "Le train compte autant de wagons que de joueurs, de trois à six, plus la Locomotive. À trois joueurs, il y a donc trois wagons. Chaque wagon reçoit le butin indiqué sur son plancher, les Bourses face cachée.",
     "The train has as many cars as there are players, from three to six, plus the locomotive. With three players, that means three cars. Each car gets the loot printed on its floorboards, with Purses face down.",
     title=T('Le train', 'The train'), refs=['s1#p2'], state=EMPTY, hl=TRAIN[:3],
     beats=[("Chaque wagon reçoit", "Each car gets", (setup_train(g), g.state())[1], ['in-0', 'in-1', 'in-2'])])
setup_loco(g)
step('setup-loco', 'setup',
     "Le Marshal et une Cagnotte vont dans la Locomotive. La deuxième Cagnotte et les Balles neutres restent dans la réserve.",
     "The Marshal and one Strongbox go into the locomotive. The second Strongbox and the Neutral Bullets stay in the supply.",
     title=T('Le Marshal', 'The Marshal'), refs=['s1#p2'], hl=['in-3'],
     beats=[("Le Marshal et une", "The Marshal and one", {**cur, 'marshal': g.state()['marshal'], 'sb-1': g.state()['sb-1']}, ['in-3']),
            ("La deuxième Cagnotte", "The second Strongbox", g.state(), ['reserve'])])
setup_players(g)
step('setup-players', 'setup',
     "Chaque joueur prend un bandit et pose devant lui sa carte Personnage, son barillet plein et ses dix cartes Action mélangées. Il reçoit aussi une Bourse de deux cent cinquante dollars.",
     "Each player takes a bandit and places their Character card, their full cylinder and their ten shuffled Action cards in front of them. They also get a Purse worth two hundred and fifty dollars.",
     title=T('Les bandits', 'The bandits'), refs=['s1#p2'], hl=['dom-p1', 'dom-p2', 'dom-p3'],
     beats=[("Chaque joueur prend", "Each player takes", {k: v for k, v in g.state().items() if not k.startswith('s-p')}, ['dom-p1', 'dom-p2', 'dom-p3']),
            ("Il reçoit aussi", "They also get", g.state(), ['loot-p1', 'loot-p2', 'loot-p3'])])
step('setup-bandits', 'setup',
     "Chaque bandit a sa couleur, celle de son pion, de ses cartes et de ses Balles. Alice joue Doc, en bleu, qui prend une carte de plus en main. Bruno joue Django, en noir, dont les Tirs repoussent la cible. Chloé joue Belle, en violet, qu'on ne peut pas viser tant qu'un autre bandit peut l'être.",
     "Each bandit has a color, used for their pawn, their cards and their Bullets. Alice plays Doc, in blue, who draws an extra card. Bruno plays Django, in black, whose shots push the target one car away. Chloé plays Belle, in purple, who is safe as long as another bandit can be targeted.",
     title=T('Les trois bandits', 'The three bandits'), refs=['s1#p2', 's1#p5'], hl=['dom-p1', 'dom-p2', 'dom-p3'],
     beats=[("Alice joue Doc", "Alice plays Doc", None, ['ch-p1', 'deck-p1'], False),
            ("Bruno joue Django", "Bruno plays Django", None, ['ch-p2', 'deck-p2'], False),
            ("Chloé joue Belle", "Chloé plays Belle", None, ['ch-p3', 'deck-p3'], False)])
setup_rounds(g)
step('setup-rounds', 'setup',
     "On tire au hasard quatre cartes Manche et une carte Arrivée en gare. On pose les quatre cartes Manche par-dessus l'Arrivée en gare, qui sera jouée en dernier.",
     "Four random Round cards and one Train Station card are drawn. The four Round cards go on top of the Train Station card, which will be played last.",
     title=T('Cartes Manche', 'Round cards'), refs=['s1#p2'], hl=['rounds'],
     beats=[("On pose les quatre", "The four Round cards", g.state(), ['rounds'])])
setup_start(g)
assert g.state() == START
step('setup-start', 'setup',
     "Le Premier Joueur est tiré au hasard, ici Alice. Les joueurs impairs, en comptant à partir d'Alice, partent de l'intérieur du Wagon de queue. Les joueurs pairs partent du wagon juste devant.",
     "The First Player is chosen at random, here Alice. Odd-numbered players, counting Alice as first, start inside the caboose. Even-numbered players start in the car just ahead.",
     title=T('Départ', 'Starting spots'), refs=['s1#p2'], hl=['dom-p1'],
     beats=[("Le Premier Joueur est", "The First Player is", {**cur, 'first': START['first']}, ['dom-p1']),
            ("Les joueurs impairs", "Odd-numbered players", {**cur, 'first': START['first'], 'b-p1': START['b-p1'], 'b-p3': START['b-p3']}, ['in-0']),
            ("Les joueurs pairs", "Even-numbered players", START, ['in-1'])])

# ================================================================ chapitre turn
g = Game()
for f in (setup_train, setup_loco, setup_players, setup_rounds, setup_start): f(g)
step('turn-structure', 'turn',
     "Une partie dure cinq manches, et chaque manche a deux phases. D'abord le Plan, où chacun pose à son tour une carte Action sur une pile commune. Puis l'Action, où l'on joue ces cartes dans l'ordre où elles ont été posées.",
     "A game lasts five rounds, and each round has two phases. First comes Schemin', where everyone takes turns placing an Action card on a common deck. Then comes Stealin', where those cards are carried out in the order they were placed.",
     title=T('Manches et phases', 'Rounds and phases'), section='round', refs=['s1#p3'], hl=['rounds'],
     beats=[("D'abord le Plan", "First comes Schemin'", None, ['hand-p1', 'pile'], False),
            ("Puis l'Action", "Then comes Stealin'", None, ['pile', 'car-0', 'car-1', 'car-2', 'car-3'], False)])
g.draw('p2', 6); g.draw('p3', 6); g.draw('p1', 6)
s6 = g.state(); g.draw('p1', 1); s7 = g.state()
step('turn-deal', 'turn',
     "En début de manche, chaque joueur mélange sa pioche et en tire six cartes. Alice joue Doc, qui a le droit d'en tirer sept. Les mains restent secrètes, mais ici on regarde celle d'Alice.",
     "At the start of a round, each player shuffles their deck and draws six cards. Alice plays Doc, who gets to draw seven. Hands are kept secret, but here Alice's hand is shown.",
     title=T('Tirer sa main', 'Drawing a hand'), section='round', refs=['s1#p3', 's1#p5'], hl=['deck-p1', 'deck-p2', 'deck-p3'],
     beats=[("En début de manche", "At the start of a round", s6, ['hand-p1', 'hand-p2', 'hand-p3']),
            ("Alice joue Doc", "Alice plays Doc", s7, ['hand-p1'])])
g.round = g.rounds.pop()
step('turn-reveal', 'turn',
     "Alice est Premier Joueur. Elle retourne la carte Manche du dessus.",
     "Alice is the First Player. She turns over the top Round card.",
     title=T('La carte Manche', 'The Round card'), section='round', refs=['s1#p3'], hl=['first'],
     beats=[("Elle retourne", "She turns over", g.state(), ['round'])])
step('plan-types', 'turn',
     "La carte Manche a une case par tour de table. Une case claire veut dire que les cartes se posent face visible. Une case sombre est un Tunnel, où on les pose face cachée. La flèche circulaire annonce un Aiguillage, et ce tour-là se joue dans l'autre sens.",
     "The Round card has one box per turn. A light box means cards are played face up. A dark box is a Tunnel, where they are played face down. The circular arrow is a Switching turn, played in the opposite direction.",
     title=T('Types de tours', 'Kinds of turns'), section='plan', refs=['s1#p5'], hl=['rc-1:t0', 'rc-1:t1', 'rc-1:t2', 'rc-1:t3'],
     beats=[("Une case claire", "A light box", None, ['rc-1:t0', 'rc-1:t1'], False, None, [CO('rc-1:t0', 'Normal', 'Normal', 'bottom', [20, 60])]),
            ("Une case sombre", "A dark box", None, ['rc-1:t2'], False, None, [CO('rc-1:t2', 'Tunnel', 'Tunnel', 'bottom', [0, 60])]),
            ("La flèche circulaire", "The circular arrow", None, ['rc-1:t3'], False, None, [CO('rc-1:t3', 'Aiguillage', 'Switching', 'bottom', [0, 60])])])
step('plan-choice', 'turn',
     "Pendant le Plan, chacun joue à son tour en commençant par le Premier Joueur. Il pose une carte de sa main sur la pile commune, ou bien il pioche trois cartes. Rien ne bouge encore dans le train.",
     "During Schemin', players take turns starting with the First Player. On their turn, a player either places a card from their hand on the common deck, or draws three cards. Nothing moves in the train yet.",
     title=T('Poser ou piocher', 'Play or draw'), section='plan', refs=['s1#p3'], hl=['first'],
     beats=[("Il pose une carte", "On their turn", None, ['hand-p1', 'pile', 'deck-p1'], False),
            ("Rien ne bouge", "Nothing moves", None, TRAIN, False)])

def plan_turn(id, title, fr, en, plays, intro_hl, refs=None):
    """plays : [(joueurs, action ou None pour piocher 3, face visible, phrase fr, phrase en)] ; plusieurs joueurs = un même geste."""
    beats = []
    for ps, kind, face, bfr, ben in plays:
        cards = []
        for p in ps.split(','):
            p, _, k = p.partition(':'); k = k or kind     # 'p2:fire,p3:move' : une carte différente par joueur
            if k: cards.append(g.play(p, k, face))
            else: g.draw(p, 3)
        who = [x.split(':')[0] for x in ps.split(',')]
        hl = [f'hand-{p}' for p in who] + (['pile'] if cards else [f'deck-{p}' for p in who])
        beats.append((bfr, ben, g.state(), hl, True, [[c] for c in cards] if len(cards) > 1 else None))
    step(id, 'turn', fr, en, title=title, section='plan', refs=refs or ['s1#p3', 's1#p5'], hl=intro_hl, beats=beats)

plan_turn('plan-t1', T('1er tour', 'Turn 1'),
          "Le premier tour se joue face visible. Alice pose un Changement d'étage. Bruno pose un Braquage. Chloé pose elle aussi un Changement d'étage.",
          "The first turn is played face up. Alice places a Floor Change card. Bruno places a Robbery card. Chloé also places a Floor Change card.",
          [('p1', 'floor', True, "Alice pose", "Alice places"), ('p2', 'rob', True, "Bruno pose", "Bruno places"),
           ('p3', 'floor', True, "Chloé pose", "Chloé also")], ['rc-1:t0'])
plan_turn('plan-t2', T('2e tour', 'Turn 2'),
          "Le deuxième tour se joue aussi face visible. Alice pose un Déplacement. Bruno pose un Changement d'étage. Chloé n'a pas les cartes qu'elle voudrait, alors elle choisit de piocher trois cartes.",
          "The second turn is also face up. Alice places a Move card. Bruno places a Floor Change card. Chloé doesn't have the cards she wants, so she chooses to draw three cards.",
          [('p1', 'move', True, "Alice pose", "Alice places"), ('p2', 'floor', True, "Bruno pose", "Bruno places"),
           ('p3', None, False, "Chloé n'a pas", "Chloé doesn't")], ['rc-1:t1'])
plan_turn('plan-t3', T('3e tour : Tunnel', 'Turn 3: Tunnel'),
          "Le troisième tour est un Tunnel, donc les cartes se posent face cachée. Alice pose sa carte Marshal. Bruno et Chloé posent chacun une carte que personne ne voit.",
          "The third turn is a Tunnel, so cards are placed face down. Alice places her Marshal card. Bruno and Chloé each place a card that nobody can see.",
          [('p1', 'marshal', False, "Alice pose", "Alice places"), ('p2:fire,p3:move', None, False, "Bruno et Chloé", "Bruno and Chloé")], ['rc-1:t2'])
plan_turn('plan-t4', T('4e tour : Aiguillage', 'Turn 4: Switching'),
          "Le quatrième tour est un Aiguillage. Alice commence, puis on tourne dans l'autre sens, et Chloé joue avant Bruno. Alice pose un Changement d'étage. Chloé pose un Coup de poing. Bruno pose un Changement d'étage.",
          "The fourth turn is a Switching turn. Alice goes first, then play goes the other way round, so Chloé plays before Bruno. Alice places a Floor Change card. Chloé places a Punch card. Bruno places a Floor Change card.",
          [('p1', 'floor', True, "Alice pose", "Alice places"), ('p3', 'punch', True, "Chloé pose", "Chloé places"),
           ('p2', 'floor', True, "Bruno pose", "Bruno places")], ['rc-1:t3'], refs=['s1#p3', 's1#p5', 's2#p5'])
assert len(g.pile) == 11 and [c[0] for c in g.pile] == [
    'a-p1-floor1', 'a-p2-rob1', 'a-p3-floor1', 'a-p1-move1', 'a-p2-floor1', 'a-p1-marshal1', 'a-p2-fire1', 'a-p3-move1',
    'a-p1-floor2', 'a-p3-punch1', 'a-p2-floor2'], [c[0] for c in g.pile]
for p in P:
    g.deck[p] += g.hand[p]; g.hand[p] = []
step('plan-end', 'turn',
     "Le Plan est fini. Chacun remet sur sa pioche les cartes qui lui restent en main. Comme seule la carte du dessus de la pile commune est visible, il fallait retenir ce que les autres avaient posé.",
     "Schemin' is over. Everyone puts the cards left in their hand back on top of their deck. In the common deck, only the top card shows, so players had to remember what the others played.",
     title=T('Fin du Plan', "End of Schemin'"), section='plan', refs=['s1#p3'], hl=['rc-1'],
     beats=[("Chacun remet", "Everyone puts", g.state(), ['deck-p1', 'deck-p2', 'deck-p3']),
            ("Comme seule la carte", "In the common deck", None, ['pile'], False)])

# ---- phase d'Action
g.turned = True
step('action-flip', 'turn',
     "Au début de l'Action, Alice retourne la pile commune d'un bloc. La première carte posée se retrouve ainsi sur le dessus. On retourne les cartes une par une, et chaque action est obligatoire si elle est possible.",
     "At the start of Stealin', Alice flips the common deck over in one go. The first card placed is now on top. Cards are turned over one by one, and every action must be carried out if possible.",
     title=T("L'Action", "Stealin'"), section='action', refs=['s1#p3'], hl=['pile'],
     beats=[("Au début de l'Action", "At the start of Stealin'", g.state(), ['pile']),
            ("On retourne les cartes", "Cards are turned", None, ['pile', 'played'], False)])

def act(id, title, fr, en, card_fr, card_en, effects, refs=None, check=True, reveal=True, back=True, hl_more=()):
    """Une carte de la pile : retournée à la fin de la phrase card_fr (si reveal), puis ses effets
    [(phrase fr, phrase en, fonction, mises en valeur, bulles)] ; elle retourne sur la pioche de son propriétaire avec le dernier geste."""
    beats = []
    if reveal:
        card = g.reveal()
        beats.append((card_fr, card_en, g.state(), [card, 'played']))
    card = g.played; p = card.split('-')[1]
    for k, (bfr, ben, fn, bhl, *co) in enumerate(effects):
        before = g.state()
        if fn: fn()
        last = k == len(effects) - 1
        seq = None
        if last and back:
            moved = [x for x in diff(before, g.state())]
            g.resolve()
            seq = [moved, [card]] if moved else None
        beats.append((bfr, ben, g.state(), bhl, bool(fn) or (last and back), seq, co[0] if co else None))
    hl0 = ([f'b-{p}'] if reveal else [card, f'b-{p}']) + list(hl_more)
    step(id, 'turn', fr, en, title=title, section='action', refs=refs or ['s1#p3', 's1#p4'], hl=hl0 + (['pile'] if reveal else []), beats=beats)
    if check: g.check()

act('action-1', T('Alice monte', 'Alice climbs up'),
    "On retourne la première carte, le Changement d'étage d'Alice. Elle monte sur le toit du Wagon de queue.",
    "The first card turned over is Alice's Floor Change. She climbs onto the roof of the caboose.",
    "On retourne la première", "The first card", [("Elle monte", "She climbs", lambda: g.floor('p1'), ['b-p1', 'roof-0'])])
act('action-2', T('Bruno braque', 'Bruno robs'),
    "Puis vient le Braquage de Bruno. Il ramasse un butin à sa position, à l'intérieur du wagon 2. Il choisit le Bijou et le pose sur sa carte Personnage.",
    "Next comes Bruno's Robbery. He picks up loot from his own spot, inside car 2. He chooses the Jewel and puts it on his Character card.",
    "Puis vient", "Next comes", [
        ("Il ramasse", "He picks up", None, ['b-p2', 'in-1']),
        ("Il choisit le Bijou", "He chooses the Jewel", lambda: g.rob('p2', 'j-2'), ['j-2', 'loot-p2'])], refs=['s1#p4'])
act('action-3', T('Chloé monte', 'Chloé climbs up'),
    "Voici le Changement d'étage de Chloé. Elle monte elle aussi sur le toit du Wagon de queue, à côté d'Alice.",
    "Here is Chloé's Floor Change. She too climbs onto the roof of the caboose, next to Alice.",
    "Voici le Changement", "Here is Chloé's", [("Elle monte", "She too climbs", lambda: g.floor('p3'), ['b-p3', 'roof-0'])])
act('action-4', T('Alice sur les toits', 'Alice on the roofs'),
    "Puis le Déplacement d'Alice. À l'intérieur, on ne se déplace que d'un wagon, mais sur le toit on peut aller jusqu'à trois wagons plus loin. Alice avance de deux wagons, jusqu'au toit du wagon 3.",
    "Then comes Alice's Move. Inside, a bandit moves just one car, but on the roof they can go up to three cars away. Alice moves forward two cars, onto the roof of car 3.",
    "Puis le Déplacement", "Then comes Alice's", [
        ("À l'intérieur, on ne", "Inside, a bandit", None, ['b-p1', 'roof-1', 'roof-2', 'roof-3']),
        ("Alice avance", "Alice moves", lambda: g.move('p1', 2), ['b-p1', 'roof-2'])], refs=['s1#p4'])
act('action-5', T('Bruno monte', 'Bruno climbs up'),
    "Vient ensuite le Changement d'étage de Bruno. Il monte sur le toit du wagon 2.",
    "Next comes Bruno's Floor Change. He climbs onto the roof of car 2.",
    "Vient ensuite", "Next comes", [("Il monte", "He climbs", lambda: g.floor('p2'), ['b-p2', 'roof-1'])])
act('action-6', T('Le Marshal recule', 'The Marshal moves'),
    "La carte suivante, posée pendant le Tunnel, est la carte Marshal d'Alice. Alice compte descendre dans la Locomotive, alors elle en éloigne le Marshal, qui recule dans le wagon 3, toujours à l'intérieur.",
    "The next card, played during the Tunnel, is Alice's Marshal card. Alice plans to climb down into the locomotive, so she sends the Marshal back into car 3, where he stays inside as always.",
    "La carte suivante", "The next card", [
        ("Alice compte", "Alice plans", lambda: g.move_marshal(2), ['marshal', 'in-2'])], refs=['s1#p4'])
assert g.targets('p2') == ['p1'] and set(g.targets('p1')) == {'p2'}
act('action-7', T('Bruno vise', 'Bruno takes aim'),
    "Voici le Tir de Bruno, depuis le toit du wagon 2. Sur les toits, on vise le premier bandit de chaque côté, à n'importe quelle distance. Bruno voit Chloé et Alice, mais Chloé joue Belle, qu'on ne peut pas viser si un autre bandit peut l'être.",
    "Next comes Bruno's Fire card, played from the roof of car 2. On the roofs, a bandit can target the nearest bandit on either side, at any distance. Bruno can see Chloé and Alice, but Chloé plays Belle, who can't be targeted if another bandit can be.",
    "Voici le Tir", "Next comes Bruno's", [
        ("Sur les toits", "On the roofs", None, ['b-p2', 'roof-0', 'roof-2', 'roof-3']),
        ("Bruno voit", "Bruno can see", None, ['b-p2', D('b-p3'), 'b-p1'],
         [CO('b-p3', 'Belle : protégée', 'Belle: protected', 'bottom', [0, 14])])], back=False, refs=['s1#p4', 's1#p5'])
act('action-7b', T('Django tire', 'Django fires'),
    "Bruno tire donc sur Alice, et Alice reçoit la carte du dessus du barillet de Bruno. Bruno joue Django, alors son Tir repousse aussi Alice d'un wagon, jusqu'au toit de la Locomotive.",
    "So Bruno fires at Alice, and gives her the top card of his cylinder. Bruno plays Django, so his shot also pushes Alice one car further, onto the roof of the locomotive.",
    None, None, [
        ("Bruno tire", "So Bruno fires", lambda: g.fire('p2', 'p1'), ['bl-p2-6', 'deck-p1']),
        ("Bruno joue Django", "Bruno plays Django", lambda: g.django_push('p2', 'p1'), ['b-p1', 'roof-3'])], reveal=False, refs=['s1#p4', 's1#p5'], hl_more=['bl-p2-6', 'b-p1'])
act('action-8', T('Chloé avance', 'Chloé moves'),
    "La carte de Chloé, posée pendant le Tunnel, est un Déplacement. Chloé avance d'un wagon sur les toits et rejoint Bruno.",
    "Chloé's card, played during the Tunnel, is a Move card. She moves forward one car along the roofs and joins Bruno.",
    "La carte de Chloé", "Chloé's card", [("Chloé avance", "She moves", lambda: g.move('p3', 1), ['b-p3', 'roof-1'])])
act('action-9', T('Alice descend', 'Alice climbs down'),
    "Vient ensuite le Changement d'étage d'Alice. Elle descend dans la Locomotive, que le Marshal a quittée, et se retrouve à côté de la Cagnotte.",
    "Next is Alice's Floor Change. She climbs down into the locomotive, which the Marshal has left, and lands right next to the Strongbox.",
    "Vient ensuite", "Next is Alice's", [("Elle descend", "She climbs down", lambda: g.floor('p1'), ['b-p1', 'in-3'])])
# Coup de poing : on vérifie la règle sur une copie, puis on le montre geste par geste.
_t = copy.deepcopy(g); _t.punch('p3', 'p2', 'j-2', 2)
act('action-10', T('Coup de poing', 'Punch'),
    "Vient ensuite le Coup de poing de Chloé, contre Bruno, qui est à la même position qu'elle. Chloé choisit de faire tomber le Bijou de Bruno sur le toit. Puis elle pousse Bruno sur le toit voisin, celui du wagon 3.",
    "Next comes Chloé's Punch, against Bruno, who shares her spot. Chloé chooses Bruno's Jewel, which drops onto the roof. Then she pushes Bruno onto the neighboring roof, on car 3.",
    "Vient ensuite le Coup", "Next comes Chloé's", [
        ("Chloé choisit de faire", "Chloé chooses Bruno's", lambda: g.loot.__setitem__('j-2', ('t', 1, 'roof')), ['j-2', 'roof-1']),
        ("Puis elle pousse", "Then she pushes", lambda: g.pos.__setitem__('p2', [2, 'roof']), ['b-p2', 'roof-2'])], refs=['s1#p4'])
assert g.loot == _t.loot and g.pos == _t.pos
act('action-11', T('Bruno et le Marshal', 'Bruno and the Marshal'),
    "La dernière carte est le Changement d'étage de Bruno. Il descend dans le wagon 3. Le Marshal y est, alors Bruno reçoit une Balle neutre et s'enfuit aussitôt sur le toit.",
    "The last card is Bruno's Floor Change. He climbs down into car 3. The Marshal is there, so Bruno takes a Neutral Bullet and flees straight back up to the roof.",
    "La dernière carte", "The last card", [
        ("Il descend", "He climbs down", lambda: g.floor('p2'), ['b-p2', 'in-2']),
        ("Le Marshal y est", "The Marshal is there", lambda: g.flee('p2'), ['b-p2', 'marshal', 'deck-p2'])], refs=['s1#p4'])
assert not g.pile and g.played is None
s_ev0 = g.state()
# ---- fin de manche : événement Marshal en colère
hit = [p for p in P if g.at(p) == (g.marshal, 'roof')]
assert hit == ['p2']
for p in hit: g.give_neutral(p)
s_ev1 = g.state()
g.move_marshal(g.marshal - 1); g.check()
step('roundend-event', 'turn',
     "La carte Manche se termine par l'événement Marshal en colère. Chaque bandit sur le toit du wagon du Marshal reçoit une Balle neutre, et ici c'est encore Bruno. Puis le Marshal recule d'un wagon vers l'arrière.",
     "The Round card ends with the Angry Marshal event. Each bandit on the roof of the Marshal's car takes a Neutral Bullet, which once again means Bruno. Then the Marshal moves back one car.",
     title=T('Événement', 'Event'), section='roundend', refs=['s1#p5'], hl=['rc-1:event', 'rc-1:event2'],
     beats=[("Chaque bandit sur", "Each bandit on", s_ev1, ['roof-2', 'deck-p2']),
            ("Puis le Marshal", "Then the Marshal", g.state(), ['marshal', 'in-1'])])
assert g.received == {'p1': 1, 'p2': 2, 'p3': 0}
g.turned = False
# Pioches mélangées : toutes les cartes face cachée, Premier Joueur à gauche
import random
rng = random.Random(7)
for p in P:
    rng.shuffle(g.deck[p])
g.up.clear()
s_shuf = g.state()
g.first = 'p2'
step('roundend-next', 'turn',
     "La manche est finie. Chacun mélange toute sa pioche, Balles reçues comprises, qui y resteront jusqu'à la fin de la partie. Le joueur à gauche d'Alice, Bruno, devient Premier Joueur pour la manche suivante.",
     "The round is over. Everyone shuffles their whole deck, including any bullets they received, which stay there until the end of the game. The player to Alice's left, Bruno, becomes First Player for the next round.",
     title=T('Manche suivante', 'Next round'), section='roundend', refs=['s1#p3'], hl=['deck-p2'],
     beats=[("Chacun mélange", "Everyone shuffles", s_shuf, ['deck-p1', 'deck-p2', 'deck-p3']),
            ("Le joueur à gauche", "The player to Alice's", g.state(), ['dom-p2'])])
assert len(g.deck['p2']) == 12 and len(g.deck['p1']) == 11 and len(g.deck['p3']) == 10 and len(g.barrel['p2']) == 5

# ================================================================ chapitre special
ROUND_STATE = g.state()
cat_rc = {**ROUND_STATE, 'cat-bg': {'zone': 'cat', 'x': 0, 'y': 0}, 'cat-rc': {'zone': 'cat', 'x': 250, 'y': 180, 'scale': 2}}
step('special-speed', 'special',
     "Sur certaines cartes Manche, une case double annonce une Accélération. À ce tour de table, chaque joueur joue deux fois de suite. Il peut poser deux cartes, piocher deux fois trois cartes, ou faire l'un puis l'autre.",
     "Some Round cards show a double box for a Speeding-Up turn. On that turn, each player plays twice in a row. They may place two cards, draw three cards twice, or do one then the other.",
     title=T('Accélération', 'Speeding-Up'), section='turns', refs=['s1#p5'], state=cat_rc, hl=['cat-rc:t2'],
     callouts=[CO('cat-rc:t2', 'Accélération', 'Speeding-Up', 'top', [0, -10])])
# Ligne de vue
gl = copy.deepcopy(g); gl.pos = {'p1': [0, 'roof'], 'p3': [1, 'roof'], 'p2': [2, 'roof']}
assert gl.targets('p1') == ['p3'] and set(gl.targets('p3')) == {'p1', 'p2'}
LOS = gl.state()
step('special-los', 'special',
     "Sur les toits, un bandit bloque la ligne de vue. Alice ne peut pas tirer sur Bruno, car Chloé est entre eux. Elle ne peut viser que Chloé. Chloé, au milieu, peut viser Alice ou Bruno.",
     "On the roofs, a bandit blocks the line of sight. Alice can't shoot Bruno, because Chloé is in the way. She can only target Chloé. Chloé, in the middle, can target either Alice or Bruno.",
     title=T('Ligne de vue', 'Line of sight'), section='fire', refs=['s1#p4'], state=LOS, hl=['roof-0', 'roof-1', 'roof-2'],
     beats=[("Alice ne peut pas", "Alice can't", None, ['b-p1', D('b-p2'), 'b-p3'], False, None,
             [CO('b-p2', 'Caché par Chloé ✗', 'Blocked by Chloé ✗', 'bottom', [0, 20])]),
            ("Elle ne peut viser", "She can only", None, ['b-p1', 'b-p3'], False, None,
             [CO('b-p3', 'Cible possible ✓', 'Possible target ✓', 'bottom', [0, 20])]),
            ("Chloé, au milieu", "Chloé, in the middle", None, ['b-p3', 'b-p1', 'b-p2'], False, None,
             [CO('b-p3', 'Vise Alice ou Bruno', 'Can target Alice or Bruno', 'bottom', [0, 20])])])
cat_e = {**LOS, 'cat-bg': {'zone': 'cat', 'x': 0, 'y': 0}}
for i, k in enumerate(['angry', 'swivel', 'braking', 'takeall', 'rebellion']):
    cat_e[f'cat-e-{k}'] = {'zone': 'cat', 'x': 300, 'y': 60 + i * 130}
step('special-events', 'special',
     "Chaque carte Manche finit par un événement, joué après l'Action. Le Marshal en colère et la Rébellion des passagers distribuent des Balles neutres. La Potence tournante et le Freinage déplacent les bandits des toits. L'événement Prenez tout ajoute la deuxième Cagnotte.",
     "Each Round card ends with an event, carried out after Stealin'. Angry Marshal and Passengers' Rebellion hand out Neutral Bullets. Swivel Arm and Braking move the bandits on the roofs. The Take It All event adds the second Strongbox.",
     title=T('Événements', 'Events'), section='events', refs=['s1#p5', 's3#p9'], state=cat_e, hl=[f'cat-e-{k}' for k in ['angry', 'swivel', 'braking', 'takeall', 'rebellion']],
     beats=[("Le Marshal en colère", "Angry Marshal", None, ['cat-e-angry', 'cat-e-rebellion'], False),
            ("La Potence tournante", "Swivel Arm", None, ['cat-e-swivel', 'cat-e-braking'], False),
            ("L'événement Prenez tout", "The Take It All event", None, ['cat-e-takeall'], False)])
cat_s = {**LOS, 'cat-bg': {'zone': 'cat', 'x': 0, 'y': 0}}
for i, k in enumerate(['pickpocket', 'revenge', 'hostage']):
    cat_s[f'cat-e-{k}'] = {'zone': 'cat', 'x': 300, 'y': 160 + i * 150}
step('special-station', 'special',
     "L'Arrivée en gare a ses propres événements. Avec le Vol à la tire, un bandit seul sur sa position peut y prendre une Bourse. La Vengeance du Marshal fait perdre leur Bourse la moins chère aux bandits sur le toit de son wagon. La Prise d'otage rapporte deux cent cinquante dollars à ceux dans ou sur la Locomotive.",
     "Train Station cards have their own events. With Pickpocketing, a bandit alone on their spot may take a Purse there. Marshal's Revenge makes bandits on the roof of his car lose their lowest-value Purse. Hostage-Taking gives two hundred and fifty dollars to everyone in or on the locomotive.",
     title=T('Arrivée en gare', 'Train Station'), section='events', refs=['s1#p5'], state=cat_s, hl=['cat-e-pickpocket', 'cat-e-revenge', 'cat-e-hostage'],
     beats=[("Avec le Vol", "With Pickpocketing", None, ['cat-e-pickpocket'], False),
            ("La Vengeance du Marshal", "Marshal's Revenge makes", None, ['cat-e-revenge'], False),
            ("La Prise d'otage", "Hostage-Taking gives", None, ['cat-e-hostage'], False)])
cat_p = {**LOS, 'cat-bg': {'zone': 'cat', 'x': 0, 'y': 0}}
for i, k in enumerate(['doc', 'ghost', 'cheyenne', 'tuco', 'django', 'belle']):
    cat_p[f'cat-pw-{k}'] = {'zone': 'cat', 'x': 35 + (i // 3) * 530, 'y': 140 + (i % 3) * 170}
step('special-powers', 'special',
     "Chaque bandit a un pouvoir, écrit sur sa carte Personnage. Doc prend une carte de plus en main, Ghost peut cacher sa première carte et Cheyenne peut garder une Bourse qu'elle fait tomber. Tuco tire à travers le toit, Django repousse sa cible et Belle se fait oublier.",
     "Each bandit has a power, shown on their Character card. Doc draws an extra card, Ghost can hide his first card and Cheyenne can keep a Purse she knocks loose. Tuco fires through the roof, Django pushes his target away and Belle is hard to target.",
     title=T('Pouvoirs', 'Powers'), section='powers', refs=['s1#p5'], state=cat_p, hl=['cat-pw-doc', 'cat-pw-ghost', 'cat-pw-cheyenne'],
     beats=[("Doc prend", "Doc draws", None, ['cat-pw-doc', 'cat-pw-ghost', 'cat-pw-cheyenne'], False),
            ("Tuco tire", "Tuco fires", None, ['cat-pw-tuco', 'cat-pw-django', 'cat-pw-belle'], False)])
step('special-limits', 'special',
     "Un bandit dont le barillet est vide ne fait plus rien avec ses Tirs. Quand la réserve de Balles neutres est vide, le Marshal et les événements n'en donnent plus. Enfin, personne ne quitte jamais le train, donc un recul qui en sortirait n'a pas d'effet.",
     "A bandit whose cylinder is empty can no longer do anything with Fire. When the supply of Neutral Bullets runs out, the Marshal and events stop handing them out. Finally, nobody ever leaves the train, so a push that would go off the end has no effect.",
     title=T('Limites', 'Limits'), section='limits', refs=['s1#p4', 's1#p6'], state=ROUND_STATE, hl=['barrel-p1'],
     beats=[("Quand la réserve", "When the supply", None, ['reserve'], False),
            ("Enfin, personne", "Finally, nobody", None, ['car-0', 'car-3'], False)])
step('special-2p', 'special',
     "À deux joueurs, le train a quatre wagons et chaque joueur mène une équipe de deux bandits. On joue alors avec la variante Experts, et l'équipe la plus riche gagne, sans As de la gâchette.",
     "With two players, the train has four cars and each player leads a team of two bandits. The rules then use the Expert Variant, and the richest team wins, with no Gunslinger.",
     title=T('À deux joueurs', 'Two players'), section='limits', refs=['s1#p6'], hl=TRAIN,
     callouts=[CO('car-1', 'À 2 joueurs : un wagon de plus', 'With 2 players: one more car', 'bottom', [0, 10])])

# ================================================================ chapitre end
ge = copy.deepcopy(g)
ge.rounds = []; ge.round = 'rc-st'; ge.first = 'p2'
ge.pos = {'p1': [1, 'roof'], 'p2': [3, 'in'], 'p3': [2, 'roof']}; ge.marshal = 0
ge.loot = {'s-p1': ('p', 'p1'), 'pu-4': ('p', 'p1'), 'j-2': ('p', 'p1'),
           's-p2': ('p', 'p2'), 'pu-1': ('p', 'p2'), 'j-1': ('p', 'p2'), 'sb-1': ('p', 'p2'),
           's-p3': ('p', 'p3'), 'pu-2': ('p', 'p3'), 'pu-3': ('p', 'p3'), 'pu-6': ('p', 'p3'),
           'pu-5': ('t', 2, 'in')}
ge.sb2 = True
# Barillets à la fin : Alice a tiré quatre balles, Bruno deux, Chloé trois.
LEFT = {'p1': 2, 'p2': 4, 'p3': 3}
gave = {'p1': {'p2': 3, 'p3': 1}, 'p2': {'p1': 1, 'p3': 1}, 'p3': {'p1': 2, 'p2': 1}}
for p in P:
    ge.barrel[p] = [f'bl-{p}-{n}' for n in range(1, LEFT[p] + 1)]
    ge.deck[p] = act_cards(p)
gave_cards = {p: [f'bl-{p}-{n}' for n in range(6, LEFT[p], -1)] for p in P}
for p in P:
    assert sum(gave[p].values()) == 6 - LEFT[p]
    it = iter(gave_cards[p])
    for q, n in gave[p].items():
        for _ in range(n): ge.deck[q].append(next(it))
neutral_got = {'p1': 1, 'p2': 3, 'p3': 2}
ge.neutral = list(NEUTRALS)
for p in P:
    for _ in range(neutral_got[p]): ge.deck[p].append(ge.neutral.pop())
for p in P: rng.shuffle(ge.deck[p])
ge.up = set(); ge.slots = {}
END0 = ge.state()
step('end-station', 'end',
     "Passons à la fin de la partie, quatre manches plus tard. La cinquième manche se joue avec l'Arrivée en gare. Son événement, la Vengeance du Marshal, ne touche personne, car aucun bandit n'est sur le toit du Marshal. La partie est finie.",
     "Let's skip ahead to the end of the game, four rounds later. The fifth round is played with the Train Station card. Its event, Marshal's Revenge, hits nobody, since no bandit is on the Marshal's roof. The game is over.",
     title=T('Arrivée en gare', 'Train Station'), refs=['s1#p3', 's1#p5'], state=END0, hl=['round'],
     beats=[("Son événement", "Its event", None, ['rc-st:event', 'rc-st:event2', 'roof-0', 'marshal'], False)])
ge.revealed = set(PURSE)
SC = {p: ge.score(p) for p in P}
assert SC == {'p1': 1100, 'p2': 2150, 'p3': 1500}, SC
step('end-reveal', 'end',
     "Chacun retourne ses Bourses et compte son butin. Alice a mille cent dollars, Bruno deux mille cent cinquante, et Chloé mille cinq cents.",
     "Everyone turns over their Purses and adds up their loot. Alice has eleven hundred dollars, Bruno twenty-one hundred and fifty, and Chloé fifteen hundred.",
     title=T('Le butin', 'Loot'), refs=['s1#p3'], hl=['loot-p1', 'loot-p2', 'loot-p3'],
     beats=[("Chacun retourne", "Everyone turns over", ge.state(), ['loot-p1', 'loot-p2', 'loot-p3'], True, None,
             [CO('loot-p1', '1100 $', '$1100', 'top'), CO('loot-p2', '2150 $', '$2150', 'top'), CO('loot-p3', '1500 $', '$1500', 'top')])])
fewest = min(LEFT.values()); gs = [p for p in P if LEFT[p] == fewest]
assert gs == ['p1']
ge.flipped = set(gs)
SC['p1'] += 1000
step('end-gunslinger', 'end',
     "L'As de la gâchette est le joueur à qui il reste le moins de balles dans son barillet. Il en reste deux à Alice, quatre à Bruno et trois à Chloé. Alice retourne sa carte Personnage et gagne mille dollars.",
     "The Gunslinger is the player with the fewest bullets left in their cylinder. Alice has two left, Bruno four and Chloé three. Alice turns over her Character card and earns a thousand dollars.",
     title=T('As de la gâchette', 'Gunslinger'), refs=['s1#p3'], hl=['barrel-p1', 'barrel-p2', 'barrel-p3'],
     beats=[("Il en reste deux", "Alice has two", None, ['barrel-p1', 'barrel-p2', 'barrel-p3'], False, None,
             [CO('barrel-p1', '2 balles', '2 bullets', 'top'), CO('barrel-p2', '4 balles', '4 bullets', 'top'), CO('barrel-p3', '3 balles', '3 bullets', 'top')]),
            ("Alice retourne", "Alice turns over", ge.state(), ['ch-p1'])])
assert max(SC, key=SC.get) == 'p2' and SC == {'p1': 2100, 'p2': 2150, 'p3': 1500}
step('end-winner', 'end',
     "Avec ce titre, Alice arrive à deux mille cent dollars, mais Bruno en a deux mille cent cinquante. Bruno gagne la partie. En cas d'égalité, le gagnant est celui qui a été touché par le moins de balles pendant la partie.",
     "With that title, Alice reaches twenty-one hundred dollars, but Bruno has twenty-one hundred and fifty. Bruno wins the game. In case of a tie, the winner is whoever was hit by the fewest bullets during the game.",
     title=T('Le gagnant', 'The winner'), refs=['s1#p3'], hl=['loot-p1'],
     callouts=[CO('loot-p1', '1100 + 1000 = 2100 $', '1100 + 1000 = $2100', 'top')],
     beats=[("Bruno gagne", "Bruno wins", None, ['dom-p2'], False, None, [CO('loot-p2', '2150 $ : gagnant !', '$2150: winner!', 'top')]),
            ("En cas d'égalité", "In case of a tie", None, ['deck-p1', 'deck-p2', 'deck-p3'], False)])

# ================================================================ scénario
scenario = {
    '$schema': '../../schema/scenario.schema.json',
    'schemaVersion': '0.1',
    'game': {
        'slug': 'colt-express',
        'title': T('Colt Express', 'Colt Express'),
        'tagline': T("Des bandits programment leurs actions pour dévaliser un train, en se tirant dessus sous l'œil du Marshal.",
                     'Bandits plan their moves to rob a train, shooting at each other under the eye of the Marshal.'),
        'languages': ['fr', 'en'], 'players': [2, 6], 'durationMin': 40, 'age': 10, 'year': 2014,
        'publisher': 'Ludonaute', 'designers': ['Christophe Raimbault'],
        'sources': [
            {'id': 's1', 'label': 'Colt Express — Règle du jeu (Ludonaute, 2014)', 'url': 'https://www.data.ludonaute.fr/Colt_Express/RULES/Colt_Express_Rules_2014_FR.pdf', 'accessed': '2026-12-07'},
            {'id': 's2', 'label': 'Colt Express — Rules (Ludonaute, 2014)', 'url': 'https://www.data.ludonaute.fr/Colt_Express/RULES/Colt_Express_Rules_2014_EN.pdf', 'accessed': '2026-12-07'},
            {'id': 's3', 'label': 'Colt Express — Règle révisée (Ludonaute, 2016)', 'url': 'https://www.data.ludonaute.fr/Colt_Express_10ans/RULES/RULES%20BASE%20FR.pdf', 'accessed': '2026-12-07'},
            {'id': 's5', 'label': 'Colt Express — Résumé des cartes Manche (Ludonaute)', 'url': 'https://www.data.ludonaute.fr/Colt_Express/EXTRA/Colt_Express_Round_Cards_Summary_FR_EN_DE.pdf', 'accessed': '2026-12-07'},
        ],
    },
    'board': {'width': BOARD_W, 'height': BOARD_H, 'cardSize': CARD, 'tokenSize': PAWN},
    'players': [{'id': p, 'name': T(NAME[p], NAME[p]), 'color': COLOR[p]} for p in P],
    'zones': zones,
    'components': components,
    'chapters': [
        {'id': 'goal', 'title': T('But du jeu', 'Goal')},
        {'id': 'components', 'title': T('Matériel', 'Components')},
        {'id': 'setup', 'title': T('Mise en place', 'Setup')},
        {'id': 'turn', 'title': T('Une manche', 'A round'), 'sections': [
            {'id': 'round', 'title': T('Début de manche', 'Start of a round')},
            {'id': 'plan', 'title': T('Phase 1 : le Plan', "Phase 1: Schemin'")},
            {'id': 'action', 'title': T("Phase 2 : l'Action", "Phase 2: Stealin'")},
            {'id': 'roundend', 'title': T('Fin de manche', 'End of a round')}]},
        {'id': 'special', 'title': T('Cas particuliers', 'Special cases'), 'sections': [
            {'id': 'turns', 'title': T('Accélération', 'Speeding-Up')},
            {'id': 'fire', 'title': T('Ligne de vue', 'Line of sight')},
            {'id': 'events', 'title': T('Événements', 'Events')},
            {'id': 'powers', 'title': T('Pouvoirs des bandits', 'Bandit powers')},
            {'id': 'limits', 'title': T('Limites et variante', 'Limits and variant')}]},
        {'id': 'end', 'title': T('Fin de partie', 'End of the game')},
    ],
    'steps': steps,
}
with open(OUT, 'w', encoding='utf-8') as f:
    json.dump(scenario, f, ensure_ascii=False, indent=1)
    f.write('\n')
print(f'{OUT} : {len(steps)} étapes, {len(components)} composants')
