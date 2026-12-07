#!/usr/bin/env python3
"""Génère games/wingspan/scenario.json et rejoue la partie d'exemple pour vérifier les règles.

Usage : python3 games/wingspan/gen.py [sortie.json]   (défaut : scenario.json à côté du script)
On modifie ce script, jamais scenario.json à la main (il serait écrasé). Plan : storyboard.md."""
import json, copy, os, re, sys

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), 'scenario.json')

def T(fr, en): return {'fr': fr, 'en': en}

# ================================================================ constantes
FOREST, GRASS, WET = '#2f6b45', '#c9a227', '#3d85c6'
ALICE, BRUNO = '#c0392b', '#2e86c1'
CW, CH = 72, 100
ROW_X, ROW_W, ROW_H = 168, 500, 138
ROWS = {'forest': 110, 'grass': 256, 'wet': 402}
HABS = list(ROWS)
HAB_ICON = {'forest': '🌲', 'grass': '🌼', 'wet': '💧'}
HAB_COLOR = {'forest': FOREST, 'grass': GRASS, 'wet': WET}
NEST = {'bowl': '🥣', 'cavity': '🕳️', 'ground': '🌱', 'platform': '🪵', 'star': '⭐'}
POWER = {
    'brown': ('#8b5a2b', '#fff', T('Activation', 'When activated')),
    'white': ('#f3efe6', '#3a3a3a', T('Pose', 'When-played')),
    'pink': ('#d46a8c', '#fff', T('Entre 2 tours', 'Between turns')),
    'none': ('#e4ded2', '#8a8a8a', T('Aucun pouvoir', 'No power')),
}
BOARD_W, BOARD_H = 1180, 800
MAT = [8, 8, 672, 744]
FULL = {'x': 8, 'y': 8, 'scale': 1}
THUMB = {'x': 690, 'y': 646, 'scale': 0.2}

# Règle : gains des cases (index = nombre d'oiseaux dans l'habitat), coût en œufs par colonne.
GAIN = {'forest': [1, 1, 2, 2, 3, 3], 'grass': [2, 2, 3, 3, 4, 4], 'wet': [1, 1, 2, 2, 3, 3]}
TRADE = [False, True, False, True, False, True]
EGG_COST = [0, 1, 1, 2, 2]
CUBES_PER_ROUND = [8, 7, 6, 5]
PLACE_PTS = [(4, 1, 0), (5, 2, 1), (6, 3, 2), (7, 4, 3)]   # plateau Objectifs, face verte

def col_x(i): return 10 + i * (CW + 8)      # relatif à la rangée
CARD_TOP = 22 + (ROW_H - 22 - CH) // 2     # 30

# ================================================================ zones
zones = []
ACT = {'forest': T('🌲 Forêt : nourriture', '🌲 Forest: food'), 'grass': T('🌼 Prairie : œufs', '🌼 Grassland: eggs'),
       'wet': T('💧 Marais : cartes', '💧 Wetland: cards')}
ROWLBL = {'forest': T('Forêt', 'Forest'), 'grass': T('Prairie', 'Grassland'), 'wet': T('Marais', 'Wetland')}

def Z(base, pid):
    """Id de zone d'un joueur : Alice garde les ids courts, Bruno a le suffixe -p2."""
    return base if pid == 'p1' else f'{base}-p2'
def C(base, pid):
    return base if pid == 'p1' else f'p2-{base}'
def PZ(base, pid): return f'{base}-{pid}'     # zones « cubes-p1 », « food-p2 »…

def mat_zones(pid, label, view=None):
    g = f'mat-{pid}'
    gz = dict(id=g, kind='group', owner=pid, label=label, rect=MAT)
    if view: gz['view'] = view
    zs = [gz,
          dict(id=Z('act-play', pid), kind='slot', label=T('Jouer un oiseau', 'Play a bird'), rect=[18, 36, 140, 64]),
          dict(id=Z('play', pid), kind='row', label=T('Coût en œufs par colonne', 'Egg cost per column'), rect=[ROW_X, 36, ROW_W, 64]),
          dict(id=Z('over-play', pid), kind='area', hidden=True, layout='free', rect=[ROW_X, 36, ROW_W, 64])]
    for h, y in ROWS.items():
        zs.append(dict(id=Z(f'line-{h}', pid), kind='area', hidden=True, layout='free', rect=[14, y - 3, 660, ROW_H + 6]))
        zs.append(dict(id=Z(f'act-{h}', pid), kind='slot', label=ACT[h], rect=[18, y, 140, ROW_H], layout='column'))
        zs.append(dict(id=Z(h, pid), kind='row', label=ROWLBL[h], rect=[ROW_X, y, ROW_W, ROW_H], slots=True))
        zs.append(dict(id=Z(f'over-{h}', pid), kind='area', hidden=True, layout='free', rect=[ROW_X, y, ROW_W, ROW_H]))
    zs += [
        dict(id=PZ('cubes', pid), kind='row', label=T('Cubes Action', 'Action cubes'), rect=[18, 552, 240, 50], gap=6,
             slots=True, places={'count': 8, 'size': [16, 16]}),
        dict(id=PZ('food', pid), kind='row', label=T('Nourriture', 'Food'), rect=[268, 552, 300, 50], slots=True),
        dict(id=PZ('first', pid), kind='slot', label=T('1er joueur', 'First player'), rect=[578, 552, 90, 50]),
        dict(id=PZ('hand', pid), kind='hand', secret=True, layout='fan', label=T('Main', 'Hand'), rect=[18, 612, 440, 130]),
        dict(id=PZ('bonus', pid), kind='row', secret=True, label=T('Cartes Bonus', 'Bonus cards'), rect=[468, 612, 200, 130]),
    ]
    for z in zs[1:]: z['group'] = g
    return zs

zones += mat_zones('p1', T("Plateau d'Alice", "Alice's mat"))
zones += mat_zones('p2', T('Plateau de Bruno', "Bruno's mat"), view=THUMB)
RX, RW = 690, 482          # colonne du matériel commun
zones += [
    dict(id='showcase', kind='area', hidden=True, layout='free', rect=[18, 36, 650, 506]),
    # Mangeoire
    dict(id='feeder-box', kind='group', label=T('Mangeoire', 'Birdfeeder'), rect=[RX, 8, RW, 108]),
    dict(id='feeder', kind='row', group='feeder-box', label=T('Dés dans la mangeoire', 'Dice in the feeder'), rect=[698, 32, 232, 76],
         slots=True, places={'count': 5, 'size': [34, 34]}),
    dict(id='feeder-out', kind='row', group='feeder-box', label=T('Dés pris', 'Dice taken'), rect=[940, 32, 224, 76], slots=True),
    # Cartes Oiseau
    dict(id='cards-box', kind='group', label=T('Cartes Oiseau', 'Bird cards'), rect=[RX, 126, RW, 170]),
    dict(id='tray', kind='row', group='cards-box', label=T('Plateau Oiseaux', 'Bird tray'), rect=[698, 150, 252, 138],
         slots=True, places={'count': 3, 'size': [CW, CH]}),
    dict(id='deck', kind='deck', group='cards-box', label=T('Pioche', 'Deck'), rect=[958, 150, 100, 138]),
    dict(id='discard', kind='discard', group='cards-box', label=T('Défausse', 'Discard'), rect=[1064, 150, 100, 138]),
    # Réserve
    dict(id='supply-box', kind='group', label=T('Réserve : nourriture et œufs', 'Supply: food and eggs'), rect=[RX, 306, RW, 80]),
    dict(id='supply', kind='row', group='supply-box', rect=[698, 330, 300, 48], slots=True),
    dict(id='egg-supply', kind='row', group='supply-box', rect=[1008, 330, 156, 48]),
    # Plateau Objectifs
    dict(id='goals', kind='group', label=T('Plateau Objectifs : un classement par manche', 'Goal board: one ranking per round'),
         rect=[RX, 396, RW, 216]),
]
for r in range(1, 5):
    zones.append(dict(id=f'goal-r{r}', kind='area', layout='free', group='goals', label=T(f'Manche {r}', f'Round {r}'),
                      rect=[698 + (r - 1) * 118, 420, 112, 184]))
zones += [
    # Cartes Bonus (en bas à droite, à côté de la vignette du plateau de Bruno)
    dict(id='bonus-box', kind='group', label=T('Cartes Bonus', 'Bonus cards'), rect=[846, 624, 326, 168]),
    dict(id='bonus-deck', kind='deck', group='bonus-box', label=T('Pioche', 'Deck'), rect=[854, 648, 150, 138]),
    dict(id='bonus-discard', kind='discard', group='bonus-box', label=T('Défausse', 'Discard'), rect=[1014, 648, 150, 138]),
    # Carnet de score (au-dessus de la mangeoire et des cartes, chapitre Fin)
    dict(id='sheet', kind='area', hidden=True, layout='free', rect=[RX, 8, RW, 378]),
]
SLOT_ZONES = {z['id'] for z in zones if z.get('slots')}

# ================================================================ composants
comps = []
def comp(**kw):
    kw.setdefault('image', None); comps.append(kw); return kw['id']

SLOTS = {
    'forest': ('#2a5a3c', ['1🎲', '1🎲', '2🎲', '2🎲', '3🎲', '3🎲']),
    'grass': ('#9a7c1d', ['2🥚', '2🥚', '3🥚', '3🥚', '4🥚', '4🥚']),
    'wet': ('#2f6a9e', ['1🃏', '1🃏', '2🃏', '2🃏', '3🃏', '3🃏']),
}
STRIP = '#1c2b24'
CONV = {
    'forest': [dict(id='bg', x=0, y=0, w=1, h=1, fill=STRIP), dict(id='a', x=0.05, y=0, w=0.15, h=1, text='+', color='#fff', size=0.6, bold=True),
               dict(id='card', x=0.2, y=0.05, w=0.2, h=0.9, back=True, text='🪶'), dict(id='b', x=0.4, y=0, w=0.55, h=1, text='→🎲', color='#fff', size=0.55)],
    'grass': [dict(id='bg', x=0, y=0, w=1, h=1, fill=STRIP), dict(id='a', x=0, y=0, w=1, h=1, text='+🍽→🥚', color='#fff', size=0.55)],
    'wet': [dict(id='bg', x=0, y=0, w=1, h=1, fill=STRIP), dict(id='a', x=0.02, y=0, w=0.6, h=1, text='+🥚→', color='#fff', size=0.55),
            dict(id='card', x=0.6, y=0.05, w=0.22, h=0.9, back=True, text='🪶')],
}
for pid in ('p1', 'p2'):
    for i, n in enumerate(EGG_COST):
        comp(id=C(f'cost-{i}', pid), kind='token', shape='rect', size=[CW, 26], color='#5b3f8a', value=f'{n} 🥚')
    for h, (color, vals) in SLOTS.items():
        for i, v in enumerate(vals):
            if h == 'wet':
                # Piocher des cartes : le chiffre et un dos de carte Oiseau.
                comp(id=C(f's-{h}-{i}', pid), kind='tile', size=[CW, CH], fields=[
                    dict(id='bg', x=0, y=0, w=1, h=1, fill=color),
                    dict(id='n', x=0.02, y=0.3, w=0.42, h=0.4, text=v[0], color='#ffffff', bold=True, size=0.4),
                    dict(id='card', x=0.4, y=0.27, w=0.52, h=0.46, back=True, text='🪶')])
            else:
                comp(id=C(f's-{h}-{i}', pid), kind='marker', shape='rect', size=[CW, CH], color=color, value=v)
            if TRADE[i]:
                comp(id=C(f'x-{h}-{i}', pid), kind='tile', size=[64, 24], fields=CONV[h])

def fit(text, width=1.0, base=0.065):
    n = max(len(text['fr']), len(text['en'])) if isinstance(text, dict) else len(text)
    return round(min(base, 1.15 * width / max(n, 1)), 4)

EXAMPLE = T("Oiseau d'exemple", 'Example bird')
def bird_fields(name, habs, cost, pts, nest, eggs, span, power, effect):
    hab_text = ''.join(HAB_ICON[h] for h in habs)
    pc, ptc, ptxt = POWER[power]
    f = [
        dict(id='habitat', x=0, y=0, w=0.3, h=0.16, fill=HAB_COLOR[habs[0]] if len(habs) == 1 else '#6d7f6a',
             text=hab_text, size=0.1 if len(habs) == 1 else 0.055),
        dict(id='cost', x=0.3, y=0, w=0.7, h=0.16, fill='#ece3cf', text=cost, size=0.09),
        dict(id='name', x=0, y=0.16, w=1, h=0.08, fill='#f7f2e6', color='#3a3a3a', bold=True, text=name, size=fit(name, 1, 0.055)),
        dict(id='points', x=0, y=0.25, w=0.3, h=0.14, text=f'{pts}🪶', size=0.09, bold=True),
        dict(id='nest', x=0, y=0.39, w=0.3, h=0.12, text=NEST[nest], size=0.08),
        dict(id='eggs', x=0, y=0.51, w=0.3, h=0.14, text=f'🥚{eggs}', size=0.07),
        dict(id='art', x=0.3, y=0.25, w=0.7, h=0.33, text='🐦', size=0.24),
        dict(id='wingspan', x=0.5, y=0.58, w=0.5, h=0.09, text=f'{span} cm', size=0.06, color='#6a6a6a'),
        dict(id='power', x=0, y=0.68, w=1, h=0.32, fill=pc),
    ]
    if effect:
        f += [dict(id='power-type', x=0, y=0.69, w=1, h=0.14, color=ptc, text=ptxt, size=0.075, bold=True),
              dict(id='effect', x=0, y=0.83, w=1, h=0.16, color=ptc, text=effect, size=fit(effect))]
    else:
        f.append(dict(id='power-type', x=0, y=0.68, w=1, h=0.32, color=ptc, text=ptxt, size=0.085, bold=True))
    return f

# id: (nom, habitats, coût, points, nid, œufs max, envergure, pouvoir, effet) — oiseaux nommés : règle s1 p.7, 9, 10
BIRDS = {
    'b-gnat': (T('Gobemoucheron gris-bleu', 'Blue-gray Gnatcatcher'), ['forest'], '🐛', 1, 'bowl', 3, 15, 'brown', T('Gagne 1 🐛', 'Gain 1 🐛')),
    'b-bluebird': (T('Merlebleu azuré', 'Mountain Bluebird'), ['grass'], '🐛+🍒', 4, 'cavity', 5, 36, 'white', T('Joue 1 oiseau 🌼', 'Play 1 🌼 bird')),
    'b-pelican': (T("Pélican d'Amérique", 'American White Pelican'), ['wet'], '🐟+🐟', 5, 'ground', 1, 274, 'brown', T('Défausse 🐟 : glisse 2 cartes', 'Discard 🐟: tuck 2 cards')),
    'b-warbler': (T('Paruline masquée', 'Common Yellowthroat'), ['wet'], '🐛', 1, 'bowl', 4, 18, 'brown', T('Pioche 2 cartes, en défausse 1', 'Draw 2 cards, discard 1')),
    'b-kestrel': (T("Crécerelle d'Amérique", 'American Kestrel'), ['grass'], '🐛+🐭', 5, 'cavity', 2, 56, 'brown', T('💀 Dés : 🐭 → stocké', '💀 Dice: 🐭 → cache')),
    'b-kingbird': (T('Tyran tritri', 'Eastern Kingbird'), ['wet', 'grass', 'forest'], '🐛/🍒', 2, 'bowl', 2, 38, 'pink', T('🌲 joué : gagne 1 🐛', '🌲 played: gain 1 🐛')),
}
# Cartes anonymes (exemple) : habitats, coût, points, nid, œufs max, envergure, pouvoir.
ANON = {
    'b-t2': (['grass'], '🐭', 5, 'ground', 2, 66, 'none'),
    'b-t3': (['forest'], '🌾', 3, 'bowl', 3, 25, 'brown'),
    'b-d1': (['wet'], '🐟+🌾', 3, 'platform', 3, 60, 'white'),
    'b-d2': (['forest'], '🍒', 2, 'cavity', 4, 30, 'pink'),
    'b-d3': (['wet'], '🐟', 4, 'platform', 2, 90, 'brown'),
    'b-d4': (['grass'], '🌾+🌾', 3, 'ground', 4, 40, 'none'),
    'b-d5': (['forest'], '🐛', 2, 'bowl', 3, 20, 'brown'),
    'b-d6': (['forest'], '🐭', 4, 'platform', 2, 95, 'brown'),
    'b-d7': (['grass'], '🍒', 2, 'bowl', 3, 22, 'white'),
    'b-d8': (['wet'], '🐟+🍒', 3, 'ground', 2, 64, 'none'),
    'b-bruno': (['forest'], '🌾', 2, 'cavity', 3, 33, 'white'),
    'b-y1': (['forest'], '🍒', 3, 'cavity', 3, 28, 'brown'),
    'b-y2': (['grass'], '🌾+🐛', 4, 'ground', 4, 45, 'white'),
    'b-y3': (['wet'], '🐟', 2, 'platform', 3, 70, 'brown'),
    'b-y4': (['wet'], '🐛+🐟', 4, 'bowl', 2, 52, 'pink'),
    'b-x1': (['forest'], '🌾+🍒', 3, 'cavity', 4, 41, 'brown'),
    'b-x2': (['forest'], '🐭+🐭', 4, 'platform', 2, 105, 'brown'),
    'b-x3': (['grass'], '🌾', 5, 'ground', 3, 58, 'white'),
    'b-x4': (['grass'], '🐛', 2, 'bowl', 4, 23, 'brown'),
    'b-x5': (['wet'], '🐟', 3, 'platform', 3, 76, 'brown'),
    'b-x6': (['wet'], '🐟+🐟+🐛', 6, 'platform', 2, 180, 'none'),
    'b-z1': (['forest'], '🌾', 3, 'cavity', 3, 31, 'brown'),
    'b-z2': (['grass'], '🐛+🌾', 4, 'ground', 3, 47, 'none'),
    'b-z3': (['wet'], '🐟+🐛', 2, 'platform', 2, 88, 'brown'),
    'b-z4': (['grass'], '🌾+🍒', 3, 'ground', 4, 39, 'white'),
    'b-z5': (['wet'], '🐟', 3, 'platform', 3, 72, 'brown'),
}
for bid, v in ANON.items():
    BIRDS[bid] = (EXAMPLE, *v, None)
for k in (1, 2):   # cartes glissées sous le Pélican : déclarées avant les oiseaux pour être dessinées dessous
    comp(id=f'tk-{k}', kind='card', color='#6d7f6a', back='🪶', value='🐦')
for bid, (name, habs, cost, pts, nest, eggs, span, power, effect) in BIRDS.items():
    comp(id=bid, kind='card', back='🪶', fields=bird_fields(name, habs, cost, pts, nest, eggs, span, power, effect))
def stat(bid, k):
    return BIRDS[bid][{'habs': 1, 'cost': 2, 'pts': 3, 'eggs': 5, 'power': 7}[k]]
for i in range(1, 7):
    comp(id=f'bonus-{i}', kind='card', color='#7b3fa0', value='🎯', badge='Bonus', back='🎯')
for mid, n in (('tuck-mark', 2), ('tuck-mark-b', 3)):
    comp(id=mid, kind='tile', size=[34, 18], fields=[
        dict(id='bg', x=0, y=0, w=1, h=1, fill=STRIP), dict(id='card', x=0.05, y=0.05, w=0.4, h=0.9, back=True, text='🪶'),
        dict(id='n', x=0.45, y=0, w=0.55, h=1, text=f'×{n}', color='#fff', bold=True, size=0.6)])
comp(id='first', kind='token', shape='rect', size=[40, 30], color='#e0b84a', textColor='#3a2a00', value='1er')

# Plateau Objectifs (face verte) : une tuile et trois places (1er / 2e / 3e) par manche.
GOALS = ['🌲🐦', '🌼🥚', '💧🐦', '🐦']
RANK = [T('1er', '1st'), T('2e', '2nd'), T('3e', '3rd')]
PLACE_Y = lambda k: 94 + (k - 1) * 30
for r, v in enumerate(GOALS, 1):
    comp(id=f'g{r}', kind='tile', size=[64, 64], color='#4a6c8c', value=v)
for r in range(4):
    for k in range(3):
        comp(id=f'gp{r + 1}-{k + 1}', kind='tile', size=[100, 26], fields=[
            dict(id='place', x=0, y=0, w=0.55, h=1, fill='#dfe7ee', color='#2f4a63', bold=True, size=0.42,
                 text=T(f"{RANK[k]['fr']} : {PLACE_PTS[r][k]}", f"{RANK[k]['en']}: {PLACE_PTS[r][k]}")),
            dict(id='slot', x=0.55, y=0, w=0.45, h=1, fill='#f4f7fa')])

# Carnet de score : une ligne par source de points, une colonne par joueur.
SHEET_W, SHEET_H = 470, 360
SHEET_ROWS = [('head', T('Carnet de score', 'Score pad')), ('birds', T('🐦 Oiseaux', '🐦 Birds')),
              ('bonus', T('🎯 Cartes Bonus', '🎯 Bonus cards')), ('goals', T('🏁 Objectifs de manche', '🏁 Round goals')),
              ('eggs', T('🥚 Œufs', '🥚 Eggs')), ('cached', T('🍽 Nourriture stockée', '🍽 Cached food')),
              ('tucked', T('⤵ Cartes glissées', '⤵ Tucked cards')), ('total', T('Total', 'Total'))]
RH = 1 / len(SHEET_ROWS)
sheet_fields = []
for i, (rid, label) in enumerate(SHEET_ROWS):
    fill = '#2f4a63' if rid == 'head' else ('#e9eef3' if rid == 'total' else ('#ffffff' if i % 2 else '#f4f7fa'))
    sheet_fields.append(dict(id=rid, x=0, y=round(i * RH, 4), w=1, h=round(RH, 4), fill=fill, text=label, align='start',
                             size=0.04, bold=rid in ('head', 'total'), color='#fff' if rid == 'head' else '#2f4a63'))
sheet_fields += [dict(id='h-alice', x=0.52, y=0, w=0.24, h=round(RH, 4), text='Alice', color='#ffb3a7', bold=True, size=0.04),
                 dict(id='h-bruno', x=0.76, y=0, w=0.24, h=round(RH, 4), text='Bruno', color='#a9d4f5', bold=True, size=0.04)]
comp(id='pad', kind='tile', size=[SHEET_W, SHEET_H], fields=sheet_fields)
def score_cell(rid, pid, value):
    comp(id=f'sv-{rid}-{pid}', kind='tile', size=[100, 34], fields=[dict(
        id='v', x=0, y=0, w=1, h=1, fill='#fffdf5' if rid != 'total' else '#fff3c4',
        color=ALICE if pid == 'p1' else BRUNO, bold=True, size=0.6, text=str(value))])
def cell_pos(rid, pid):
    i = [r for r, _ in SHEET_ROWS].index(rid)
    return dict(x=(0.52 if pid == 'p1' else 0.76) * SHEET_W + 6, y=4 + i * RH * SHEET_H + (RH * SHEET_H - 34) / 2)

FOOD = {'worm': ('🐛', '#b5651d'), 'seed': ('🌾', '#d9a91c'), 'fish': ('🐟', '#2f7fb8'),
        'fruit': ('🍒', '#a93246'), 'rodent': ('🐭', '#7f8c8d')}
for f, (emo, col) in FOOD.items():
    comp(id=f'sup-{f}', kind='token', value=emo, color=col)
EGG = dict(kind='token', shape='none', value='🥚')   # œufs en volume dans le jeu : symbole seul, pas de jeton
comp(id='sup-egg', size=[30, 30], **EGG)
for f in FOOD:
    emo, col = FOOD[f]
    for k in range(1, 6):
        comp(id=f'f-{f}-{k}', kind='token', value=emo, color=col, source=f'sup-{f}')
    for k in range(1, 4):
        comp(id=f'f-{f}-b{k}', kind='token', value=emo, color=col, source=f'sup-{f}')
for k in range(1, 11):
    comp(id=f'e-{k}', size=[16, 16], source='sup-egg', **EGG)
for k in range(1, 9):
    comp(id=f'eb-{k}', size=[16, 16], source='sup-egg', **EGG)
# Dés : d* = mangeoire du début de partie ; r* = les mêmes dés après la relance.
DICE = {'d1': 'worm', 'd2': 'seed', 'd3': 'seed', 'd4': 'fruit', 'd5': ('worm', 'seed'),
        'r1': 'fish', 'r2': 'seed', 'r3': 'seed', 'r4': 'rodent', 'r5': 'fruit'}
for did, v in DICE.items():
    if isinstance(v, tuple): comp(id=did, kind='die', choice=[FOOD[x][0] for x in v], color='#8a6d3b', size=[34, 34])
    else: comp(id=did, kind='die', value=FOOD[v][0], color='#8a6d3b', size=[34, 34])
for k in range(1, 9):
    comp(id=f'cube-{k}', kind='token', shape='rect', size=[16, 16], color=ALICE, owner='p1')
    comp(id=f'cube-b{k}', kind='token', shape='rect', size=[16, 16], color=BRUNO, owner='p2')

# ================================================================ modèle (vérification des règles)
class Player:
    def __init__(self, name, pid):
        self.name, self.pid = name, pid
        self.rows = {h: [] for h in HABS}
        self.food, self.eggs, self.hand, self.cubes = [], {}, [], 8
    def total_eggs(self): return sum(self.eggs.values())
    def use_cube(self):
        self.cubes -= 1; assert self.cubes >= 0, self.name
    def pay_food(self, bird, paid):
        """Coût : « + » tout payer, « / » au choix ; deux nourritures quelconques = une au choix (jouer un oiseau)."""
        cost = stat(bird, 'cost')
        need = [x for x in FOOD for _ in range(cost.count(FOOD[x][0]))]
        if '/' in cost: need = need[:1] if need[0] in paid else need[1:2]
        rest = list(paid)
        missing = 0
        for n in need:
            if n in rest: rest.remove(n)
            else: missing += 1
        assert len(rest) == 2 * missing, (bird, paid, 'paiement exact')
        for f in paid: self.food.remove(f)
    def play(self, bird, h, paid, eggs_from=()):
        assert bird in self.hand and h in stat(bird, 'habs'), (bird, h)
        col = len(self.rows[h]); assert col < 5
        assert len(eggs_from) == EGG_COST[col], (bird, col)
        for b in eggs_from:
            assert self.eggs.get(b, 0) > 0; self.eggs[b] -= 1
        self.pay_food(bird, paid)
        self.hand.remove(bird); self.rows[h].append(bird); self.use_cube()
        return col
    def action(self, h):
        """Cube sur la case libre la plus à gauche : (colonne, gain, échange possible)."""
        self.use_cube()
        col = len(self.rows[h])
        return col, GAIN[h][col], TRADE[col]
    def brown_right_to_left(self, h):
        visited = list(reversed(self.rows[h]))
        return visited, [b for b in visited if stat(b, 'power') == 'brown']
    def lay(self, bird, n=1):
        self.eggs[bird] = self.eggs.get(bird, 0) + n
        assert self.eggs[bird] <= stat(bird, 'eggs'), (bird, "limite d'œufs")

A, B = Player('Alice', 'p1'), Player('Bruno', 'p2')
feeder = []
def take_die(d, face):
    f = DICE[d]
    assert d in feeder and (face == f or (isinstance(f, tuple) and face in f)), (d, face)
    feeder.remove(d)
def all_same_face():
    faces = {DICE[d] if not isinstance(DICE[d], tuple) else DICE[d] for d in feeder}
    return len(faces) == 1

# ================================================================ état et étapes
steps, state, prev = [], {}, None
front = 'p1'
pool = {}   # jetons disponibles par préfixe (f-worm-, f-worm-b…)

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
def discard(cid, zone='discard'):
    n = sum(1 for v in state.values() if v['zone'] == zone)
    put(cid, zone, index=n)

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
def AR(a, b, bend=None):
    x = {'from': a, 'to': b}
    if bend is not None: x['bend'] = bend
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
         player=None, camera=None, beats=(), seq=None):
    """État de l'étape = ce qui a été posé avant l'appel (temps 0). Chaque temps (beat) applique son « do »
    au moment de sa phrase : à la fin pour un geste, au début pour une simple mise en valeur.
    player : plateau au premier plan (bascule animée s'il change)."""
    global prev, front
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
    if player and player != front:
        s['views'] = {'mat-p1': None, 'mat-p2': None} if player == 'p1' else {'mat-p1': THUMB, 'mat-p2': FULL}
        front = player
    if camera: s['camera'] = camera
    if hl: s['highlight'] = H(*hl)
    if arrows: s['arrows'] = list(arrows)
    if callouts: s['callouts'] = list(callouts)
    s['narration'] = T(fr, en)
    cur = copy.deepcopy(state)
    out = []
    def follows(prev_at, at, text):
        """La phrase `at` commence juste après la phrase `prev_at` (même instant que la fin de celle-ci)."""
        i = text.index(prev_at)
        m = re.search(r'[.!?…]\s+', text[i:])
        return m is not None and i + m.end() == text.index(at)
    for b in beats:
        assert b['at'][0] in fr and b['at'][1] in en, (id, b['at'])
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

def seq_fn(*fns):
    def run():
        for f in fns: f()
    return run

# --- positions sur le plateau Joueur
def slots(h, n_birds, pid='p1'):
    for i in range(6):
        if i < n_birds: drop(C(f's-{h}-{i}', pid)); drop(C(f'x-{h}-{i}', pid))
        else:
            put(C(f's-{h}-{i}', pid), Z(h, pid), index=i)
            if TRADE[i]: put(C(f'x-{h}-{i}', pid), Z(f'over-{h}', pid), x=col_x(i) + 4, y=CARD_TOP + 72)
def bird_in_row(bid, h, col, pid='p1'):
    drop(C(f's-{h}-{col}', pid)); drop(C(f'x-{h}-{col}', pid)); put(bid, Z(h, pid), index=col)
def cube_on(cube, h, col, pid='p1'): put(cube, Z(f'over-{h}', pid), x=col_x(col) + 28, y=CARD_TOP + 8)
def cube_play(cube, col, pid='p1'): put(cube, Z('over-play', pid), x=col_x(col) + 54, y=27)
def egg_on(eid, h, col, k, pid='p1'): put(eid, Z(f'over-{h}', pid), x=col_x(col) + 22 + (k % 3) * 16, y=CARD_TOP + 44 + (k // 3) * 20)
def goal_cube(cube, r, k, slot=0): put(cube, f'goal-r{r}', x=62 + slot * 18, y=PLACE_Y(k) + 5)
def show(cid, x, y, scale, index=0): put(cid, 'showcase', x=x, y=y, scale=scale, index=index)

def gain_food(pl, tok):
    put(tok, PZ('food', pl.pid)); pl.food.append(tok.split('-')[1])
def spend(pl, *toks):
    for t in toks: drop(t)
def to_tray(bid):
    put(bid, 'tray', faceUp=True)

def base_board(tray=('b-kingbird', 'b-t2', 'b-t3'), deck=('b-d8', 'b-d7', 'b-d6', 'b-d5', 'b-d4', 'b-d3', 'b-d2', 'b-d1')):
    state.clear()
    for pid in ('p1', 'p2'):
        for i in range(5): put(C(f'cost-{i}', pid), Z('play', pid), index=i)
        for h in SLOTS: slots(h, 0, pid)
    for i, b in enumerate(tray): put(b, 'tray', index=i)
    for i, b in enumerate(deck): put(b, 'deck', index=i, faceUp=False)
    for f in FOOD: put(f'sup-{f}', 'supply')
    put('sup-egg', 'egg-supply')
    for i, b in enumerate(['bonus-6', 'bonus-5']): put(b, 'bonus-deck', index=i, faceUp=False)
    for r in range(1, 5):
        put(f'g{r}', f'goal-r{r}', x=24, y=24)
        for k in range(1, 4): put(f'gp{r}-{k}', f'goal-r{r}', x=6, y=PLACE_Y(k))

S1 = ['s1#p2']


# ================================================================ état de fin de partie (montré au chapitre But, puis à la fin)
FINAL = {'forest': ['b-gnat', 'b-kingbird', 'b-x1', 'b-x2'], 'grass': ['b-bluebird', 'b-x3', 'b-x4'], 'wet': ['b-pelican', 'b-x5', 'b-x6']}
FINAL_B = {'forest': ['b-bruno', 'b-z1', 'b-d6'], 'grass': ['b-z2', 'b-z4'], 'wet': ['b-y4', 'b-z3', 'b-z5']}
END_DISCARD = ['b-warbler', 'b-kestrel', 'b-y1', 'b-y2', 'b-y3', 'b-d1', 'b-t2', 'b-t3']   # vérifié contre la partie rejouée
END_BONUS_DISCARD = ['bonus-2', 'bonus-4']
EGGS = {('grass', 0): 3, ('forest', 0): 2, ('grass', 1): 2, ('wet', 1): 1}
EGGS_B = {('wet', 0): 1, ('forest', 0): 3, ('grass', 1): 2}
CACHED = {'p1': 1, 'p2': 0}; TUCKED = {'p1': 2, 'p2': 3}
# Classements : M1 Alice 1re ; M2 Bruno 1er ; M3 égalité en tête ; M4 Alice 1re.
ranks = {1: ('cube-8', 1, 'cube-b8', 2), 2: ('cube-7', 2, 'cube-b7', 1), 3: ('cube-6', 1, 'cube-b6', 1), 4: ('cube-5', 1, 'cube-b5', 2)}
eggs_tot = {}
def final_board():
    base_board(tray=('b-d3', 'b-d4', 'b-d5'), deck=('b-d8',))
    for b in END_DISCARD: discard(b)
    for b in END_BONUS_DISCARD: discard(b, 'bonus-discard')
    for i, d in enumerate(['r1', 'r2', 'r4']): put(d, 'feeder', index=i)
    for d in ['r3', 'r5']: put(d, 'feeder-out')
    for pid, fin in (('p1', FINAL), ('p2', FINAL_B)):
        for h, birds in fin.items():
            assert len(birds) <= 5
            slots(h, len(birds), pid)
            for c, b in enumerate(birds):
                assert h in stat(b, 'habs'), (b, h); put(b, Z(h, pid), index=c)
    used = [b for f in (FINAL, FINAL_B) for bs in f.values() for b in bs] + ['b-d3', 'b-d4', 'b-d5', 'b-d8', 'b-d2', 'b-d7']
    assert len(used) == len(set(used)), 'un oiseau à deux endroits'
    assert not set(used) & set(END_DISCARD)
    for pid, fin, eg, pre in (('p1', FINAL, EGGS, 'e-'), ('p2', FINAL_B, EGGS_B, 'eb-')):
        k_id = 1
        for (h, c), n in eg.items():
            assert n <= stat(fin[h][c], 'eggs'), "limite d'œufs"
            for k in range(n):
                egg_on(f'{pre}{k_id}', h, c, k, pid); k_id += 1
        eggs_tot[pid] = k_id - 1
    # Nourriture stockée (un rongeur sur b-x2, pouvoir marron qui stocke) et cartes glissées (sous le Pélican ; sous b-z5 chez Bruno).
    put('f-rodent-2', 'over-forest', x=col_x(3) + 40, y=CARD_TOP + 22)
    put('tuck-mark', 'over-wet', x=col_x(0) + 36, y=CARD_TOP + 88)
    put('tuck-mark-b', 'over-wet-p2', x=col_x(2) + 36, y=CARD_TOP + 88)
    put('f-seed-3', 'food-p1'); put('f-fruit-3', 'food-p1')
    put('f-fish-b2', 'food-p2'); put('f-rodent-b2', 'food-p2'); put('f-worm-b3', 'food-p2')
    put('b-d2', 'hand-p2', index=0); put('b-d7', 'hand-p2', index=1)
    put('bonus-1', 'bonus-p1'); put('bonus-3', 'bonus-p2')
    put('first', 'first-p2')
    for r, (ca, ka, cb, kb) in ranks.items():
        goal_cube(ca, r, ka, 0); goal_cube(cb, r, kb, 1 if ka == kb else 0)
    for k in range(1, 5): put(f'cube-{k}', 'cubes-p1'); put(f'cube-b{k}', 'cubes-p2')

# ================================================================ goal / components : après la mise en place
def after_setup():
    base_board()
    for i, d in enumerate(['d1', 'd2', 'd3', 'd4', 'd5']): put(d, 'feeder', index=i)
    for k in range(1, 9): put(f'cube-{k}', 'cubes-p1'); put(f'cube-b{k}', 'cubes-p2')
    for i, b in enumerate(['b-gnat', 'b-bluebird', 'b-pelican']): put(b, 'hand-p1', index=i)
    put('f-worm-1', 'food-p1'); put('f-fruit-1', 'food-p1')
    put('bonus-1', 'bonus-p1')
    put('b-bruno', 'hand-p2', index=0); put('b-y4', 'hand-p2', index=1)
    for f in ['f-seed-b1', 'f-worm-b1', 'f-fish-b1']: put(f, 'food-p2')
    put('bonus-3', 'bonus-p2')
    put('first', 'first-p1')
    for b in ['b-warbler', 'b-kestrel', 'b-y1', 'b-y2', 'b-y3']: discard(b)
    for b in ['bonus-2', 'bonus-4']: discard(b, 'bonus-discard')
after_setup()

step('goal-aviary', 'goal',
     "Dans Wingspan, chaque joueur attire des oiseaux sur son plateau. Celui d'Alice est encadré ici. Le plateau de son adversaire, Bruno, est réduit dans le coin. Chaque oiseau posé dans un habitat rend plus forte l'action de cet habitat.",
     "In Wingspan, each player attracts birds to their player mat. Alice's mat is framed here. Her opponent Bruno's mat is shrunk in the corner. Each bird placed in a habitat makes that habitat's action stronger.",
     title=('Le plateau d\'Alice', "Alice's mat"), hl=['mat-p1'],
     beats=[beat("Le plateau de son adversaire", "Her opponent Bruno's", hl=['mat-p2']),
            beat("Chaque oiseau posé", "Each bird placed", hl=['line-forest', 'line-grass', 'line-wet'])])
step('goal-win', 'goal',
     "La partie dure quatre manches. À la fin, chaque plateau s'est rempli d'oiseaux, comme celui-ci. Chaque joueur compte les points de ses oiseaux, de ses cartes Bonus et des objectifs de manche, plus un point par œuf posé sur un oiseau. Le plus haut total gagne.",
     "The game lasts four rounds. By the end, each mat has filled up with birds, like this one. Each player scores their birds, their bonus cards and the round goals, plus one point per egg on their birds. The highest total wins.",
     title=('Comment gagner', 'How to win'), hl=['goal-r1', 'goal-r2', 'goal-r3', 'goal-r4'],
     beats=[beat("À la fin", "By the end", do=final_board, hl=['mat-p1']),
            beat("Chaque joueur compte", "Each player scores", hl=['forest', 'grass', 'wet', 'bonus-p1', 'goals', 'e-1', 'e-3'])])

# --- Plateau Joueur
after_setup()
SEC = 'mat'
step('components-mat', 'components',
     "Chaque plateau a trois habitats, la forêt, la prairie et le marais. Chacun a cinq cases pour accueillir des oiseaux. À gauche se trouve l'action de l'habitat. La forêt donne de la nourriture, la prairie des œufs, le marais des cartes.",
     "Each mat has three habitats, the forest, the grassland and the wetland. Each has five spaces to host birds. On the left is the habitat's action. The forest gives food, the grassland eggs, and the wetland cards.",
     section=SEC, title=('Trois habitats', 'Three habitats'), refs=['s1#p4'], hl=['line-forest', 'line-grass', 'line-wet'], full=True,
     beats=[beat("Chacun a cinq cases", "Each has five spaces", hl=['forest', 'grass', 'wet']),
            beat("À gauche", "On the left", hl=['act-forest', 'act-grass', 'act-wet'])])
step('components-slots', 'components',
     "Chaque case montre ce que rapporte l'action. On utilise toujours la case libre la plus à gauche. Plus l'habitat a d'oiseaux, plus l'action rapporte.",
     "Each space shows what the action gives. A player always uses the leftmost empty space. The more birds a habitat has, the more its action gives.",
     section=SEC, title=('Des actions qui grandissent', 'Actions that grow'), refs=['s1#p4'], camera=['line-forest'],
     hl=['forest'],
     beats=[beat("On utilise toujours", "A player always uses", hl=['s-forest-0'],
                 callouts=[CO('s-forest-0', 'Forêt vide : 1 dé', 'Empty forest: 1 die', 'bottom')]),
            beat("Plus l'habitat", "The more birds", hl=['s-forest-0', 's-forest-2', 's-forest-4'],
                 callouts=[CO('s-forest-4', 'Avec 4 oiseaux en forêt : 3 dés', 'With 4 birds in the forest: 3 dice', 'bottom')])])
step('components-trades', 'components',
     "Une case sur deux propose en plus un échange, au choix du joueur. En forêt, on peut défausser une carte Oiseau pour un dé de plus. En prairie, une nourriture pour un œuf de plus. Au marais, un œuf pour une carte de plus.",
     "Every other space also offers an optional trade. In the forest, a player can discard a bird card for one more die. In the grassland, one food for one more egg. In the wetland, one egg for one more card.",
     section=SEC, title=('Les échanges', 'Trades'), refs=['s1#p7', 's1#p8', 's1#p9'],
     hl=['x-forest-1', 'x-grass-1', 'x-wet-1', 'x-forest-3', 'x-grass-3', 'x-wet-3'],
     beats=[beat("En forêt", "In the forest", hl=['x-forest-1'],
                 callouts=[CO('x-forest-1', '1 carte défaussée : 1 dé de plus', '1 card discarded: 1 more die', 'right')]),
            beat("En prairie", "In the grassland", hl=['x-grass-1'],
                 callouts=[CO('x-grass-1', '1 nourriture : 1 œuf de plus', '1 food: 1 more egg', 'right')]),
            beat("Au marais", "In the wetland", hl=['x-wet-1'],
                 callouts=[CO('x-wet-1', '1 œuf : 1 carte de plus', '1 egg: 1 more card', 'right')])])
step('components-play-row', 'components',
     "La ligne du haut sert à jouer un oiseau, c'est là que le joueur pose son cube. Au-dessus de chaque colonne figure son coût en œufs, le même pour les trois habitats. Le premier oiseau d'un habitat ne coûte aucun œuf, les suivants un ou deux.",
     "The top row is for playing a bird, and that is where the player's cube goes. Above each column is its egg cost, the same for all three habitats. The first bird in a habitat costs no eggs, later ones cost one or two.",
     section=SEC, title=('Jouer un oiseau', 'Play a bird'), refs=['s1#p4', 's1#p6'], hl=['act-play', 'play'],
     beats=[beat("Au-dessus de chaque colonne", "Above each column", hl=['cost-0', 'cost-1', 'cost-2', 'cost-3', 'cost-4']),
            beat("Le premier oiseau", "The first bird", hl=['cost-0', 'line-forest'],
                 callouts=[CO('cost-0', 'Colonne 1 : aucun œuf', 'Column 1: no eggs', 'bottom')])])

# --- Une carte Oiseau de près
SEC = 'card'
show('b-bluebird', 217, 60, 3)
step('components-card', 'components',
     "Regardons une carte Oiseau de près, le Merlebleu azuré. Son nom est écrit sous le bandeau du haut, et chaque partie de la carte a un rôle.",
     "Let's look closely at a bird card, the Mountain Bluebird. Its name is written below the top band, and each part of the card has a job.",
     section=SEC, title=('Une carte Oiseau', 'A bird card'), refs=['s1#p6'], hl=['b-bluebird'],
     beats=[beat("Son nom", "Its name", hl=['b-bluebird:name'], callouts=[CO('b-bluebird:name', "Nom de l'oiseau", 'Bird name', 'right')])])
step('components-card-play', 'components',
     "En haut à gauche figure son habitat, et cet oiseau ne peut aller que dans la prairie. À côté se trouve son coût en nourriture. Le signe plus veut dire qu'il faut tout payer, une barre oblique veut dire l'un ou l'autre.",
     "Top left is its habitat, so this bird can only go in the grassland. Next to it is its food cost. A plus sign means paying for everything, a slash means one or the other.",
     section=SEC, title=('Habitat et coût', 'Habitat and cost'), refs=['s1#p6'], hl=['b-bluebird:habitat'],
     callouts=[CO('b-bluebird:habitat', 'Habitat : prairie', 'Habitat: grassland', 'left')],
     beats=[beat("À côté", "Next to it", hl=['b-bluebird:cost'],
                 callouts=[CO('b-bluebird:cost', 'Coût : un invertébré et un fruit', 'Cost: one invertebrate and one fruit', 'right')])])
step('components-card-points', 'components',
     "La plume indique les points de l'oiseau à la fin de la partie. Le Merlebleu en rapporte quatre.",
     "The feather shows how many points the bird scores at the end of the game. The Bluebird is worth four.",
     section=SEC, title=('Ses points', 'Its points'), refs=['s1#p5'], hl=['b-bluebird:points'],
     callouts=[CO('b-bluebird:points', 'Points de fin de partie', 'End-game points', 'left')])
step('components-card-eggs', 'components',
     "Dessous se trouve le type de nid, utile pour certains objectifs et cartes Bonus. Puis vient la limite d'œufs, cinq au plus sur cette carte. Chaque œuf rapporte un point et sert à payer les oiseaux suivants.",
     "Below is the nest type, which matters for some goals and bonus cards. Then the egg limit, five at most on this card. Each egg scores a point and helps pay for later birds.",
     section=SEC, title=('Nid et œufs', 'Nest and eggs'), refs=['s1#p8'], hl=['b-bluebird:nest'],
     callouts=[CO('b-bluebird:nest', 'Nid en cavité', 'Cavity nest', 'left')],
     beats=[beat("Puis vient la limite", "Then the egg limit", hl=['b-bluebird:eggs'],
                 callouts=[CO('b-bluebird:eggs', 'Cinq œufs au plus', 'Five eggs at most', 'left')])])
step('components-card-wingspan', 'components',
     "L'envergure, en centimètres, sert à comparer la taille des oiseaux pour certains pouvoirs.",
     "The wingspan, in centimeters, is used to compare bird sizes for some powers.",
     section=SEC, title=("L'envergure", 'Wingspan'), refs=['s1#p10'], hl=['b-bluebird:wingspan'],
     callouts=[CO('b-bluebird:wingspan', 'Envergure : 36 cm', 'Wingspan: 36 cm', 'right')])
show('b-bluebird', 5, 80, 2.3); show('b-gnat', 240, 80, 2.3); show('b-kingbird', 475, 80, 2.3)
step('components-powers', 'components',
     "Le pouvoir est en bas, et sa couleur indique quand il agit. Blanc, il agit une seule fois, quand l'oiseau est joué. Marron, il agit chaque fois que l'action de son habitat est utilisée. Rose, il agit pendant le tour d'un adversaire.",
     "The power is at the bottom, and its color shows when it triggers. White powers work only once, when the bird is played. Brown powers work each time its habitat's action is used. Pink powers work during an opponent's turn.",
     section=SEC, title=('Trois sortes de pouvoirs', 'Three kinds of powers'), refs=['s1#p10'],
     hl=['b-bluebird:power', 'b-gnat:power', 'b-kingbird:power'],
     beats=[beat("Blanc", "White", hl=['b-bluebird:power'],
                 callouts=[CO('b-bluebird:power', 'Blanc : une fois, à la pose', 'White: once, when played', 'bottom')]),
            beat("Marron", "Brown", hl=['b-gnat:power'],
                 callouts=[CO('b-gnat:power', "Marron : à chaque action de son habitat", "Brown: on each action of its habitat", 'bottom')]),
            beat("Rose", "Pink", hl=['b-kingbird:power'],
                 callouts=[CO('b-kingbird:power', 'Rose : une fois entre deux tours du joueur', "Pink: once between its owner's turns", 'bottom')])])

# --- Matériel commun
SEC = 'common'
for i, b in enumerate(['b-gnat', 'b-bluebird', 'b-pelican']): put(b, 'hand-p1', index=i)
put('b-kingbird', 'tray', index=0)
step('components-common', 'components',
     "Le matériel commun est rangé en cinq blocs. La mangeoire, avec ses dés. Les cartes Oiseau, avec le plateau Oiseaux, la pioche et la défausse. La réserve de nourriture et d'œufs. Le plateau Objectifs. Et les cartes Bonus.",
     "The shared components sit in five blocks. The birdfeeder, with its dice. The bird cards, with the bird tray, the deck and the discard pile. The supply of food and eggs. The goal board. And the bonus cards.",
     section=SEC, title=('Le matériel commun', 'Shared components'), refs=['s1#p1', 's1#p2'],
     hl=['feeder-box', 'cards-box', 'supply-box', 'goals', 'bonus-box'],
     beats=[beat("La mangeoire", "The birdfeeder", hl=['feeder-box']),
            beat("Les cartes Oiseau", "The bird cards", hl=['cards-box']),
            beat("La réserve", "The supply", hl=['supply-box']),
            beat("Le plateau Objectifs", "The goal board", hl=['goals']),
            beat("Et les cartes Bonus", "And the bonus cards", hl=['bonus-box'])])
step('components-food', 'components',
     "Il y a cinq sortes de nourriture, l'invertébré, la graine, le poisson, le fruit et le rongeur. Les dés de la mangeoire montrent celles que l'on peut prendre. Une face coupée en diagonale laisse le choix, invertébré ou graine.",
     "There are five food types, invertebrate, seed, fish, fruit and rodent. The birdfeeder dice show which ones a player can take. A face split diagonally offers a choice, invertebrate or seed.",
     section=SEC, title=('La nourriture', 'Food'), refs=['s1#p6', 's1#p7'],
     hl=['sup-worm', 'sup-seed', 'sup-fish', 'sup-fruit', 'sup-rodent'],
     beats=[beat("Les dés de la mangeoire", "The birdfeeder dice", hl=['feeder']),
            beat("Une face coupée", "A face split", hl=['d5'], callouts=[CO('d5', 'Au choix : 🐛 ou 🌾', 'Either: 🐛 or 🌾', 'bottom')])])
step('components-goals', 'components',
     "Le plateau Objectifs a une tuile par manche. À la fin de chaque manche, on classe les joueurs sur la tuile de cette manche. Le premier marque le plus de points, et le barème monte de manche en manche.",
     "The goal board has one tile per round. At the end of each round, players are ranked on that round's tile. First place scores the most, and the points grow from round to round.",
     section=SEC, title=('Les objectifs de manche', 'Round goals'), refs=['s1#p11'], hl=['g1', 'g2', 'g3', 'g4'],
     beats=[beat("À la fin de chaque manche", "At the end of each round", hl=['goal-r1'],
                 callouts=[CO('g1', "Manche 1 : le plus d'oiseaux en forêt", 'Round 1: most birds in the forest', 'top')]),
            beat("Le premier marque", "First place scores", hl=['gp1-1', 'gp4-1'],
                 callouts=[CO('gp4-1', '4 points en manche 1, 7 en manche 4', '4 points in round 1, 7 in round 4', 'bottom')])])

# ================================================================ setup
BIRD_DECK = ['b-d8', 'b-d7', 'b-d6', 'b-d5', 'b-d4', 'b-d3', 'b-d2', 'b-d1',
             'b-t3', 'b-t2', 'b-kingbird',
             'b-y3', 'b-y2', 'b-y1', 'b-y4', 'b-bruno',
             'b-kestrel', 'b-warbler', 'b-pelican', 'b-bluebird', 'b-gnat']
base_board(tray=(), deck=BIRD_DECK)
for i, b in enumerate(['bonus-6', 'bonus-5', 'bonus-4', 'bonus-3', 'bonus-2', 'bonus-1']): put(b, 'bonus-deck', index=i, faceUp=False)
for k in range(1, 9): put(f'cube-{k}', 'cubes-p1'); put(f'cube-b{k}', 'cubes-p2')
put('first', 'supply')
def deal_tray():
    for b in ['b-kingbird', 'b-t2', 'b-t3']: to_tray(b)
def roll():
    for d in ['d1', 'd2', 'd3', 'd4', 'd5']: put(d, 'feeder'); feeder.append(d)
step('setup-board', 'setup',
     "On mélange les cartes Oiseau en une pioche, et on en retourne trois sur le plateau Oiseaux. On lance les cinq dés dans la mangeoire. Enfin, chaque manche reçoit une tuile Objectif tirée au hasard.",
     "The bird cards are shuffled into a deck, and three are turned face up on the bird tray. The five dice are rolled into the birdfeeder. Finally, each round gets a goal tile drawn at random.",
     title=('Le matériel commun', 'Shared components'), refs=S1, full=True, hl=['cards-box'],
     beats=[beat("On mélange", "The bird cards are shuffled", do=deal_tray, hl=['deck', 'tray']),
            beat("On lance", "The five dice", do=roll, hl=['feeder']),
            beat("Enfin", "Finally", hl=['goals'])])
def deal():
    for pid, pl, birds, bonus in (('p1', A, ['b-gnat', 'b-bluebird', 'b-pelican', 'b-warbler', 'b-kestrel'], ['bonus-1', 'bonus-2']),
                                  ('p2', B, ['b-bruno', 'b-y4', 'b-y1', 'b-y2', 'b-y3'], ['bonus-3', 'bonus-4'])):
        for i, b in enumerate(bonus): put(b, PZ('bonus', pid), index=i, faceUp=True)
        for i, b in enumerate(birds): put(b, PZ('hand', pid), index=i, faceUp=True)
        pl.hand += birds
        suf = '1' if pid == 'p1' else 'b1'
        for f in FOOD: gain_food(pl, f'f-{f}-{suf}')
step('setup-deal', 'setup',
     "Chaque joueur prend un plateau et huit cubes Action. Il reçoit deux cartes Bonus, cinq cartes Oiseau et cinq jetons Nourriture, un de chaque sorte.",
     "Each player takes a mat and eight action cubes. They get two bonus cards, five bird cards and five food tokens, one of each kind.",
     title=('Ce que chacun reçoit', 'What each player gets'), refs=S1, hl=['cubes-p1', 'mat-p2'],
     beats=[beat("Il reçoit", "They get", do=deal, hl=['bonus-p1', 'hand-p1', 'food-p1', 'mat-p2'],
                 seq=[['bonus-*'], ['@hand-p1', '@hand-p2'], ['f-*']])])
step('setup-keep-choose', 'setup',
     "Chaque joueur garde autant d'oiseaux qu'il veut, mais chaque oiseau gardé lui coûte un de ses cinq jetons Nourriture. Alice garde trois oiseaux et défausse donc trois nourritures. Elle garde l'invertébré et le fruit dont ses oiseaux ont besoin.",
     "Each player keeps as many birds as they like, but each bird kept costs one of their five food tokens. Alice keeps three birds, so she gives up three foods. She keeps the invertebrate and the fruit her birds need.",
     title=('Garder ses cartes', 'Keeping cards'), refs=S1, hl=['hand-p1', 'food-p1'],
     beats=[beat("Alice garde", "Alice keeps",
                 hl=['b-gnat', 'b-bluebird', 'b-pelican', 'f-worm-1', 'f-fruit-1',
                     {'target': 'b-warbler', 'style': 'danger'}, {'target': 'b-kestrel', 'style': 'danger'},
                     {'target': 'f-seed-1', 'style': 'danger'}, {'target': 'f-fish-1', 'style': 'danger'},
                     {'target': 'f-rodent-1', 'style': 'danger'}])])
def keep(pl, birds_out, food_out, bonus_out=None):
    for b in birds_out: discard(b); pl.hand.remove(b)
    for f in food_out: drop(f); pl.food.remove(f.split('-')[1])
    if bonus_out: discard(bonus_out, 'bonus-discard')
step('setup-keep', 'setup',
     "Elle défausse ses deux autres oiseaux et rend trois nourritures à la réserve. Elle garde aussi une de ses deux cartes Bonus, et défausse l'autre. Bruno fait ses choix de son côté.",
     "She discards her other two birds and returns three foods to the supply. She also keeps one of her two bonus cards and discards the other. Bruno makes his own choices.",
     title=('Défausser le reste', 'Discarding the rest'), refs=S1, hl=['hand-p1', 'food-p1', 'discard', 'supply'],
     beats=[beat("Elle défausse", "She discards", do=lambda: keep(A, ['b-warbler', 'b-kestrel'], ['f-seed-1', 'f-fish-1', 'f-rodent-1']),
                 hl=['hand-p1', 'food-p1', 'discard', 'supply'], seq=[['b-*'], ['f-*']]),
            beat("Elle garde aussi", "She also keeps", do=lambda: discard('bonus-2', 'bonus-discard'),
                 hl=['bonus-p1', 'bonus-discard']),
            beat("Bruno fait", "Bruno makes", do=lambda: keep(B, ['b-y1', 'b-y2', 'b-y3'], ['f-fruit-b1', 'f-rodent-b1'], 'bonus-4'),
                 hl=['mat-p2', 'discard', 'bonus-discard'], seq=[['b-*'], ['f-*'], ['bonus-*']])])
assert len(A.hand) + len(A.food) == 5 and len(B.hand) + len(B.food) == 5
step('setup-first', 'setup',
     "On tire le premier joueur au hasard. C'est Alice, qui prend le jeton Premier joueur.",
     "The first player is picked at random. It's Alice, who takes the first-player token.",
     title=('Premier joueur', 'First player'), refs=S1, hl=['first'],
     beats=[beat("C'est Alice", "It's Alice", do=lambda: put('first', 'first-p1'), hl=['first', 'first-p1'])])

# ================================================================ turn
SEC = 'round'
step('turn-round', 'turn',
     "Une manche se joue tour par tour, dans le sens des aiguilles d'une montre. Elle s'arrête quand chacun a posé tous ses cubes Action. Avec huit cubes, chacun joue donc huit tours à la première manche.",
     "A round is played turn by turn, clockwise. It ends when everyone has placed all their action cubes. With eight cubes, everyone plays eight turns in the first round.",
     section=SEC, title=('Une manche', 'A round'), refs=['s1#p4'], hl=['first-p1', 'mat-p2'],
     beats=[beat("Elle s'arrête", "It ends", hl=['cubes-p1', 'mat-p2']),
            beat("Avec huit cubes", "With eight cubes", hl=['cubes-p1'],
                 callouts=[CO('cubes-p1', '8 cubes = 8 tours', '8 cubes = 8 turns', 'top')])])
step('turn-actions', 'turn',
     "À son tour, chaque joueur pose un seul cube pour faire une seule action. Soit il joue un oiseau de sa main. Soit il utilise l'action d'un habitat, pour gagner de la nourriture, pondre des œufs ou piocher des cartes.",
     "On their turn, each player places a single cube to take a single action. They can play a bird from their hand. Or they can use a habitat's action, to gain food, lay eggs or draw cards.",
     section=SEC, title=('Un tour, une action', 'One turn, one action'), refs=['s1#p4'], hl=['cubes-p1'],
     beats=[beat("Soit il joue", "They can play", hl=['act-play', 'play', 'hand-p1']),
            beat("Soit il utilise", "Or they can use", hl=['act-forest', 'act-grass', 'act-wet'])])

# --- Tour 1
SEC = 'play'
assert sorted(A.food) == ['fruit', 'worm'] and sorted(B.food) == ['fish', 'seed', 'worm'], (A.food, B.food)
step('turn-play-choose', 'turn',
     "Alice commence. Elle choisit le Gobemoucheron gris-bleu, un oiseau de forêt qui coûte un invertébré. Il ira sur la case libre la plus à gauche de sa forêt, et cette colonne ne coûte aucun œuf.",
     "Alice goes first. She picks the Blue-gray Gnatcatcher, a forest bird that costs one invertebrate. It will go on the leftmost empty space of her forest, and that column costs no eggs.",
     section=SEC, title=('Alice choisit', 'Alice chooses'), refs=['s1#p6'], hl=['first-p1'],
     beats=[beat("Elle choisit", "She picks", hl=['b-gnat:habitat', 'b-gnat:cost', 'f-worm-1']),
            beat("Il ira", "It will go", hl=['b-gnat', 's-forest-0', 'cost-0'], arrows=[AR('b-gnat', 's-forest-0')])])
col = A.play('b-gnat', 'forest', ['worm'])
step('turn-play-bird', 'turn',
     "Alice pose un cube sur la ligne Jouer un oiseau, au-dessus de la colonne. Elle rend l'invertébré à la réserve. Puis elle pose la carte dans sa forêt. Un oiseau qu'on joue n'active pas son pouvoir marron.",
     "Alice places a cube on the Play a bird row, above the column. She returns the invertebrate to the supply. Then she places the card in her forest. Playing a bird does not trigger its brown power.",
     section=SEC, title=('Alice joue', 'Alice plays'), refs=['s1#p4', 's1#p6'], hl=['cubes-p1', 'cost-0'],
     beats=[beat("Alice pose", "Alice places", do=lambda: cube_play('cube-1', 0), hl=['cube-1', 'cost-0']),
            beat("Elle rend", "She returns", do=lambda: spend(A, 'f-worm-1'), hl=['food-p1', 'sup-worm']),
            beat("Puis elle pose", "Then she places", do=lambda: bird_in_row('b-gnat', 'forest', col), hl=['b-gnat']),
            beat("Un oiseau qu'on joue", "Playing a bird", hl=['b-gnat:power'])])
assert B.hand == ['b-bruno', 'b-y4']
col = B.play('b-y4', 'wet', ['worm', 'fish'])
step('turn-bruno-1', 'turn',
     "Passons au plateau de Bruno. Lui aussi joue un oiseau, dans son marais. Il pose son cube, paie un invertébré et un poisson, puis pose la carte.",
     "Let's switch to Bruno's mat. He also plays a bird, in his wetland. He places his cube, pays an invertebrate and a fish, then places the card.",
     section=SEC, title=('Bruno joue', 'Bruno plays'), refs=['s1#p6'], player='p2', hl=['mat-p2'],
     beats=[beat("Lui aussi", "He also plays", hl=['b-y4', 'wet-p2']),
            beat("Il pose son cube", "He places his cube",
                 do=lambda: (cube_play('cube-b1', 0, 'p2'), spend(B, 'f-worm-b1', 'f-fish-b1'), bird_in_row('b-y4', 'wet', 0, 'p2')),
                 hl=['b-y4', 'cube-b1', 'food-p2'], seq=[['cube-b1'], ['f-*'], ['b-y4', 'p2-s-*', 'p2-x-*']])])

# --- Tour 2 : nourriture
SEC = 'food'
col, n, _ = A.action('forest'); assert (col, n) == (1, 1)
def a2_take():
    take_die('d1', 'worm'); put('d1', 'feeder-out'); gain_food(A, 'f-worm-2')
step('turn-food', 'turn',
     "Retour sur le plateau d'Alice, pour son deuxième tour avec un nouveau cube. Elle prend de la nourriture. Sa forêt a un oiseau, son cube va donc sur la deuxième case, qui donne un dé. Elle sort de la mangeoire le dé qui montre un invertébré, et prend le jeton Invertébré dans la réserve.",
     "Back to Alice's mat, for her second turn with a new cube. She gains food. Her forest has one bird, so her cube goes on the second space, which gives one die. She removes the invertebrate die from the feeder and takes a matching token from the supply.",
     section=SEC, title=('Alice prend un dé', 'Alice takes a die'), refs=['s1#p4', 's1#p7'], player='p1', hl=['mat-p1'],
     beats=[beat("Sa forêt a un oiseau", "Her forest has one bird", do=lambda: cube_on('cube-2', 'forest', 1), hl=['line-forest', 's-forest-1']),
            beat("Elle sort", "She removes the invertebrate", do=a2_take, hl=['d1', 'feeder', 'f-worm-2', 'sup-worm'],
                 seq=[['d1'], ['f-worm-2']])])
visited, active = A.brown_right_to_left('forest'); assert visited == ['b-gnat'] and active == ['b-gnat']
step('turn-food-power', 'turn',
     "Puis le cube revient vers la gauche, oiseau par oiseau, et active chaque pouvoir marron qu'il croise. Sur le Gobemoucheron, le pouvoir donne un invertébré de la réserve à Alice.",
     "Then the cube moves back left, bird by bird, triggering each brown power it passes. On the Gnatcatcher, the power gives Alice an invertebrate from the supply.",
     section=SEC, title=('Pouvoir marron', 'Brown power'), refs=['s1#p4', 's1#p10'], hl=['cube-2', 'line-forest'],
     beats=[beat("Puis le cube", "Then the cube", do=lambda: cube_on('cube-2', 'forest', 0), hl=['cube-2', 'b-gnat']),
            beat("Sur le Gobemoucheron", "On the Gnatcatcher", do=lambda: gain_food(A, 'f-worm-3'),
                 hl=['b-gnat:power', 'f-worm-3', 'sup-worm'],
                 callouts=[CO('b-gnat:effect', 'Activation : gagne 1 🐛', 'When activated: gain 1 🐛', 'bottom')])])
step('turn-food-end', 'turn',
     "Il n'y a plus d'oiseau à gauche, le cube finit donc sur l'action de la forêt. Il y reste jusqu'à la fin de la manche, et le tour d'Alice est terminé.",
     "There are no more birds to the left, so the cube ends on the forest action. It stays there until the end of the round, and Alice's turn is over.",
     section=SEC, title=('Le cube finit à gauche', 'The cube ends on the left'), refs=['s1#p4'], hl=['cube-2', 'act-forest'],
     beats=[beat("Il n'y a plus", "There are no more", do=lambda: put('cube-2', 'act-forest'), hl=['act-forest', 'cube-2'])])
col, n, _ = B.action('forest'); assert (col, n) == (0, 1)
def b2_take():
    take_die('d5', 'seed'); put('d5', 'feeder-out'); gain_food(B, 'f-seed-b2'); put('cube-b2', 'act-forest-p2')
step('turn-bruno-2', 'turn',
     "Passons au plateau de Bruno, qui prend aussi de la nourriture. Sa forêt est vide, la première case lui donne donc un dé. Il prend le dé à deux symboles, et choisit la graine.",
     "Over to Bruno's mat, where he gains food too. His forest is empty, so the first space gives him one die. He takes the two-symbol die, and chooses the seed.",
     section=SEC, title=('Bruno choisit sa face', 'Bruno picks a face'), refs=['s1#p7'], player='p2', hl=['mat-p2'],
     beats=[beat("Sa forêt est vide", "His forest is empty", do=lambda: cube_on('cube-b2', 'forest', 0, 'p2'), hl=['forest-p2', 'cube-b2']),
            beat("Il prend le dé", "He takes the two-symbol", do=b2_take, hl=['d5', 'f-seed-b2', 'feeder'],
                 seq=[['d5'], ['f-seed-b2'], ['cube-b2']])])

# --- Tour 3 : œufs
SEC = 'eggs'
col, n, _ = A.action('grass'); assert (col, n) == (0, 2)
def a3_lay():
    A.lay('b-gnat', 2); egg_on('e-1', 'forest', 0, 0); egg_on('e-2', 'forest', 0, 1); put('cube-3', 'act-grass')
step('turn-eggs', 'turn',
     "Retour chez Alice, qui pond des œufs. Sa prairie est vide, son cube va donc sur la première case, qui donne deux œufs. Elle peut poser les œufs sur n'importe quel oiseau, sans dépasser sa limite. Elle met les deux sur le Gobemoucheron, qui en accepte trois.",
     "Back to Alice, who lays eggs. Her grassland is empty, so her cube goes on the first space, which gives two eggs. She can place eggs on any of her birds, up to each bird's limit. She puts both on the Gnatcatcher, which holds three.",
     section=SEC, title=('Alice pond', 'Alice lays eggs'), refs=['s1#p8'], player='p1', hl=['mat-p1'],
     beats=[beat("Sa prairie est vide", "Her grassland is empty", do=lambda: cube_on('cube-3', 'grass', 0), hl=['line-grass', 'cube-3']),
            beat("Elle peut poser", "She can place", hl=['b-gnat:eggs', 'sup-egg']),
            beat("Elle met les deux", "She puts both", do=a3_lay, hl=['b-gnat', 'e-1', 'e-2', 'sup-egg'],
                 seq=[['e-*'], ['cube-3']])])
col, n, _ = B.action('grass'); assert (col, n) == (0, 2)
def b3_lay():
    B.lay('b-y4', 2); egg_on('eb-1', 'wet', 0, 0, 'p2'); egg_on('eb-2', 'wet', 0, 1, 'p2'); put('cube-b3', 'act-grass-p2')
step('turn-bruno-3', 'turn',
     "Passons au plateau de Bruno, qui pond aussi. Sa prairie est vide, il gagne donc deux œufs. Il les pose sur son oiseau de marais, qui en porte deux au plus.",
     "Over to Bruno's mat, where he lays eggs too. His grassland is empty, so he gets two eggs. He puts them on his wetland bird, which holds two at most.",
     section=SEC, title=('Bruno pond', 'Bruno lays eggs'), refs=['s1#p8'], player='p2', hl=['mat-p2'],
     beats=[beat("Sa prairie est vide", "His grassland is empty", do=lambda: cube_on('cube-b3', 'grass', 0, 'p2'), hl=['grass-p2', 'cube-b3']),
            beat("Il les pose", "He puts them", do=b3_lay, hl=['b-y4', 'eb-1', 'eb-2'], seq=[['eb-*'], ['cube-b3']])])

# --- Tour 4 : cartes
SEC = 'cards'
col, n, _ = A.action('wet'); assert (col, n) == (0, 1)
def a4_take():
    put('b-kingbird', 'hand-p1', index=3); A.hand.append('b-kingbird'); put('cube-4', 'act-wet')
step('turn-draw', 'turn',
     "Retour chez Alice, qui pioche des cartes. Son marais est vide, la première case lui donne donc une carte. Elle peut la prendre parmi les trois du plateau Oiseaux, ou sur la pioche. Elle choisit le Tyran tritri.",
     "Back to Alice, who draws cards. Her wetland is empty, so the first space gives her one card. She may take it from the three on the bird tray, or from the deck. She picks the Eastern Kingbird.",
     section=SEC, title=('Alice pioche', 'Alice draws'), refs=['s1#p9'], player='p1', hl=['mat-p1'],
     beats=[beat("Son marais est vide", "Her wetland is empty", do=lambda: cube_on('cube-4', 'wet', 0), hl=['line-wet', 'cube-4']),
            beat("Elle peut la prendre", "She may take", hl=['tray', 'deck']),
            beat("Elle choisit", "She picks", do=a4_take, hl=['b-kingbird', 'tray', 'hand-p1'], seq=[['b-kingbird'], ['cube-4']])])
step('turn-draw-refill', 'turn',
     "Une place du plateau Oiseaux est maintenant vide. On ne la remplit qu'à la fin du tour d'Alice, avec la première carte de la pioche.",
     "One space on the bird tray is now empty. It is only refilled at the end of Alice's turn, with the top card of the deck.",
     section=SEC, title=('Fin du tour : plateau Oiseaux', 'End of turn: bird tray'), refs=['s1#p9'], hl=['tray'],
     beats=[beat("On ne la remplit", "It is only refilled", do=lambda: to_tray('b-d1'), hl=['tray', 'deck', 'b-d1'])])
col, n, trade = B.action('wet'); assert (col, n, trade) == (1, 1, True)
B.eggs['b-y4'] -= 1                      # échange : 1 œuf défaussé → 1 carte de plus
def b4_draw():
    put('b-d2', 'hand-p2', index=1, faceUp=True); put('b-d6', 'hand-p2', index=2, faceUp=True); B.hand += ['b-d2', 'b-d6']
    put('cube-b4', 'act-wet-p2')
step('turn-bruno-4', 'turn',
     "Passons au plateau de Bruno, qui pioche à son tour. Son marais a un oiseau, la case suivante donne donc une carte et propose un échange. Bruno défausse un œuf pour une carte de plus. Il prend les deux cartes sur la pioche.",
     "Over to Bruno's mat, where he draws too. His wetland has one bird, so the next space gives one card and offers a trade. Bruno discards an egg for one more card. He takes both cards from the top of the deck.",
     section=SEC, title=('Bruno fait un échange', 'Bruno makes a trade'), refs=['s1#p9'], player='p2', hl=['mat-p2'],
     beats=[beat("Son marais a un oiseau", "His wetland has one bird", do=lambda: cube_on('cube-b4', 'wet', 1, 'p2'),
                 hl=['wet-p2', 'cube-b4', 'p2-x-wet-1']),
            beat("Bruno défausse", "Bruno discards", do=lambda: drop('eb-2'), hl=['b-y4', 'sup-egg']),
            beat("Il prend les deux", "He takes both", do=b4_draw, hl=['deck', 'hand-p2'], seq=[['b-d2', 'b-d6'], ['cube-b4']])])

# --- Tour 5 : coût en œufs, pouvoir rose
SEC = 'egg-cost'
step('turn-egg-cost-choose', 'turn',
     "Retour chez Alice. Elle joue le Tyran tritri dans sa forêt, sur la deuxième case. Il coûte un invertébré ou un fruit, au choix. Et la deuxième colonne coûte un œuf, pris sur n'importe lequel de ses oiseaux.",
     "Let's go back to Alice's mat. She plays the Eastern Kingbird in her forest, on the second space. It costs an invertebrate or a fruit, her choice. And the second column costs one egg, taken from any of her birds.",
     section=SEC, title=('Un oiseau en deuxième colonne', 'A bird in the second column'), refs=['s1#p6'], player='p1', hl=['mat-p1'],
     beats=[beat("Elle joue", "She plays", hl=['b-kingbird', 's-forest-1'], arrows=[AR('b-kingbird', 's-forest-1')]),
            beat("Il coûte", "It costs", hl=['b-kingbird:cost', 'f-worm-3', 'f-fruit-1']),
            beat("Et la deuxième colonne", "And the second column", hl=['cost-1', 'e-2'],
                 callouts=[CO('cost-1', 'Colonne 2 : 1 œuf', 'Column 2: 1 egg', 'bottom')])])
col = A.play('b-kingbird', 'forest', ['worm'], ['b-gnat']); assert col == 1
step('turn-egg-cost', 'turn',
     "Alice pose son cube au-dessus de la deuxième colonne. Elle rend un invertébré et un œuf du Gobemoucheron à la réserve. Puis elle pose le Tyran dans sa forêt. Plus loin, les colonnes quatre et cinq coûtent deux œufs.",
     "Alice places her cube above the second column. She returns an invertebrate and one of the Gnatcatcher's eggs to the supply. Then she places the Kingbird in her forest. Further along, columns four and five cost two eggs.",
     section=SEC, title=('Alice paie un œuf', 'Alice pays an egg'), refs=['s1#p6'], hl=['cubes-p1'],
     beats=[beat("Alice pose", "Alice places", do=lambda: cube_play('cube-5', 1), hl=['cube-5', 'cost-1']),
            beat("Elle rend", "She returns", do=lambda: (spend(A, 'f-worm-3'), drop('e-2')), hl=['food-p1', 'b-gnat', 'supply'],
                 seq=[['f-worm-3'], ['e-2']]),
            beat("Puis elle pose", "Then she places", do=lambda: bird_in_row('b-kingbird', 'forest', 1), hl=['b-kingbird']),
            beat("Plus loin", "Further along", hl=['cost-3', 'cost-4'])])
SEC = 'pink'
assert B.food == ['seed', 'seed'], B.food
col = B.play('b-bruno', 'forest', ['seed']); assert col == 0
step('turn-bruno-5', 'turn',
     "Passons au plateau de Bruno. Il pose son cube, paie une graine et joue un oiseau de forêt.",
     "Over to Bruno's mat. He places his cube, pays a seed and plays a forest bird.",
     section=SEC, title=('Bruno joue en forêt', 'Bruno plays in his forest'), refs=['s1#p6'], player='p2', hl=['mat-p2'],
     beats=[beat("Il pose son cube", "He places his cube",
                 do=lambda: (cube_play('cube-b5', 0, 'p2'), spend(B, 'f-seed-b1'), bird_in_row('b-bruno', 'forest', 0, 'p2')),
                 hl=['b-bruno', 'forest-p2'], seq=[['cube-b5'], ['f-seed-b1'], ['b-bruno', 'p2-s-*']])])
assert 'forest' in stat('b-bruno', 'habs') and stat('b-kingbird', 'power') == 'pink'
step('turn-pink', 'turn',
     "Retour chez Alice. Pendant le tour de Bruno, le pouvoir rose du Tyran d'Alice s'est déclenché, car un oiseau de forêt a été joué. Alice gagne un invertébré de la réserve. Ce pouvoir ne sert qu'une fois entre deux de ses tours.",
     "Let's go back to Alice's mat. During Bruno's turn, her Kingbird's pink power triggered, because a forest bird was played. Alice gains an invertebrate from the supply. This power works only once between two of her turns.",
     section=SEC, title=('Alice réagit', 'Alice reacts'), refs=['s1#p10'], player='p1', hl=['mat-p1'],
     beats=[beat("Pendant le tour", "During Bruno's turn", hl=['b-kingbird:power', 'b-bruno'], arrows=[AR('b-bruno', 'b-kingbird')]),
            beat("Alice gagne", "Alice gains", do=lambda: gain_food(A, 'f-worm-4'), hl=['b-kingbird:power', 'f-worm-4', 'sup-worm']),
            beat("Ce pouvoir", "This power", hl=['b-kingbird:power'],
                 callouts=[CO('b-kingbird:effect', 'Une fois entre deux tours', 'Once between turns', 'bottom')])])

# --- Tour 6 : pouvoir de pose
SEC = 'white'
step('turn-white-choose', 'turn',
     "Alice joue ensuite le Merlebleu azuré dans sa prairie vide, donc sans œuf à payer. Il coûte un invertébré et un fruit, et elle a les deux.",
     "Next, Alice plays the Mountain Bluebird in her empty grassland, so there are no eggs to pay. It costs an invertebrate and a fruit, and she has both.",
     section=SEC, title=('Alice choisit', 'Alice chooses'), refs=['s1#p6'], hl=['b-bluebird', 's-grass-0'],
     arrows=[AR('b-bluebird', 's-grass-0')],
     beats=[beat("Il coûte", "It costs", hl=['b-bluebird:cost', 'f-worm-2', 'f-fruit-1'])])
col = A.play('b-bluebird', 'grass', ['worm', 'fruit']); assert col == 0
grass_in_hand = [b for b in A.hand if 'grass' in stat(b, 'habs')]
assert grass_in_hand == [], grass_in_hand
step('turn-white', 'turn',
     "Alice pose son cube et paie ses deux nourritures. Puis elle pose le Merlebleu dans sa prairie. Son pouvoir blanc n'agit qu'à ce moment. Il lui permettrait de jouer un second oiseau de prairie, mais elle n'en a pas en main.",
     "Alice places her cube and pays her two foods. Then she places the Bluebird in her grassland. Its white power works only now. It would let her play a second grassland bird, but she has none in hand.",
     section=SEC, title=('Pouvoir de pose', 'When-played power'), refs=['s1#p10'], hl=['cubes-p1'],
     beats=[beat("Alice pose", "Alice places", do=lambda: (cube_play('cube-6', 0), spend(A, 'f-worm-2', 'f-fruit-1')),
                 hl=['cube-6', 'food-p1'], seq=[['cube-6'], ['f-*']]),
            beat("Puis elle pose", "Then she places", do=lambda: bird_in_row('b-bluebird', 'grass', 0), hl=['b-bluebird']),
            beat("Son pouvoir blanc", "Its white power", hl=['b-bluebird:power']),
            beat("Il lui permettrait", "It would let", hl=['b-bluebird:effect', 'hand-p1'],
                 callouts=[CO('hand-p1', 'Aucun oiseau de prairie en main', 'No grassland bird in hand', 'top')])])

# ================================================================ special
SEC = 'feeder'
col, n, _ = B.action('forest'); assert (col, n) == (1, 1)
assert stat('b-bruno', 'power') != 'brown'
def b6_take():
    take_die('d4', 'fruit'); put('d4', 'feeder-out'); gain_food(B, 'f-fruit-b2'); put('cube-b6', 'act-forest-p2')
step('special-bruno-6', 'special',
     "Passons au plateau de Bruno, qui prend de la nourriture. Sa forêt a un oiseau, la case suivante donne donc un dé. Il prend le fruit, et il ne reste que deux graines dans la mangeoire.",
     "Over to Bruno's mat, where he gains food. His forest has one bird, so the next space gives one die. He takes the fruit, leaving only two seeds in the feeder.",
     section=SEC, title=('Bruno prend le fruit', 'Bruno takes the fruit'), refs=['s1#p7'], player='p2', hl=['mat-p2'],
     beats=[beat("Sa forêt a un oiseau", "His forest has one bird", do=lambda: cube_on('cube-b6', 'forest', 1, 'p2'), hl=['forest-p2', 'cube-b6']),
            beat("Il prend le fruit", "He takes the fruit", do=b6_take, hl=['feeder', 'f-fruit-b2'], seq=[['d4'], ['f-fruit-b2'], ['cube-b6']])])
assert feeder == ['d2', 'd3'] and all_same_face()
step('special-feeder-same', 'special',
     "Retour chez Alice, qui veut prendre de la nourriture. Tous les dés de la mangeoire montrent la même face, la graine. Dans ce cas, même s'il ne reste qu'un seul dé, le joueur peut relancer les cinq dés avant de se servir, s'il le veut.",
     "Back to Alice, who wants to gain food. All the dice in the feeder show the same face, seed. In that case, even if only one die is left, the player may reroll all five dice before taking any, if they wish.",
     section=SEC, title=('Tous les dés pareils', 'All dice the same'), refs=['s1#p7'], player='p1', hl=['mat-p1'],
     beats=[beat("Tous les dés", "All the dice", hl=['feeder', 'd2', 'd3']),
            beat("Dans ce cas", "In that case", hl=['feeder', 'feeder-out'])])
def back_in():
    for d in ['d1', 'd5', 'd4']: put(d, 'feeder')
def reroll():
    global feeder
    for d in ['d1', 'd2', 'd3', 'd4', 'd5']:
        idx = state[d]['index']; drop(d); put('r' + d[1:], 'feeder', index=idx)
    feeder = ['r1', 'r2', 'r3', 'r4', 'r5']
step('special-feeder-reroll', 'special',
     "Alice choisit de relancer, et remet les cinq dés dans la mangeoire. Puis elle les relance. Une mangeoire vide, elle, est toujours relancée, sans choix.",
     "Alice chooses to reroll, and puts all five dice back in the feeder. Then she rolls them. An empty feeder, though, is always rerolled, with no choice.",
     section=SEC, title=('Relancer', 'Rerolling'), refs=['s1#p7'], hl=['feeder', 'feeder-out'],
     beats=[beat("Alice choisit", "Alice chooses", do=back_in, hl=['feeder']),
            beat("Puis elle les relance", "Then she rolls", do=reroll, hl=['feeder']),
            beat("Une mangeoire vide", "An empty feeder", hl=['feeder'])])
col, n, _ = A.action('forest'); assert (col, n) == (2, 2)
def a7_take():
    take_die('r1', 'fish'); take_die('r2', 'seed'); put('r1', 'feeder-out'); put('r2', 'feeder-out')
    gain_food(A, 'f-fish-2'); gain_food(A, 'f-seed-2')
step('special-feeder-take', 'special',
     "Sa forêt a deux oiseaux, son cube va donc sur la première case libre, la troisième, qui donne deux dés. Elle prend un poisson et une graine.",
     "Her forest has two birds, so her cube goes on the first empty space, the third one, which gives two dice. She takes a fish and a seed.",
     section=SEC, title=('Deux dés', 'Two dice'), refs=['s1#p7'], hl=['line-forest', 'cube-7'],
     beats=[beat("Sa forêt a deux", "Her forest has two", do=lambda: cube_on('cube-7', 'forest', 2), hl=['line-forest', 'cube-7']),
            beat("Elle prend", "She takes", do=a7_take, hl=['feeder', 'f-fish-2', 'f-seed-2'], seq=[['r1', 'r2'], ['f-*']])])
SEC = 'hop'
visited, active = A.brown_right_to_left('forest'); assert visited == ['b-kingbird', 'b-gnat'] and active == ['b-gnat']
step('special-hop-pink', 'special',
     "Le cube revient d'une case, sur le Tyran. Son pouvoir est rose, il n'agit que pendant le tour des autres joueurs. Il ne s'active donc pas ici.",
     "The cube moves back one space, onto the Kingbird. Its power is pink, so it only works during other players' turns. It does not trigger here.",
     section=SEC, title=('Sur le Tyran', 'Onto the Kingbird'), refs=['s1#p4', 's1#p10'], hl=['cube-7'],
     beats=[beat("Le cube revient", "The cube moves", do=lambda: cube_on('cube-7', 'forest', 1), hl=['cube-7', 'b-kingbird']),
            beat("Son pouvoir est rose", "Its power is pink", hl=['cube-7', {'target': 'b-kingbird:power', 'style': 'danger'}])])
step('special-hop-brown', 'special',
     "Le cube recule encore, sur le Gobemoucheron. Son pouvoir marron s'active, et Alice gagne un invertébré.",
     "The cube moves back again, onto the Gnatcatcher. Its brown power triggers, and Alice gains an invertebrate.",
     section=SEC, title=('Sur le Gobemoucheron', 'Onto the Gnatcatcher'), refs=['s1#p4', 's1#p10'], hl=['cube-7'],
     beats=[beat("Le cube recule", "The cube moves", do=lambda: cube_on('cube-7', 'forest', 0), hl=['cube-7', 'b-gnat']),
            beat("Son pouvoir marron", "Its brown power", do=lambda: gain_food(A, 'f-worm-5'), hl=['b-gnat:power', 'f-worm-5', 'sup-worm'])])
step('special-hop-end', 'special',
     "Le cube finit tout à gauche, sur l'action de la forêt.",
     "The cube ends up all the way on the left, on the forest action.",
     section=SEC, title=("Sur l'action", 'On the action'), refs=['s1#p4'], hl=['cube-7'],
     beats=[beat("Le cube finit", "The cube ends", do=lambda: put('cube-7', 'act-forest'), hl=['cube-7', 'act-forest'])])
col, n, trade = B.action('wet'); assert (col, n) == (1, 1)
assert stat('b-y4', 'power') == 'pink'
def b7_draw():
    put('b-d7', 'hand-p2', index=3, faceUp=True); B.hand.append('b-d7')
step('special-bruno-7', 'special',
     "Passons au plateau de Bruno, qui pioche au marais. La case suivante donne une carte, qu'il prend sur la pioche. Son cube revient ensuite sur son oiseau de marais. Le pouvoir de cet oiseau est rose, il ne s'active donc pas pendant son propre tour.",
     "Over to Bruno's mat, where he draws cards with his wetland. The next space gives one card, which he takes from the deck. His cube then moves back onto his wetland bird. That bird's power is pink, so it does not trigger on his own turn.",
     section=SEC, title=('Un pouvoir rose au tour de Bruno', "A pink power on Bruno's turn"), refs=['s1#p9', 's1#p10'], player='p2', hl=['mat-p2'],
     beats=[beat("La case suivante donne", "The next space gives", do=lambda: (cube_on('cube-b7', 'wet', 1, 'p2'), b7_draw()),
                 hl=['wet-p2', 'deck', 'hand-p2'], seq=[['cube-b7'], ['b-d7']]),
            beat("Son cube revient", "His cube then", do=lambda: cube_on('cube-b7', 'wet', 0, 'p2'), hl=['cube-b7', 'b-y4']),
            beat("Le pouvoir de cet oiseau", "That bird's power", do=lambda: put('cube-b7', 'act-wet-p2'),
                 hl=[{'target': 'b-y4:power', 'style': 'danger'}, 'act-wet-p2'])])

SEC = 'two-for-one'
assert A.food.count('fish') == 1 and A.cubes == 1
step('special-two-for-one-choose', 'special',
     "Retour chez Alice, pour son dernier cube. Elle veut le Pélican d'Amérique, qui coûte deux poissons, mais elle n'en a qu'un. Quand on joue un oiseau, deux nourritures quelconques peuvent remplacer une nourriture au choix.",
     "Back to Alice, for her last cube. She wants the American White Pelican, which costs two fish, but she has only one. When playing a bird, any two foods can stand in for any one food.",
     section=SEC, title=('Il manque un poisson', 'One fish short'), refs=['s1#p6'], player='p1', hl=['mat-p1'],
     beats=[beat("Elle veut", "She wants", hl=['b-pelican:cost', 'f-fish-2'], arrows=[AR('b-pelican', 's-wet-0')]),
            beat("Quand on joue", "When playing", hl=['f-seed-2', 'f-worm-4'],
                 callouts=[CO('food-p1', '2 nourritures = 1 au choix', '2 foods = any 1', 'top')])])
col = A.play('b-pelican', 'wet', ['fish', 'seed', 'worm']); assert col == 0 and A.cubes == 0
step('special-two-for-one', 'special',
     "Alice pose son dernier cube au-dessus de la première colonne. Elle paie son seul poisson, et pour le second poisson qui lui manque, elle donne deux autres nourritures, une graine et un invertébré. Enfin, elle pose le Pélican dans son marais.",
     "Alice places her last cube above the first column. She pays her only fish, and for the missing second fish, she gives two other foods, a seed and an invertebrate. Finally, she places the Pelican in her wetland.",
     section=SEC, title=('Deux pour un', 'Two for one'), refs=['s1#p6'], hl=['cubes-p1'],
     beats=[beat("Alice pose", "Alice places", do=lambda: cube_play('cube-8', 0), hl=['cube-8', 'cost-0']),
            beat("Elle paie", "She pays", do=lambda: spend(A, 'f-fish-2', 'f-seed-2', 'f-worm-4'), hl=['food-p1', 'supply'],
                 seq=[['f-fish-2'], ['f-seed-2', 'f-worm-4']]),
            beat("Enfin", "Finally", do=lambda: bird_in_row('b-pelican', 'wet', 0), hl=['b-pelican'])])

# --- Effets des pouvoirs marron qui rapportent des points
SEC = 'cache'
saved = {k: copy.deepcopy(state[k]) for k in ('b-kestrel', 'b-pelican')}
show('b-kestrel', 60, 80, 2.4, index=2); show('b-pelican', 360, 80, 2.4, index=3)
# Cartes glissées : posées en même temps que le Pélican, avec un rang plus bas, pour être dessinées dessous.
put('tk-1', 'showcase', x=392, y=128, scale=2.4, rotate=9, index=0, faceUp=False)
put('tk-2', 'showcase', x=332, y=122, scale=2.4, rotate=-8, index=1, faceUp=False)
step('special-effects', 'special',
     "Certains pouvoirs marron laissent une trace sur la carte. La Crécerelle, défaussée au début, est un prédateur, reconnaissable à sa tête de mort. Elle chasse et stocke sa proie sur sa carte. Le Pélican, lui, glisse des cartes sous sa carte.",
     "Some brown powers leave something on the card. The Kestrel, discarded at the start, is a predator, marked with a skull. It hunts and caches its prey on its card. The Pelican tucks cards under its card.",
     section=SEC, title=("Effets d'activation", 'Activation effects'), refs=['s1#p9', 's1#p10'], hl=['b-kestrel', 'b-pelican'],
     beats=[beat("La Crécerelle", "The Kestrel", hl=['b-kestrel:effect'],
                 callouts=[CO('b-kestrel:effect', '💀 Prédateur : stocke sa proie', '💀 Predator: caches its prey', 'bottom')]),
            beat("Le Pélican", "The Pelican", hl=['b-pelican:effect'],
                 callouts=[CO('b-pelican:effect', "Glisse 2 cartes sous l'oiseau", 'Tucks 2 cards under the bird', 'bottom')])])
def cache_tuck():
    put('f-rodent-2', 'showcase', x=160, y=130, scale=1.8, index=4)
def put_back():
    # Rangement de la vitrine à la fin de l'étape, pour que la bascule vers Bruno parte d'un plateau propre.
    drop('tk-1'); drop('tk-2'); drop('f-rodent-2')
    for k, v in saved.items(): state[k] = copy.deepcopy(v)
step('special-effects-points', 'special',
     "Voici une proie stockée et deux cartes glissées. En fin de partie, chacune rapporte un point. Une nourriture stockée ne peut plus être dépensée.",
     "Here are one cached prey and two tucked cards. At the end of the game, each one scores a point. Cached food can no longer be spent.",
     section=SEC, title=('Stocker et glisser', 'Cache and tuck'), refs=['s1#p5', 's1#p10'], hl=['b-kestrel'],
     beats=[beat("Voici une proie", "Here are one cached", do=cache_tuck, hl=['f-rodent-2', 'tk-1', 'tk-2', 'b-pelican'],
                 ),
            beat("En fin de partie", "At the end of the game", hl=['f-rodent-2', 'tk-1', 'tk-2', 'b-pelican'],
                 callouts=[CO('f-rodent-2', 'Nourriture stockée : 1 point', 'Cached food: 1 point', 'top'),
                           CO('tk-1', '2 cartes glissées : 1 point chacune', '2 tucked cards: 1 point each', 'right')]),
            beat("Une nourriture stockée", "Cached food", do=put_back, end=True, hl=['b-pelican'])])

# ================================================================ end
SEC = 'round-end'
col, n, _ = B.action('grass'); assert (col, n) == (0, 2)
def b8_lay():
    B.lay('b-bruno', 2); egg_on('eb-3', 'forest', 0, 0, 'p2'); egg_on('eb-4', 'forest', 0, 1, 'p2'); put('cube-b8', 'act-grass-p2')
step('end-bruno-8', 'end',
     "Passons au plateau de Bruno, pour son dernier cube. Il pond des œufs, et sa prairie vide lui en donne deux. Il les pose sur son oiseau de forêt. Les deux joueurs ont posé leurs huit cubes, la manche est donc finie.",
     "Over to Bruno's mat, for his last cube. He lays eggs, and his empty grassland gives him two. He puts them on his forest bird. Both players have placed all eight cubes, so the round is over.",
     section=SEC, title=('Les derniers cubes', 'The last cubes'), refs=['s1#p8', 's1#p11'], player='p2', hl=['mat-p2'],
     beats=[beat("Il pond des œufs", "He lays eggs", do=lambda: cube_on('cube-b8', 'grass', 0, 'p2'), hl=['grass-p2', 'cube-b8']),
            beat("Il les pose", "He puts them", do=b8_lay, hl=['b-bruno', 'eb-3', 'eb-4'], seq=[['eb-*'], ['cube-b8']]),
            beat("Les deux joueurs", "Both players", hl=['cubes-p2'])])
assert A.cubes == 0 and B.cubes == 0
forest = (len(A.rows['forest']), len(B.rows['forest'])); assert forest == (2, 1)
step('end-round-goal', 'end',
     "Retour chez Alice. On classe les joueurs sur l'objectif de la manche, le plus d'oiseaux en forêt. Alice en a deux, Bruno un seul. Chacun reprend un cube et le pose sur la case de son rang, Alice première, Bruno deuxième.",
     "Let's go back to Alice's mat. Players are ranked on the round's goal, most birds in the forest. Alice has two, Bruno only one. Each takes back a cube and places it on their ranking space, Alice first, Bruno second.",
     section=SEC, title=("L'objectif de la manche", "The round's goal"), refs=['s1#p5', 's1#p11'], player='p1', hl=['mat-p1'],
     beats=[beat("On classe", "Players are ranked", hl=['g1', 'goal-r1']),
            beat("Alice en a deux", "Alice has two", hl=['forest', 'forest-p2']),
            beat("Chacun reprend", "Each takes back", do=lambda: (goal_cube('cube-8', 1, 1), goal_cube('cube-b8', 1, 2)),
                 hl=['goal-r1', 'gp1-1', 'gp1-2'], seq=[['cube-8'], ['cube-b8']],
                 callouts=[CO('gp1-2', '4 points pour Alice, 1 pour Bruno', '4 points for Alice, 1 for Bruno', 'right')])])
def tray_out():
    for b in ['b-d1', 'b-t2', 'b-t3']: discard(b)
def tray_in():
    for b in ['b-d3', 'b-d4', 'b-d5']: to_tray(b)
step('end-round-tray', 'end',
     "On défausse ensuite les trois cartes du plateau Oiseaux. Puis on en retourne trois nouvelles depuis la pioche.",
     "Next, the three cards on the bird tray are discarded. Then three new ones are turned over from the deck.",
     section=SEC, title=('Plateau Oiseaux renouvelé', 'Fresh bird tray'), refs=['s1#p11'], hl=['tray'],
     beats=[beat("On défausse", "Next, the three", do=tray_out, hl=['tray', 'discard']),
            beat("Puis on en retourne", "Then three new", do=tray_in, hl=['tray', 'deck'])])
def cubes_back():
    for k in range(1, 8): put(f'cube-{k}', 'cubes-p1')
    for k in range(1, 8): put(f'cube-b{k}', 'cubes-p2')
step('end-round-cubes', 'end',
     "Chacun reprend ses autres cubes. Le cube posé sur l'objectif ne revient pas, chacun n'a donc plus que sept cubes pour la manche deux. Puis six à la manche trois, et cinq à la dernière.",
     "Everyone takes back their other cubes. The cube on the goal stays there, so only seven are left for round two. Then six in round three, and five in the last round.",
     section=SEC, title=('Les cubes reviennent', 'Cubes come back'), refs=['s1#p5', 's1#p11'], hl=['cubes-p1', 'mat-p2'],
     beats=[beat("Chacun reprend", "Everyone takes back", do=cubes_back, hl=['cubes-p1', 'mat-p2']),
            beat("Le cube posé", "The cube on the goal", hl=['cubes-p1', 'cube-8'],
                 callouts=[CO('cubes-p1', 'Manche 2 : 7 cubes', 'Round 2: 7 cubes', 'top')]),
            beat("Puis six", "Then six", hl=['cubes-p1'],
                 callouts=[CO('cubes-p1', 'Manche 3 : 6 · manche 4 : 5', 'Round 3: 6 · round 4: 5', 'top')])])
assert [8 - r for r in range(4)] == CUBES_PER_ROUND
step('end-first-player', 'end',
     "Enfin, le jeton Premier joueur passe au joueur suivant. C'est Bruno qui commencera la manche deux.",
     "Finally, the first-player token passes to the next player. Bruno will start round two.",
     section=SEC, title=('Nouveau premier joueur', 'New first player'), refs=['s1#p11'], hl=['first', 'first-p1'],
     beats=[beat("Enfin", "Finally", do=lambda: put('first', 'first-p2'), hl=['first', 'mat-p2'])])

# --- Fin de la manche 4 : plateaux remplis, un cube par objectif et par joueur
SEC = 'game-end'
dis = {k: v for k, v in state.items() if v['zone'] in ('discard', 'bonus-discard')}
final_board()
assert {k: v for k, v in state.items() if v['zone'] in ('discard', 'bonus-discard')} == dis, 'défausses de fin ≠ partie rejouée'
def goal_points(r, k, tied):
    pts = PLACE_PTS[r - 1]
    if not tied: return pts[k - 1]
    return (pts[k - 1] + (pts[k] if k < 3 else 0)) // 2
alice_goals = sum(goal_points(r, ka, ka == kb) for r, (_, ka, _, kb) in ranks.items())
bruno_goals = sum(goal_points(r, kb, ka == kb) for r, (_, ka, _, kb) in ranks.items())
assert goal_points(3, 1, True) == 4
step('end-round-4', 'end',
     "Avançons jusqu'à la fin de la quatrième manche. Les deux plateaux se sont remplis d'oiseaux. Chaque tuile Objectif porte maintenant un cube de chaque joueur.",
     "Let's skip ahead to the end of round four. Both mats have filled up with birds. Each goal tile now holds one cube from each player.",
     section=SEC, title=('Après quatre manches', 'After four rounds'), refs=['s1#p5', 's1#p11'], full=True, hl=['mat-p1'],
     beats=[beat("Les deux plateaux", "Both mats", hl=['mat-p1', 'mat-p2']),
            beat("Chaque tuile Objectif", "Each goal tile", hl=['goals'])])
step('end-bruno-final', 'end',
     "Passons au plateau de Bruno, rempli lui aussi. Il a huit oiseaux, des œufs, et trois cartes glissées sous un oiseau de marais.",
     "Over to Bruno's mat, which has filled up too. He has eight birds, some eggs, and three cards tucked under a wetland bird.",
     section=SEC, title=('Le plateau de Bruno', "Bruno's mat"), refs=['s1#p5'], player='p2', hl=['mat-p2'],
     beats=[beat("Il a huit oiseaux", "He has eight birds", hl=['forest-p2', 'grass-p2', 'wet-p2', 'tuck-mark-b'])])
assert sum(len(v) for v in FINAL_B.values()) == 8
step('end-goal-tie', 'end',
     "Retour au plateau d'Alice. À la manche trois, Alice et Bruno sont à égalité en tête. On additionne les points de la première et de la deuxième place, six plus trois, et on les partage. Neuf divisé par deux, arrondi à l'inférieur, donne quatre points chacun.",
     "Back to Alice's mat. In round three, Alice and Bruno tie for first. The points for first and second place are added, six plus three, and split between them. Nine divided by two, rounded down, gives four points each.",
     section=SEC, title=('Égalité sur un objectif', 'A tie on a goal'), refs=['s1#p11'], player='p1', hl=['mat-p1'],
     beats=[beat("À la manche trois", "In round three", hl=['goal-r3', 'cube-6', 'cube-b6']),
            beat("On additionne", "The points for first", hl=['gp3-1', 'gp3-2']),
            beat("Neuf divisé", "Nine divided", hl=['goal-r3'],
                 callouts=[CO('g3', 'Égalité : (6 + 3) ÷ 2 = 4 points chacun', 'Tie: (6 + 3) ÷ 2 = 4 points each', 'top')])])

# --- Carnet de score
birds_pts = {pid: sum(stat(b, 'pts') for bs in fin.values() for b in bs) for pid, fin in (('p1', FINAL), ('p2', FINAL_B))}
BONUS_PTS = {'p1': 3, 'p2': 4}        # cartes Bonus anonymes : points selon leur condition
VALUES = {'birds': (birds_pts['p1'], birds_pts['p2']), 'bonus': (BONUS_PTS['p1'], BONUS_PTS['p2']),
          'goals': (alice_goals, bruno_goals), 'eggs': (eggs_tot['p1'], eggs_tot['p2']),
          'cached': (CACHED['p1'], CACHED['p2']), 'tucked': (TUCKED['p1'], TUCKED['p2'])}
VALUES['total'] = tuple(sum(v[i] for v in VALUES.values()) for i in (0, 1))
for rid, (va, vb) in VALUES.items():
    score_cell(rid, 'p1', va); score_cell(rid, 'p2', vb)
NUM = {1: 'un', 2: 'deux', 3: 'trois', 4: 'quatre', 5: 'cinq', 6: 'six', 7: 'sept', 8: 'huit', 9: 'neuf', 10: 'dix',
       11: 'onze', 12: 'douze', 13: 'treize', 14: 'quatorze', 15: 'quinze', 16: 'seize', 17: 'dix-sept', 18: 'dix-huit',
       19: 'dix-neuf', 20: 'vingt', 21: 'vingt et un', 22: 'vingt-deux', 23: 'vingt-trois', 24: 'vingt-quatre', 25: 'vingt-cinq',
       26: 'vingt-six', 27: 'vingt-sept', 28: 'vingt-huit', 29: 'vingt-neuf', 30: 'trente', 31: 'trente et un', 32: 'trente-deux',
       33: 'trente-trois', 34: 'trente-quatre', 35: 'trente-cinq', 36: 'trente-six', 37: 'trente-sept', 38: 'trente-huit',
       39: 'trente-neuf', 40: 'quarante'}
def fr_num(n):
    if n in NUM: return NUM[n]
    tens = {40: 'quarante', 50: 'cinquante', 60: 'soixante'}[n // 10 * 10]
    u = n % 10
    return tens if u == 0 else (f'{tens} et un' if u == 1 else f'{tens}-{NUM[u]}')
EN = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven', 'twelve', 'thirteen',
      'fourteen', 'fifteen', 'sixteen', 'seventeen', 'eighteen', 'nineteen']
def en_num(n):
    if n < 20: return EN[n]
    t = ['', '', 'twenty', 'thirty', 'forty', 'fifty', 'sixty', 'seventy'][n // 10]
    return t if n % 10 == 0 else f'{t}-{EN[n % 10]}'
def fill(*rids):
    def run():
        for rid in rids:
            for pid in ('p1', 'p2'): put(f'sv-{rid}-{pid}', 'sheet', **cell_pos(rid, pid), index=10)
    return run
(ba, bb), (ga, gb), (ea, eb_) = VALUES['birds'], VALUES['goals'], VALUES['eggs']
ta, tb = VALUES['total']
assert ta > tb
put('pad', 'sheet', x=6, y=4, index=0)
step('end-score-birds', 'end',
     f"On compte les points sur le carnet de score, ligne par ligne. D'abord, les points de plume des oiseaux de chaque joueur. Alice en a {fr_num(ba)}, Bruno {fr_num(bb)}.",
     f"Points are counted on the score pad, line by line. First, the feather points on each player's birds. Alice has {en_num(ba)}, Bruno {en_num(bb)}.",
     section=SEC, title=('Les oiseaux', 'Birds'), refs=['s1#p5'], hl=['pad'],
     beats=[beat("D'abord, les points", "First, the feather", hl=['pad:birds', 'forest', 'grass', 'wet']),
            beat("Alice en a", "Alice has", do=fill('birds'), hl=['pad:birds', 'sv-birds-p1', 'sv-birds-p2'])])
step('end-score-goals', 'end',
     f"Puis les cartes Bonus. Chacune a sa propre condition, par exemple les oiseaux de grande envergure, ou ceux qui ont une couleur dans leur nom. Alice marque {fr_num(BONUS_PTS['p1'])} points, Bruno {fr_num(BONUS_PTS['p2'])}. Viennent ensuite les objectifs de manche, lus sur le plateau Objectifs. Alice en marque {fr_num(ga)}, Bruno {fr_num(gb)}.",
     f"Then the bonus cards. Each has its own condition, for example birds with a large wingspan, or those with a color in their name. Alice scores {en_num(BONUS_PTS['p1'])} points, Bruno {en_num(BONUS_PTS['p2'])}. Next come the round goals, read from the goal board. Alice scores {en_num(ga)}, Bruno {en_num(gb)}.",
     section=SEC, title=('Bonus et objectifs', 'Bonus and goals'), refs=['s1#p5'], hl=['pad:bonus', 'bonus-1'],
     beats=[beat("Chacune a sa propre", "Each has its own", hl=['bonus-1'],
                 callouts=[CO('bonus-1', 'Condition secrète, ex. grande envergure', 'Secret condition, e.g. large wingspan', 'right')]),
            beat("Alice marque", "Alice scores " + en_num(BONUS_PTS['p1']), do=fill('bonus'), end=False, hl=['pad:bonus', 'sv-bonus-p1', 'sv-bonus-p2']),
            beat("Viennent ensuite", "Next come", hl=['pad:goals', 'goals']),
            beat("Alice en marque", "Alice scores " + en_num(ga), do=fill('goals'), end=False, hl=['pad:goals', 'sv-goals-p1', 'sv-goals-p2'])])
EGG_IDS = [f'e-{k}' for k in range(1, eggs_tot['p1'] + 1)]
fill('eggs')()   # la voix commence par les œufs : leur score est dans l'état de l'étape
step('end-score-tokens', 'end',
     "Enfin, un point par œuf sur les oiseaux. Un point par nourriture stockée. Et un point par carte glissée sous un oiseau.",
     "Finally, one point per egg on each player's birds. One point per cached food. And one point per card tucked under a bird.",
     section=SEC, title=('Œufs, nourriture stockée, cartes glissées', 'Eggs, cached food, tucked cards'), refs=['s1#p5'], hl=['pad:eggs', 'sv-eggs-p1', 'sv-eggs-p2', *EGG_IDS],
     beats=[beat("Un point par nourriture", "One point per cached", do=fill('cached'), end=False, hl=['pad:cached', 'sv-cached-p1', 'sv-cached-p2', 'f-rodent-2']),
            beat("Et un point", "And one point", do=fill('tucked'), end=False, hl=['pad:tucked', 'sv-tucked-p1', 'sv-tucked-p2', 'tuck-mark'])])
step('end-score-total', 'end',
     f"Le plus haut total gagne. Alice l'emporte, {fr_num(ta)} à {fr_num(tb)}. En cas d'égalité, c'est le joueur qui a le plus de nourriture inutilisée qui gagne.",
     f"The highest total wins. Alice wins, {en_num(ta)} to {en_num(tb)}. If there is a tie, the player with the most unused food wins.",
     section=SEC, title=('Le gagnant', 'The winner'), refs=['s1#p5'], hl=['pad:total'],
     beats=[beat("Alice l'emporte", "Alice wins", do=fill('total'), hl=['pad:total', 'sv-total-p1', 'sv-total-p2']),
            beat("En cas d'égalité", "If there is a tie", hl=['food-p1', 'pad:total'])])

# ================================================================ sortie
sc = {
    '$schema': '../../schema/scenario.schema.json',
    'schemaVersion': '0.1',
    'game': {
        'slug': 'wingspan', 'title': T('Wingspan', 'Wingspan'),
        'tagline': T("Chaque joueur attire les plus beaux oiseaux sur son plateau pour marquer le plus de points en quatre manches.",
                     'Each player attracts the finest birds to their mat to score the most points over four rounds.'),
        'languages': ['fr', 'en'], 'players': [1, 5], 'durationMin': 70, 'age': 10, 'year': 2019,
        'publisher': 'Stonemaier Games (VF : Matagot)', 'designers': ['Elizabeth Hargrave'],
        'sources': [
            {'id': 's1', 'label': 'Wingspan — Livret de règles VF (Matagot / Stonemaier, 2019)',
             'url': 'https://ilo307.fidelio.ca/Public/pdf/MT-WING-001_REGLES.pdf', 'accessed': '2026-12-05'},
            {'id': 's2', 'label': 'Wingspan — Rulebook (Stonemaier Games)',
             'url': 'https://concordlibrary.org/uploads/pages/doc/WS_OE_Rulebook_r9.pdf', 'accessed': '2026-12-05'},
        ],
    },
    'board': {'width': BOARD_W, 'height': BOARD_H, 'cardSize': [CW, CH], 'tokenSize': 26},
    'players': [{'id': 'p1', 'name': T('Alice', 'Alice'), 'color': ALICE}, {'id': 'p2', 'name': T('Bruno', 'Bruno'), 'color': BRUNO}],
    'zones': zones, 'components': comps,
    'chapters': [
        {'id': 'goal', 'title': T('But du jeu', 'Goal')},
        {'id': 'components', 'title': T('Matériel', 'Components'), 'sections': [
            {'id': 'mat', 'title': T('Le plateau Joueur', 'The player mat')},
            {'id': 'card', 'title': T('Une carte Oiseau', 'A bird card')},
            {'id': 'common', 'title': T('Le matériel commun', 'Shared components')}]},
        {'id': 'setup', 'title': T('Mise en place', 'Setup')},
        {'id': 'turn', 'title': T('Tour de jeu', 'Playing a round'), 'sections': [
            {'id': 'round', 'title': T('Manche et tour', 'Rounds and turns')},
            {'id': 'play', 'title': T('Jouer un oiseau', 'Play a bird')},
            {'id': 'food', 'title': T('Gagner de la nourriture', 'Gain food')},
            {'id': 'eggs', 'title': T('Pondre des œufs', 'Lay eggs')},
            {'id': 'cards', 'title': T('Piocher des cartes', 'Draw cards')},
            {'id': 'egg-cost', 'title': T('Le coût en œufs', 'Egg cost')},
            {'id': 'pink', 'title': T('Pouvoirs roses', 'Pink powers')},
            {'id': 'white', 'title': T('Pouvoir de pose', 'When-played powers')}]},
        {'id': 'special', 'title': T('Cas particuliers', 'Special cases'), 'sections': [
            {'id': 'feeder', 'title': T('La mangeoire', 'The birdfeeder')},
            {'id': 'hop', 'title': T('Oiseau par oiseau', 'Bird by bird')},
            {'id': 'two-for-one', 'title': T('Deux pour un', 'Two for one')},
            {'id': 'cache', 'title': T('Stocker et glisser', 'Cache and tuck')}]},
        {'id': 'end', 'title': T('Fin de partie', 'End of game'), 'sections': [
            {'id': 'round-end', 'title': T('Fin de manche', 'End of a round')},
            {'id': 'game-end', 'title': T('Décompte final', 'Final scoring')}]},
    ],
    'steps': steps,
}
with open(OUT, 'w') as fh:
    json.dump(sc, fh, ensure_ascii=False, indent=1); fh.write('\n')
print(len(steps), 'étapes · score', VALUES)
