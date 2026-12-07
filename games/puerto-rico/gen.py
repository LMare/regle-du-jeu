#!/usr/bin/env python3
"""Génère games/puerto-rico/scenario.json en rejouant la partie d'exemple ; les règles sont vérifiées par des assertions.

Usage : python3 games/puerto-rico/gen.py [sortie.json]   (défaut : scenario.json à côté du script)
On modifie ce script, jamais scenario.json à la main (il serait écrasé)."""
import json, copy, os, sys

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), 'scenario.json')
T = lambda fr, en: {"fr": fr, "en": en}

# ------------------------------------------------------------------ données
GOODS = {  # id: fr, en, couleur, texte, icône, prix
    "corn":    ("Maïs", "Corn", "#f2c94c", "#3a2a00", "🌽", 0),
    "indigo":  ("Indigo", "Indigo", "#3e5fb0", "#ffffff", "🔷", 1),
    "sugar":   ("Sucre", "Sugar", "#f4f1e6", "#3a2a00", "🍬", 2),
    "tobacco": ("Tabac", "Tobacco", "#c4956a", "#2a1800", "🍂", 3),
    "coffee":  ("Café", "Coffee", "#5b3a24", "#ffffff", "☕", 4),
}
QUARRY = ("Carrière", "Quarry", "#9aa0a6", "#1d1d1d", "⛏️")
VIOLET, VIOLET_BAND = "#ece3f5", "#7d5aa6"

PLAYERS = [("p1", "Alice", "#c0392b"), ("p2", "Bruno", "#2e86c1"), ("p3", "Chloé", "#27ae60")]
NAME = {p: n for p, n, _ in PLAYERS}

zones, comps, steps = [], [], []
cdef = {}


def comp(c):
    c.setdefault("image", None)
    assert c["id"] not in cdef, c["id"]
    cdef[c["id"]] = c
    comps.append(c)
    return c["id"]


def zone(z):
    zones.append(z)
    return z["id"]


# ------------------------------------------------------------------ zones
MAT = [8, 8, 632, 676]
for p, n, _ in PLAYERS:
    s = "" if p == "p1" else ""
    zone({"id": f"mat-{p}", "kind": "group", "owner": p, "label": T(f"Domaine de {n}" if n != "Alice" else "Domaine d'Alice",
          f"{n}'s estate"), "rect": MAT,
          **({} if p == "p1" else {"view": {"x": 8 if p == "p2" else 150, "y": 694, "scale": 0.2}})})
    zone({"id": f"island-{p}", "kind": "area", "layout": "free", "group": f"mat-{p}",
          "label": T("Île : 12 cases (plantations, carrières)", "Island: 12 spaces (plantations, quarries)"), "rect": [18, 308, 612, 206]})
    zone({"id": f"city-{p}", "kind": "area", "layout": "free", "group": f"mat-{p}",
          "label": T("Cité : 12 cases (bâtiments)", "City: 12 spaces (buildings)"), "rect": [18, 36, 612, 262]})
    zone({"id": f"sanjuan-{p}", "kind": "row", "group": f"mat-{p}", "gap": 6,
          "label": T("San Juan : colons en attente", "San Juan: waiting colonists"), "rect": [18, 524, 300, 70]})
    zone({"id": f"gold-{p}", "kind": "row", "group": f"mat-{p}", "gap": 4,
          "label": T("Doublons", "Doubloons"), "rect": [328, 524, 302, 70]})
    zone({"id": f"goods-{p}", "kind": "row", "group": f"mat-{p}", "gap": 6,
          "label": T("Marchandises", "Goods"), "rect": [18, 604, 300, 72]})
    zone({"id": f"vp-{p}", "kind": "row", "group": f"mat-{p}", "gap": 3,
          "label": T("Jetons de points de victoire", "Victory point chips"), "rect": [328, 604, 302, 72]})

ROLES = [  # id, fr, en, icône, action fr/en, privilège fr/en
    ("settler", "Paysan", "Settler", "🌴", "Plantation", "Plantation", "★ ou carrière", "★ or quarry"),
    ("mayor", "Maire", "Mayor", "👥", "Colons", "Colonists", "★ +1 colon", "★ +1 colonist"),
    ("builder", "Bâtisseur", "Builder", "🔨", "Construire", "Build", "★ −1 doublon", "★ −1 doubloon"),
    ("craftsman", "Producteur", "Craftsman", "🏭", "Production", "Production", "★ +1 baril", "★ +1 good"),
    ("trader", "Marchand", "Trader", "⚖️", "Vendre 1 baril", "Sell 1 good", "★ +1 doublon", "★ +1 doubloon"),
    ("captain", "Capitaine", "Captain", "⛵", "Expédier", "Ship goods", "★ +1 point", "★ +1 point"),
]
X0 = 655
# --- Rôles choisis : sous les domaines, à côté des vignettes
for i, (p, n, _) in enumerate(PLAYERS):
    zone({"id": f"taken-{p}", "kind": "slot", "layout": "free", "owner": p, "label": T((f"Rôle d'{n}" if n[0] in "AEIOUÉ" else f"Rôle de {n}"), f"{n}'s role"),
          "rect": [292 + i * 116, 694, 108, 160]})
# --- Rôles disponibles
zone({"id": "roles", "kind": "area", "layout": "free", "label": T("Rôles disponibles", "Available roles"), "rect": [X0, 8, 737, 158]})
# --- État de la phase
zone({"id": "phase", "kind": "group", "label": T("Plateau commun", "Shared board"), "rect": [X0, 176, 737, 228]})
zone({"id": "plant-row", "kind": "row", "group": "phase", "label": T("Plantations visibles", "Face-up plantations"), "rect": [665, 200, 310, 120]})
zone({"id": "col-ship", "kind": "area", "group": "phase", "label": T("Bateau de colons", "Colonist ship"), "rect": [990, 200, 160, 120], "gap": 8})
zone({"id": "th", "kind": "area", "group": "phase", "label": T("Commerce", "Trading"), "rect": [1165, 200, 100, 120], "places": {"count": 4, "size": [30, 30]}})
zone({"id": "th-prices", "kind": "area", "layout": "free", "group": "phase", "rect": [1273, 222, 80, 98]})
zone({"id": "trading", "kind": "area", "hidden": True, "layout": "free", "group": "phase", "rect": [1165, 200, 188, 120]})
for cap, x in ((4, 665), (5, 841), (6, 1053)):
    zone({"id": f"ship{cap}", "kind": "row", "gap": 6, "group": "phase", "label": T(f"Navire : {cap} places", f"Cargo ship: {cap} spaces"),
          "rect": [x, 332, 20 + cap * 30 + (cap - 1) * 6, 62], "places": {"count": cap, "size": [30, 30]}})
# --- Réserve
zone({"id": "reserve", "kind": "group", "label": T("Réserve", "Supply"), "rect": [X0, 414, 300, 440]})
zone({"id": "supply", "kind": "row", "group": "reserve", "label": T("Marchandises", "Goods"), "rect": [665, 438, 280, 70]})
zone({"id": "plant-deck", "kind": "pile", "group": "reserve", "label": T("Pioche", "Draw pile"), "rect": [665, 518, 135, 100]})
zone({"id": "plant-discard", "kind": "pile", "group": "reserve", "label": T("Défausse", "Discard"), "rect": [810, 518, 135, 100]})
zone({"id": "quarries", "kind": "pile", "group": "reserve", "label": T("Carrières", "Quarries"), "rect": [665, 628, 135, 100]})
zone({"id": "col-supply", "kind": "pile", "group": "reserve", "label": T("Colons", "Colonists"), "rect": [810, 628, 135, 100]})
zone({"id": "bank", "kind": "pile", "group": "reserve", "label": T("Banque", "Bank"), "rect": [665, 738, 135, 106]})
zone({"id": "vp-supply", "kind": "pile", "group": "reserve", "label": T("Points", "Points"), "rect": [810, 738, 135, 106]})
# --- Plateau des bâtiments
zone({"id": "market", "kind": "group", "label": T("Plateau des bâtiments", "Building board"), "rect": [965, 414, 427, 440]})
for i in range(4):
    zone({"id": f"mkt{i+1}", "kind": "area", "layout": "column", "gap": 6, "group": "market",
          "label": T(f"⛏️ −{i+1} max", f"⛏️ −{i+1} max"), "rect": [973 + i * 104, 438, 98, 408]})
zone({"id": "showcase", "kind": "area", "hidden": True, "layout": "free", "rect": [655, 176, 737, 314]})
zone({"id": "sheet", "kind": "area", "hidden": True, "layout": "free", "rect": [655, 176, 737, 330]})
zone({"id": "catalogue", "kind": "area", "hidden": True, "layout": "free", "rect": [8, 8, 1384, 846]})

# ------------------------------------------------------------------ composants
PL = 80  # tuile d'île


def plantation(cid, kind, source=None):
    if kind == "quarry":
        fr, en, col, tc, ic = QUARRY
    else:
        fr, en, col, tc, ic, _ = GOODS[kind]
    return comp({"id": cid, "kind": "tile", "size": [PL, PL], **({"source": source} if source else {}), "fields": [
        {"id": "bg", "x": 0, "y": 0, "w": 1, "h": 1, "fill": col},
        {"id": "name", "x": 0, "y": 0, "w": 1, "h": 0.24, "text": T(fr, en), "color": tc, "size": 0.15, "bold": True},
        {"id": "icon", "x": 0.4, "y": 0.3, "w": 0.58, "h": 0.6, "text": ic, "size": 0.34},
        # Même cercle que sur les bâtiments (glyphe de 18, champ de CIRC_W × 26), centré sous le colon (on_tile).
        {"id": "circle", "x": (17.5 - CIRC_W * BW / 2) / PL, "y": (62 - 13) / PL, "w": CIRC_W * BW / PL, "h": 26 / PL, "text": "◯", "color": tc, "size": 18 / PL},
    ]})


def B(fr, en, col, cost, vp, circ, good=None, short=None, long=None, large=False):
    return {"fr": fr, "en": en, "col": col, "cost": cost, "vp": vp, "circ": circ, "good": good,
            "short": short, "long": long, "large": large}


# short : lignes (fr, en) affichées sur la tuile du plateau ; long : 2 lignes (fr, en) du catalogue.
GOOD_FR = {"indigo": ("l'indigo", "d'indigo"), "sugar": ("le sucre", "de sucre"), "tobacco": ("le tabac", "de tabac"), "coffee": ("le café", "de café")}


def prod(fr, en, col, cost, vp, circ, good):
    ic = GOODS[good][4]
    gfr, dfr = GOOD_FR[good]
    gen = GOODS[good][1].lower()
    pl = "s" if circ > 1 else ""
    return B(fr, en, col, cost, vp, circ, good,
             short=[(f"Transforme {gfr} {ic}", f"Processes {gen} {ic}")],
             long=[(f"Transforme la récolte {dfr} {ic} :", f"Processes the {gen} crop {ic}:"),
                   (f"{circ} cercle{pl} → jusqu'à {circ} baril{pl}", f"{circ} circle{pl} → up to {circ} good{pl}")],)


BLD = {
    # colonne 1
    "sindigo": prod("Petite teinturerie", "Small indigo plant", 1, 1, 1, 1, "indigo"),
    "ssugar": prod("Petite raffinerie", "Small sugar mill", 1, 2, 1, 1, "sugar"),
    "smarket": B("Petit marché", "Small market", 1, 1, 1, 1,
                 short=[("Marchand : +1 doublon", "Trader: +1 doubloon")],
                 long=[("Marchand : à chaque vente,", "Trader: on each sale,"), ("+1 doublon de la banque", "+1 doubloon from the bank")]),
    "hacienda": B("Hacienda", "Hacienda", 1, 2, 1, 1,
                  short=[("Paysan : +1 tuile cachée", "Settler: +1 hidden tile")],
                  long=[("Paysan : on prend en plus une", "Settler: the owner also takes one"), ("plantation de la pioche", "plantation from the draw pile")]),
    "hut": B("Baraque de chantier", "Construction hut", 1, 2, 1, 1,
             short=[("Paysan : carrière permise", "Settler: quarry allowed")],
             long=[("Paysan : on peut prendre une", "Settler: the owner may take a"), ("carrière au lieu d'une plantation", "quarry instead of a plantation")]),
    "swarehouse": B("Petit entrepôt", "Small warehouse", 1, 3, 1, 1,
                    short=[("Capitaine : garde 1 type", "Captain: store 1 kind")],
                    long=[("Fin du Capitaine : on garde tous", "End of captain: the owner keeps all"), ("ses barils d'un type, en plus", "barrels of one kind, too")]),
    # colonne 2
    "lindigo": prod("Grande teinturerie", "Large indigo plant", 2, 3, 2, 3, "indigo"),
    "lsugar": prod("Grande raffinerie", "Large sugar mill", 2, 4, 2, 3, "sugar"),
    "hospice": B("Refuge", "Hospice", 2, 4, 2, 1,
                 short=[("Paysan : +1 colon sur la tuile", "Settler: +1 colonist on tile")],
                 long=[("Paysan : un colon de la réserve", "Settler: a colonist from the"), ("sur le cercle de la nouvelle tuile", "supply on the new tile's circle")]),
    "office": B("Comptoir", "Office", 2, 5, 2, 1,
                short=[("Marchand : type déjà vendu OK", "Trader: repeat kinds OK")],
                long=[("Marchand : on peut vendre un type", "Trader: the owner may sell a kind"), ("déjà dans la maison de commerce", "already in the trading house")]),
    "lmarket": B("Grand marché", "Large market", 2, 5, 2, 1,
                 short=[("Marchand : +2 doublons", "Trader: +2 doubloons")],
                 long=[("Marchand : à chaque vente,", "Trader: on each sale,"), ("+2 doublons de la banque", "+2 doubloons from the bank")]),
    "lwarehouse": B("Grand entrepôt", "Large warehouse", 2, 6, 2, 1,
                    short=[("Capitaine : garde 2 types", "Captain: store 2 kinds")],
                    long=[("Fin du Capitaine : on garde tous", "End of captain: the owner keeps all"), ("ses barils de deux types, en plus", "barrels of two kinds, too")]),
    # colonne 3
    "tobacco": prod("Séchoir à tabac", "Tobacco storage", 3, 5, 3, 3, "tobacco"),
    "coffee": prod("Brûlerie de café", "Coffee roaster", 3, 6, 3, 2, "coffee"),
    "factory": B("Manufacture", "Factory", 3, 7, 3, 1,
                 short=[("Producteur : doublons / types", "Craftsman: doubloons by kinds")],
                 long=[("Producteur : 2, 3, 4, 5 types produits", "Craftsman: 2, 3, 4, 5 kinds made"), ("→ 1, 2, 3, 5 doublons", "→ 1, 2, 3, 5 doubloons")]),
    "university": B("Université", "University", 3, 8, 3, 1,
                    short=[("Bâtisseur : +1 colon dessus", "Builder: +1 colonist on it")],
                    long=[("Bâtisseur : un colon de la réserve", "Builder: a colonist from the supply"), ("sur le bâtiment construit", "on the new building")]),
    "harbor": B("Port", "Harbor", 3, 8, 3, 1,
                short=[("Capitaine : +1 point / charge", "Captain: +1 point per load")],
                long=[("Capitaine : +1 point à chaque", "Captain: +1 point each time"), ("chargement d'un navire", "the owner loads a ship")]),
    "wharf": B("Quai", "Wharf", 3, 9, 3, 1,
               short=[("Capitaine : navire privé", "Captain: private ship")],
               long=[("Capitaine : une fois, on expédie tous ses", "Captain: once, the owner ships all goods"), ("barils d'un type sans navire", "of one kind without a ship")]),
    # colonne 4 : grands bâtiments
    "guild": B("Guilde", "Guild hall", 4, 10, 4, 1, large=True,
               short=[("Fin : +1 point par petit", "End: +1 point per small"), ("+2 par grand bât. de production", "+2 per large production bldg")],
               long=[("Fin : +1 point par petit bâtiment", "End: +1 point per small production"), ("de production, +2 par grand", "building, +2 per large one")]),
    "residence": B("Résidence", "Residence", 4, 10, 4, 1, large=True,
                   short=[("Fin, selon l'île remplie :", "End, by filled island:"), ("≤9→4 · 10→5 · 11→6 · 12→7", "≤9→4 · 10→5 · 11→6 · 12→7")],
                   long=[("Fin : cases d'île remplies", "End: filled island spaces"), ("9 ou moins → 4 · 10 → 5 · 11 → 6 · 12 → 7", "9 or less → 4 · 10 → 5 · 11 → 6 · 12 → 7")]),
    "fortress": B("Forteresse", "Fortress", 4, 10, 4, 1, large=True,
                  short=[("Fin : +1 point", "End: +1 point"), ("par 3 colons", "per 3 colonists")],
                  long=[("Fin : +1 point par 3 colons", "End: +1 point per 3 colonists"), ("du domaine", "in the estate")]),
    "customs": B("Douane", "Customs house", 4, 10, 4, 1, large=True,
                 short=[("Fin : +1 point par", "End: +1 point per"), ("4 points en jetons", "4 points in chips")],
                 long=[("Fin : +1 point par 4 points", "End: +1 point per 4 points"), ("en jetons", "in chips")]),
    "cityhall": B("Hôtel de ville", "City hall", 4, 10, 4, 1, large=True,
                  short=[("Fin : +1 point par", "End: +1 point per"), ("bâtiment violet", "violet building")],
                  long=[("Fin : +1 point par bâtiment", "End: +1 point per violet"), ("violet de la cité", "building in the city")]),
}
BW, BH, BHL = 140, 70, 148
CIRC_X = lambda i: 0.03 + i * 0.19   # cercles des tuiles de cité, sans chevauchement
CIRC_W = 0.17


def doubloons(n):
    return T(f"{n} doublon" + ("s" if n > 1 else ""), f"{n} doubloon" + ("s" if n > 1 else ""))


def colors(d):
    if d["good"]:
        return GOODS[d["good"]][2], GOODS[d["good"]][3], "#f7f3e8"
    return VIOLET_BAND, "#ffffff", VIOLET


def building(cid, key, source=None):
    d = BLD[key]
    band, tc, bg = colors(d)
    large = d["large"]
    h = BHL if large else BH
    ny = 24 / h                      # bandeau du nom (px → fraction)
    fields = [
        {"id": "bg", "x": 0, "y": 0, "w": 1, "h": 1, "fill": bg},
        {"id": "name", "x": 0, "y": 0, "w": 0.76, "h": ny, "fill": band, "text": T(d["fr"], d["en"]), "color": tc, "size": (12 if max(len(d["fr"]), len(d["en"])) <= 17 else 10.5) / h, "bold": True},
        # « PV » écrit en toutes lettres, comme sur les grandes tuiles : pas de confusion avec les doublons.
        {"id": "vp", "x": 0.76, "y": 0, "w": 0.24, "h": ny, "fill": "#ffffff", "text": T(f"{d['vp']} PV", f"{d['vp']} VP"), "color": "#c0392b", "bold": True, "size": 13 / h},
    ]
    lines = d["short"]
    ly = 26 / h
    for k, (fr, en) in enumerate(lines):
        fields.append({"id": "effect" if k == 0 else f"effect{k+1}", "x": 0.02, "y": ly + k * 15 / h, "w": 0.96, "h": 15 / h,
                       "text": T(fr, en), "size": (9.5 if large else 9.8) / h})
    cy, ch = (h - 27) / h, 26 / h
    for i in range(d["circ"]):
        fields.append({"id": f"c{i+1}", "x": CIRC_X(i), "y": cy, "w": CIRC_W, "h": ch, "text": "◯", "size": 18 / h})
    fields.append({"id": "cost", "x": 0.6, "y": cy, "w": 0.38, "h": ch, "text": doubloons(d["cost"]), "size": 10.5 / h, "bold": True})
    return comp({"id": cid, "kind": "tile", "size": [BW, h], **({"source": source} if source else {}), "fields": fields})


CW, CH, CHL = 320, 100, 140


def catalogue_tile(key):
    d = BLD[key]
    band, tc, bg = colors(d)
    h = CHL if d["large"] else CH
    fields = [
        {"id": "bg", "x": 0, "y": 0, "w": 1, "h": 1, "fill": bg},
        {"id": "name", "x": 0, "y": 0, "w": 0.84, "h": 28 / h, "fill": band, "text": T(d["fr"], d["en"]), "color": tc, "size": 17 / h, "bold": True},
        {"id": "vp", "x": 0.84, "y": 0, "w": 0.16, "h": 28 / h, "fill": "#ffffff", "text": T(f"{d['vp']} PV", f"{d['vp']} VP"), "color": "#c0392b", "bold": True, "size": 15 / h},
    ]
    for k, (fr, en) in enumerate(d["long"]):
        fields.append({"id": f"l{k+1}", "x": 0.02, "y": (32 + k * 20) / h, "w": 0.96, "h": 20 / h, "text": T(fr, en), "size": 13.5 / h})
    cy = (h - 30) / h
    for i in range(d["circ"]):
        fields.append({"id": f"c{i+1}", "x": 0.02 + i * 0.08, "y": cy, "w": 0.07, "h": 28 / h, "text": "◯", "size": 20 / h})
    if d["large"]:
        fields.append({"id": "big", "x": 0.3, "y": cy, "w": 0.32, "h": 28 / h, "text": T("2 cases", "2 spaces"), "size": 12 / h, "color": "#555"})
    fields.append({"id": "cost", "x": 0.62, "y": cy, "w": 0.36, "h": 28 / h, "text": doubloons(d["cost"]), "size": 14 / h, "bold": True})
    return comp({"id": f"cat-{key}", "kind": "tile", "size": [CW, h], "fields": fields})


comp({"id": "cat-bg", "kind": "tile", "size": [1384, 846], "fields": [{"id": "f", "x": 0, "y": 0, "w": 1, "h": 1, "fill": "#1f4537"}]})
for i in range(4):
    comp({"id": f"cat-h{i+1}", "kind": "tile", "size": [CW, 40], "fields": [
        {"id": "f", "x": 0, "y": 0, "w": 1, "h": 1, "fill": "#f3e9d2",
         "text": T(f"Colonne {i+1} · carrières : −{i+1} max", f"Column {i+1} · quarries: −{i+1} max"), "size": 0.42, "bold": True}]})


def role_card(r):
    rid, fr, en, ic, afr, aen, pfr, pen = r
    return comp({"id": f"r-{rid}", "kind": "card", "size": [88, 124], "fields": [
        {"id": "bg", "x": 0, "y": 0, "w": 1, "h": 1, "fill": "#f3e9d2"},
        {"id": "name", "x": 0, "y": 0, "w": 1, "h": 0.17, "fill": "#7a5230", "text": T(fr, en), "color": "#ffffff", "size": 0.1, "bold": True},
        {"id": "icon", "x": 0, "y": 0.18, "w": 1, "h": 0.28, "text": ic, "size": 0.2},
        {"id": "action", "x": 0, "y": 0.47, "w": 1, "h": 0.2, "text": T(afr, aen), "size": 0.085, "bold": True},
        {"id": "priv", "x": 0, "y": 0.69, "w": 1, "h": 0.31, "fill": "#e6c35c", "text": T(pfr, pen), "size": 0.085},
    ]})


for r in ROLES:
    role_card(r)
role_card(("prospector", "Chercheur d'or", "Prospector", "💰", "Pas d'action", "No action", "★ +1 doublon", "★ +1 doubloon"))
comp({"id": "governor", "kind": "tile", "size": [88, 28], "fields": [
    {"id": "f", "x": 0, "y": 0, "w": 1, "h": 1, "fill": "#2c3e50", "text": T("👑 Gouverneur", "👑 Governor"), "color": "#ffffff", "size": 0.42, "bold": True}]})
comp({"id": "th-price", "kind": "tile", "size": [74, 84], "fields": [
    f for k, (g, (fr, en, col, tc, ic, pr)) in enumerate(GOODS.items()) for f in (
        {"id": f"s-{g}", "x": 0, "y": k * 0.2, "w": 0.42, "h": 0.2, "fill": col, "text": ic, "size": 0.13},
        {"id": g, "x": 0.42, "y": k * 0.2, "w": 0.58, "h": 0.2, "fill": "#fffaf0", "text": f"{pr} 🪙", "size": 0.13, "bold": True})]})

# Réserves représentatives (sources des pièces)
comp({"id": "bank-coin", "kind": "token", "shape": "circle", "size": [30, 30], "color": "#cfd3d8", "textColor": "#333", "value": "1"})
comp({"id": "bank-coin2", "kind": "token", "shape": "circle", "size": [30, 30], "color": "#e5b53c", "textColor": "#333", "value": "5"})
comp({"id": "col-sup", "kind": "pawn", "shape": "circle", "size": [26, 26], "color": "#6b3e1f"})
comp({"id": "col-sup2", "kind": "pawn", "shape": "circle", "size": [26, 26], "color": "#6b3e1f"})
comp({"id": "vp-sup", "kind": "token", "shape": "hex", "size": [34, 34], "color": "#9cc9ec", "textColor": "#123", "value": "1"})
comp({"id": "vp-sup5", "kind": "token", "shape": "hex", "size": [34, 34], "color": "#e5b53c", "textColor": "#123", "value": "5"})
for k in range(2):
    comp({"id": f"deck-{k}", "kind": "tile", "size": [PL, PL], "back": "🌴"})
for g, (fr, en, col, tc, ic, _) in GOODS.items():
    comp({"id": f"sup-{g}", "kind": "token", "shape": "rect", "size": [34, 34], "color": col, "value": ic})

counters = {}


def new(prefix):
    counters[prefix] = counters.get(prefix, 0) + 1
    return f"{prefix}-{counters[prefix]}"


def coin():
    return comp({"id": new("coin"), "kind": "token", "shape": "circle", "size": [24, 24], "color": "#cfd3d8", "textColor": "#333", "value": "1", "source": "bank-coin"})


def colonist():
    return comp({"id": new("col"), "kind": "pawn", "shape": "circle", "size": [20, 20], "color": "#6b3e1f", "source": "col-sup"})


def barrel(g):
    return comp({"id": new(f"g-{g}"), "kind": "token", "shape": "rect", "size": [30, 30], "color": GOODS[g][2], "value": GOODS[g][4], "source": f"sup-{g}"})


def vp(v=1):
    if v == 5:
        return comp({"id": new("vp5"), "kind": "token", "shape": "hex", "size": [26, 26], "color": "#e5b53c", "textColor": "#123", "value": "5", "source": "vp-sup5"})
    return comp({"id": new("vp"), "kind": "token", "shape": "hex", "size": [26, 26], "color": "#9cc9ec", "textColor": "#123", "value": "1", "source": "vp-sup"})


# Emplacements vides (dessinés) de chaque domaine
for p, _, _ in PLAYERS:
    for r in range(2):
        for c in range(6):
            comp({"id": f"e-{p}-i{c}{r}", "kind": "tile", "size": [PL, PL], "fields": [{"id": "f", "x": 0, "y": 0, "w": 1, "h": 1, "fill": "#8c6d4f"}]})
    for r in range(3):
        for c in range(4):
            comp({"id": f"e-{p}-c{c}{r}", "kind": "tile", "size": [BW, BH], "fields": [{"id": "f", "x": 0, "y": 0, "w": 1, "h": 1, "fill": "#e6d6ac"}]})


def ipos(p, c, r):
    return {"zone": f"island-{p}", "x": 12 + c * 100, "y": 30 + r * 88}


def cpos(p, c, r):
    return {"zone": f"city-{p}", "x": 8 + c * 150, "y": 30 + r * 78}


def on_tile(p, c, r):
    b = ipos(p, c, r)
    return {"zone": b["zone"], "x": b["x"] + 7.5, "y": b["y"] + 52}


def on_bld(p, c, r, i=0, large=False):
    b = cpos(p, c, r)
    h = BHL if large else BH
    return {"zone": b["zone"], "x": b["x"] + (CIRC_X(i) + CIRC_W / 2) * BW - 10, "y": b["y"] + h - 24}


# ------------------------------------------------------------------ état et étapes
S = {}
prev = None
views_cur = {}


def base_state():
    st = {}
    for p, _, _ in PLAYERS:
        for r in range(2):
            for c in range(6):
                st[f"e-{p}-i{c}{r}"] = ipos(p, c, r)
        for r in range(3):
            for c in range(4):
                st[f"e-{p}-c{c}{r}"] = cpos(p, c, r)
    st["bank-coin"] = {"zone": "bank"}
    st["bank-coin2"] = {"zone": "bank"}
    st["col-sup"] = {"zone": "col-supply"}
    st["col-sup2"] = {"zone": "col-supply"}
    st["vp-sup"] = {"zone": "vp-supply"}
    st["vp-sup5"] = {"zone": "vp-supply"}
    for g in GOODS:
        st[f"sup-{g}"] = {"zone": "supply"}
    st["th-price"] = {"zone": "th-prices", "x": 2, "y": 2}
    for k in range(2):
        st[f"deck-{k}"] = {"zone": "plant-deck", "faceUp": False, "scale": 0.8}
    return st


# Ordre des mouvements dans une étape : une action après l'autre (rôle pris, puis geste, puis gain).
# Élément : id exact, "@zone" (nouvelle zone), "@null" (retiré), "préfixe*".
SEQ = {
    "turn-captain-bruno": [["@ship4"], ["@vp-p2"]],
}


# Places fixes : une pièce garde sa place tant qu'elle reste dans la zone ; une pièce qui arrive prend la
# première place libre. Personne ne retasse les pièces à la main.
SLOTZ = {"th", "ship4", "ship5", "ship6", "plant-row", "mkt1", "mkt2", "mkt3", "mkt4"} | \
    {f"{z}-{p}" for z in ("goods", "sanjuan") for p in ("p1", "p2", "p3")}


def stable_slots(ref):
    new = {}
    for k, v in S.items():
        z = v.get("zone")
        if z not in SLOTZ:
            continue
        old = ref.get(k) if ref else None
        if old and old.get("zone") == z and "index" in old:
            v["index"] = old["index"]
        else:
            new.setdefault(z, []).append(k)
    for z, ks in new.items():
        used = {v["index"] for k, v in S.items() if v.get("zone") == z and k not in ks}
        ks.sort(key=lambda k: S[k].get("index", 1e6))
        i = 0
        for k in ks:
            while i in used:
                i += 1
            S[k]["index"] = i
            used.add(i)


def match(it, k, v):
    """Motif d'un élément de delta : id exact, "@zone" (nouvelle zone), "@null" (retiré), "préfixe*", "*" (tout)."""
    return (it == "*" or it == k or (it == "@null" and v is None) or (it.startswith("@") and v and v["zone"] == it[1:])
            or (it.endswith("*") and k.startswith(it[:-1])))


def apply(state, delta):
    out = dict(state)
    for k, v in delta.items():
        if v is None:
            out.pop(k, None)
        else:
            out[k] = v
    return out


def resolve_seq(spec, delta):
    spec = spec() if callable(spec) else spec
    out, used = [], set()
    for grp in spec:
        ids = []
        for it in grp:
            for k, v in delta.items():
                if k in used:
                    continue
                if match(it, k, v):
                    ids.append(k); used.add(k)
        assert ids, (spec, grp)
        out.append(ids)
    return out


def diff(a, b):
    d = {k: v for k, v in b.items() if a.get(k) != v}
    d.update({k: None for k in a if k not in b})
    return d


def step(sid, ch, fr, en, refs=None, full=False, title=None, beats=None, **kw):
    """beats : temps de l'étape, dans l'ordre du texte. Chacun : {"at": (fr, en) début de sa phrase, "end": True pour
    jouer à la fin de la phrase (une action), "take": motifs ou "do": fonction, "seq": ordre, "highlight"/"callouts"/"camera"}.
    "take" prend dans ce qui a changé avant l'appel (motifs de match) ; "do" modifie S ensuite (temps suivants)."""
    global prev
    s = {"id": sid, "chapter": ch}
    if title:
        s["title"] = T(*title)
    stable_slots(prev)
    cur = copy.deepcopy(S)
    if prev is None or full:
        s["state"] = cur
    else:
        d = {}
        for k, v in cur.items():
            if prev.get(k) != v:
                d[k] = v
        for k in prev:
            if k not in cur:
                d[k] = None
        if d:
            s["delta"] = d
    for k, v in kw.items():
        s[k] = v
    # Temps "take" : une partie de ce qui a changé est retirée de l'état de l'étape et jouée plus tard.
    takes = []
    if beats and any("take" in b for b in beats):
        rest = dict(s.get("delta", {}))
        for b in beats:
            if "take" in b:
                sub = {k: v for k, v in rest.items() if any(match(it, k, v) for it in b["take"])}
                assert sub, (sid, b["take"])
                for k in sub:
                    del rest[k]
                takes.append(sub)
        full_cur = cur
        cur = apply(prev, rest)
        if rest:
            s["delta"] = rest
        else:
            s.pop("delta", None)
    if sid in SEQ and "delta" in s:
        s["sequence"] = resolve_seq(SEQ[sid], s["delta"])
    s["narration"] = T(fr, en)
    if beats:
        out = []
        for b in beats:
            assert b["at"][0] in fr and b["at"][1] in en, (sid, b["at"])
            if "take" in b:
                now = apply(cur, takes.pop(0))
                if not takes:
                    assert now == full_cur, sid
            elif takes:  # temps sans geste entre deux "take" : ne change que la mise en valeur
                assert not b.get("do"), (sid, "un temps take doit précéder les temps do")
                now = cur
            else:
                if b.get("do"):
                    b["do"]()
                stable_slots(cur)
                now = copy.deepcopy(S)
            e = {"at": T(*b["at"])}
            # Un geste se joue à la fin de la phrase qui le dit ; un simple déplacement de mise en valeur, au début.
            if b.get("end", "do" in b or "take" in b):
                e["end"] = True
            d = diff(cur, now)
            if d:
                e["delta"] = d
                if b.get("seq"):
                    e["sequence"] = resolve_seq(b["seq"], d)
            for k in ("camera", "highlight", "arrows", "callouts"):
                if k in b:
                    e[k] = b[k]
            out.append(e)
            cur = now
        s["beats"] = out
    if refs:
        s["sourceRefs"] = refs
    steps.append(s)
    prev = cur


def hl(*targets, style=None):
    return [{"target": t, **({"style": style} if style else {})} for t in targets]


def co(target, fr, en, pos="top", off=None):
    c = {"target": target, "text": T(fr, en), "position": pos}
    if off:
        c["offset"] = off
    return c


def ar(a, b, fr=None, en=None, bend=None, lo=None):
    x = {"from": a, "to": b}
    if fr:
        x["label"] = T(fr, en)
    if bend is not None:
        x["bend"] = bend
    if lo:
        x["labelOffset"] = lo
    return x


# Modèle de jeu (vérification)
class Player:
    def __init__(self, p):
        self.p = p
        self.coins = []      # ids
        self.vp = []         # ids
        self.goods = []      # ids
        self.island = {}     # (c,r) -> (tile id, kind)
        self.city = {}       # (c,r) -> (bld id, key)
        self.occ = {}        # tile/bld id -> [colonist ids]
        self.waiting = []

    def place_all(self):
        for cid in self.coins:
            S[cid] = {"zone": f"gold-{self.p}"}
        for i, cid in enumerate(self.vp):
            S[cid] = {"zone": f"vp-{self.p}", "index": i}
        for i, cid in enumerate(self.goods):
            S[cid] = {"zone": f"goods-{self.p}", "index": i}
        for (c, r), (tid, _) in self.island.items():
            S[tid] = ipos(self.p, c, r)
        for (c, r), (bid, key) in self.city.items():
            S[bid] = cpos(self.p, c, r)
        for (c, r), (tid, _) in self.island.items():
            for col in self.occ.get(tid, []):
                S[col] = on_tile(self.p, c, r)
        for (c, r), (bid, key) in self.city.items():
            for i, col in enumerate(self.occ.get(bid, [])):
                S[col] = on_bld(self.p, c, r, i, BLD[key]["large"])
        for col in self.waiting:
            S[col] = {"zone": f"sanjuan-{self.p}"}

    def occupied(self, tid):
        return len(self.occ.get(tid, [])) > 0

    def kinds(self, g):
        return [g for g in self.goods if g.startswith(f"g-{g}")]

    def goods_of(self, g):
        return [x for x in self.goods if x.startswith(f"g-{g}-")]

    def production(self):
        res = {}
        for g in GOODS:
            plants = sum(1 for tid, k in self.island.values() if k == g and self.occupied(tid))
            if g == "corn":
                res[g] = plants
            else:
                circles = sum(len(self.occ.get(bid, [])) for bid, key in self.city.values() if BLD[key]["good"] == g)
                res[g] = min(plants, circles)
        return res

    def has(self, key):
        return any(k == key and self.occupied(b) for b, k in self.city.values())


def put_market(exclude=()):
    for key, d in BLD.items():
        cid = f"b-{key}"
        if cid in exclude:
            continue
        S[cid] = {"zone": f"mkt{d['col']}", "scale": 0.44 if d["large"] else 0.6}


for k in BLD:
    building(f"b-{k}", k)
    catalogue_tile(k)


def show_catalogue():
    S["cat-bg"] = {"zone": "catalogue", "x": 0, "y": 0}
    rows = {1: 0, 2: 0, 3: 0, 4: 0}
    for i in range(4):
        S[f"cat-h{i+1}"] = {"zone": "catalogue", "x": 22 + i * 340, "y": 12}
    for k, d in BLD.items():
        c = d["col"]
        j = rows[c]
        rows[c] += 1
        S[f"cat-{k}"] = {"zone": "catalogue", "x": 22 + (c - 1) * 340, "y": 62 + j * (148 if d["large"] else 108)}


def hide_catalogue():
    for k in list(S):
        if k.startswith("cat-"):
            del S[k]


def roles_in_slots(coins_on=None, taken=None):
    """Cartes rôles à leur place ; coins_on: {role: [coin ids]} ; taken: {role: player}."""
    coins_on = coins_on or {}
    taken = taken or {}
    for i, r in enumerate(ROLES):
        rid = r[0]
        if rid in taken:
            S[f"r-{rid}"] = {"zone": f"taken-{taken[rid]}", "x": 19, "y": 24, "scale": 0.8}
        else:
            S[f"r-{rid}"] = {"zone": "roles", "x": 6 + i * 108, "y": 26}
        for k, cid in enumerate(coins_on.get(rid, [])):
            S[cid] = {"zone": "roles", "x": 14 + i * 108 + k * 26, "y": 58}


def gov(p):
    S["governor"] = {"zone": f"taken-{p}", "x": 19, "y": 129, "scale": 0.8}


def pay(pl, n):
    assert len(pl.coins) >= n, (pl.p, n)
    for _ in range(n):
        cid = pl.coins.pop()
        del S[cid]


def earn(pl, n):
    for _ in range(n):
        pl.coins.append(coin())


def earn_vp(pl, n):
    for _ in range(n):
        pl.vp.append(vp())


SRC = {"s1": "s1"}

# ================================================================== ÉTAT « quelques tours plus tard » (servira aussi au but/matériel)


def later_state():
    """Construit l'état du tour plus avancé. Retourne les joueurs."""
    global S
    S = base_state()
    A, B, C = Player("p1"), Player("p2"), Player("p3")
    # Alice
    for (c, r), k in {(0, 0): "indigo", (1, 0): "quarry", (2, 0): "corn", (3, 0): "indigo", (4, 0): "sugar", (5, 0): "tobacco", (0, 1): "quarry"}.items():
        tid = plantation(new(f"t-{k}"), k)
        A.island[(c, r)] = (tid, k)
        if k != "tobacco":
            A.occ[tid] = [colonist()]
    for (c, r), k in {(0, 0): "sindigo", (1, 0): "ssugar", (2, 0): "smarket"}.items():
        bid = building(new(f"b-{k}-a"), k)
        A.city[(c, r)] = (bid, k)
        A.occ[bid] = [colonist()]
    A.goods = [barrel("sugar")]
    earn(A, 3)
    earn_vp(A, 3)
    # Bruno
    for (c, r), k in {(0, 0): "corn", (1, 0): "indigo", (2, 0): "corn", (3, 0): "corn", (4, 0): "quarry"}.items():
        tid = plantation(new(f"t-{k}"), k)
        B.island[(c, r)] = (tid, k)
        B.occ[tid] = [colonist()]
    for (c, r), k in {(0, 0): "sindigo"}.items():
        bid = building(new(f"b-{k}-b"), k)
        B.city[(c, r)] = (bid, k)
        B.occ[bid] = [colonist()]
    B.goods = [barrel("corn")]
    earn(B, 4)
    earn_vp(B, 4)
    # Chloé
    for (c, r), k in {(0, 0): "corn", (1, 0): "sugar", (2, 0): "coffee", (3, 0): "coffee", (4, 0): "tobacco"}.items():
        tid = plantation(new(f"t-{k}"), k)
        C.island[(c, r)] = (tid, k)
        if k == "coffee":
            C.occ[tid] = [colonist()]
    for (c, r), k in {(0, 0): "ssugar", (1, 0): "coffee"}.items():
        bid = building(new(f"b-{k}-c"), k)
        C.city[(c, r)] = (bid, k)
        if k == "coffee":
            C.occ[bid] = [colonist(), colonist()]
    C.goods = [barrel("tobacco")]
    earn(C, 2)
    earn_vp(C, 5)
    for pl in (A, B, C):
        pl.place_all()
    put_market()
    return A, B, C


# ================================================================== goal + components (état avancé, sans rôles en cours)
A, B, C = later_state()
role_coins = {"craftsman": [coin()], "mayor": [coin(), coin()]}
roles_in_slots(role_coins)
gov("p1")
for k in range(3):
    cid = colonist()
    S[cid] = {"zone": "col-ship"}
plant_row_later = [plantation(new("t-corn"), "corn"), plantation(new("t-tobacco"), "tobacco"), plantation(new("t-coffee"), "coffee"), plantation(new("t-indigo"), "indigo")]
for t in plant_row_later:
    S[t] = {"zone": "plant-row", "scale": 0.8}
quarry_pile = [plantation(new("t-quarry"), "quarry") for _ in range(3)]
for t in quarry_pile:
    S[t] = {"zone": "quarries", "scale": 0.8}
th_later = [barrel("corn")]
S[th_later[0]] = {"zone": "th"}
LATER_SNAPSHOT = None  # (construit plus bas)

a_ind1 = A.island[(0, 0)][0]
a_ind2 = A.island[(3, 0)][0]
a_tob = A.island[(5, 0)][0]
a_q1, a_q2 = A.island[(1, 0)][0], A.island[(0, 1)][0]
a_corn = A.island[(2, 0)][0]
a_sugar = A.island[(4, 0)][0]
a_sind = A.city[(0, 0)][0]
a_ssug = A.city[(1, 0)][0]
a_smk = A.city[(2, 0)][0]

step("goal-domain", "goal",
     "Dans Puerto Rico, chacun dirige une colonie dans les Caraïbes. En haut de son domaine, la cité accueille les bâtiments. En dessous, l'île accueille les plantations et les carrières.",
     "In Puerto Rico, each player runs a colony in the Caribbean. The top of each estate is the city, where buildings go. Below it lies the island, for plantations and quarries.",
     title=("Le domaine", "The estate"), camera=["mat-p1"], highlight=hl("mat-p1"),
     beats=[{"at": ("En haut de son domaine", "The top of each estate"), "highlight": hl("city-p1")},
            {"at": ("En dessous", "Below it"), "highlight": hl("island-p1")}])
# Le cycle de l'économie, suivi sur un vrai baril d'Alice : champ → usine → baril → vente ou navire.
a_sug_barrel = A.goods[0]
assert A.island[(4, 0)][1] == "sugar" and A.occ.get(a_sugar) and A.occ.get(a_ssug) and A.city[(1, 0)][1] == "ssugar"
assert S[a_sug_barrel]["zone"] == "goods-p1" and not any(v and v.get("zone") == "ship5" for v in S.values())  # navire vide : tout baril peut y monter
step("goal-cycle", "goal",
     "Suivons le sucre d'Alice. Il pousse dans un champ de son île, cultivé par un colon. Sa raffinerie, dans la cité, transforme la récolte en un baril de sucre. Alice peut le vendre à la maison de commerce, ou le charger sur un navire pour l'Europe.",
     "Let's follow Alice's sugar. It grows in a field on her island, worked by a colonist. Her sugar mill, in the city, turns the harvest into a barrel of sugar. Alice can sell it at the trading house, or load it onto a ship bound for Europe.",
     title=("Du champ au navire", "From field to ship"), highlight=hl(a_sugar),
     beats=[{"at": ("Sa raffinerie", "Her sugar mill"), "highlight": hl(a_ssug, a_sug_barrel),
             "arrows": [ar(a_sugar, a_ssug, "récolte", "harvest"), ar(a_ssug, a_sug_barrel)]},
            {"at": ("Alice peut le vendre", "Alice can sell it"), "highlight": hl(a_sug_barrel, "th", "ship5"),
             "arrows": [ar(a_sug_barrel, "th"), ar(a_sug_barrel, "ship5")],
             "callouts": [co("th", "Vendre : des doublons", "Sell: doubloons", "top"),
                          co("ship5", "Expédier : des points", "Ship: points", "bottom")]}])
step("goal-win", "goal",
     "Avec l'argent des ventes, Alice construit de nouveaux bâtiments. Chaque bâtiment, comme chaque baril chargé sur un navire, rapporte des points de victoire. À la fin de la partie, celui qui en a le plus gagne.",
     "With the money from her sales, Alice builds new buildings. Every building, like every barrel loaded onto a ship, earns victory points. At the end of the game, whoever has the most wins.",
     title=("Comment gagner", "How to win"), highlight=hl("gold-p1", "city-p1"),
     arrows=[ar("market", "city-p1", "construire", "build")],
     beats=[{"at": ("Chaque bâtiment", "Every building"),
             "highlight": hl(f"{a_sind}:vp", f"{a_ssug}:vp", f"{a_smk}:vp", "ship5", "vp-p1"),
             "arrows": [ar("ship5", "vp-p1")]},
            {"at": ("À la fin de la partie", "At the end of the game"), "highlight": hl(f"{a_sind}:vp", f"{a_ssug}:vp", f"{a_smk}:vp", "vp-p1", "vp-p2", "vp-p3")}])

step("components-plantation", "components",
     "Chaque plantation est un champ, de la couleur de sa marchandise. Pour produire, elle a besoin d'un colon sur son cercle, qui cultive le champ. Sans colon, le champ reste en friche. Les carrières grises fournissent la pierre, et une carrière exploitée fait baisser le prix des bâtiments.",
     "Each plantation is a field, in the color of its goods. To produce, it needs a colonist on its circle, like a farmer working the land. Without one, the field lies fallow. The gray quarries supply stone, and a worked quarry makes buildings cheaper.",
     ["s1#p2", "s1#p8"], title=("Plantations et colons", "Plantations and colonists"),
     camera=["island-p1"], highlight=hl(a_ind1, a_tob, a_q1),
     callouts=[co(a_ind1, "Colon sur le cercle : la tuile fonctionne", "Colonist on the circle: the tile works", "bottom", [190, 10]),
               co(a_tob, "Cercle vide : elle ne fait rien", "Empty circle: it does nothing", "bottom", [-80, 10])])
step("components-building", "components",
     "Un bâtiment indique son prix en doublons, en bas à droite. Ses points de victoire sont en haut à droite. Chaque cercle accueille un colon qui y travaille. Les bâtiments de production sont des usines qui transforment la récolte. Les bâtiments violets donnent un avantage, décrit sur la tuile.",
     "A building shows its price in doubloons, at the bottom right. Its victory points are at the top right. Each circle holds one colonist who works there. Production buildings are factories that process the harvest. Violet buildings give an advantage, described on the tile.",
     ["s1#p4", "s1#p8"], title=("Les bâtiments", "Buildings"),
     camera=["city-p1"], highlight=hl(f"{a_smk}:cost"),
     callouts=[co(f"{a_smk}:cost", "Coût en doublons", "Cost in doubloons", "bottom")],
     beats=[{"at": ("Ses points de victoire", "Its victory points"), "highlight": hl(f"{a_smk}:vp"),
             "callouts": [co(f"{a_smk}:vp", "Points de victoire", "Victory points", "right")]},
            {"at": ("Chaque cercle", "Each circle"), "highlight": hl(f"{a_smk}:c1"),
             "callouts": [co(f"{a_smk}:c1", "Un colon par cercle", "One colonist per circle", "bottom")]},
            {"at": ("Les bâtiments de production", "Production buildings"), "highlight": hl(f"{a_sind}:effect", f"{a_ssug}:effect"),
             "callouts": [co(f"{a_ssug}:effect", "Usines : transforment la récolte", "Factories: process the harvest", "bottom", [0, 30])]},
            {"at": ("Les bâtiments violets", "Violet buildings"), "highlight": hl(f"{a_smk}:effect"),
             "callouts": [co(f"{a_smk}:effect", "Pouvoir du bâtiment violet", "Violet building power", "bottom", [0, 30])]}])
step("components-role", "components",
     "À chaque tour, les joueurs choisissent des rôles. Tout le monde fait l'action du rôle choisi, mais celui qui l'a pris reçoit en plus un privilège, marqué d'une étoile.",
     "Each round, players pick roles. Everyone performs the action of the chosen role, but whoever took it also gets a privilege, marked with a star.",
     ["s1#p3"], title=("Les rôles", "Roles"),
     camera=["r-mayor", "r-craftsman"], highlight=hl("r-builder"),
     callouts=[co("r-builder:action", "Action : pour tous", "Action: for everyone", "left"),
               co("r-builder:priv", "Privilège : pour qui l'a choisi", "Privilege: for whoever picked it", "bottom")])
step("components-market", "components",
     "Les bâtiments s'achètent sur ce plateau, rangés en quatre colonnes, des moins chers aux plus chers. La colonne d'un bâtiment fixe aussi combien de carrières peuvent baisser son prix, une seule dans la première et jusqu'à quatre dans la dernière.",
     "Buildings are bought from this board, in four columns, from cheapest to most expensive. A building's column also sets how many quarries can lower its price, just one in the first and up to four in the last.",
     ["s1#p2", "s1#p4"], title=("Le marché des bâtiments", "The building market"),
     camera=["mkt1", "mkt4"], callouts=[co("mkt1", "Carrières : −1 au plus", "Quarries: −1 at most", "top", [0, 30])],
     highlight=hl("mkt1", "mkt2", "mkt3", "mkt4"))
show_catalogue()
step("components-catalogue", "components",
     "Voici tous les bâtiments, rangés comme sur le plateau. Sur chaque tuile, on lit le prix en bas à droite, les points en haut à droite, et un cercle par colon qu'elle peut employer.",
     "Here are all the buildings, laid out as on the board. Each tile shows its price at the bottom right, its points at the top right, and one circle per colonist it can employ.",
     ["s1#p2", "s1#p8"], title=("Tous les bâtiments", "All the buildings"))
PROD = [k for k, d in BLD.items() if d["good"]]
SMALLV = [k for k, d in BLD.items() if not d["good"] and not d["large"]]
LARGE = [k for k, d in BLD.items() if d["large"]]
step("components-catalogue-prod", "components",
     "Les bâtiments de production sont les usines de la cité. Chaque colon qui y travaille transforme en baril la récolte d'une plantation cultivée du même type. Le maïs, lui, se récolte tel quel, sans usine.",
     "Production buildings are the factories of the city. Each colonist working there turns the crop of a worked plantation of the same kind into a barrel. Corn needs no factory and is harvested as it is.",
     ["s1#p8"], title=("Bâtiments de production", "Production buildings"),
     highlight=hl(*[f"cat-{k}" for k in PROD]))
step("components-catalogue-violet", "components",
     "Les petits bâtiments violets donnent un avantage pendant une phase précise, indiquée sur la tuile. Comme une boutique sans employé, ils ne servent à rien tant qu'aucun colon n'occupe leur cercle.",
     "The small violet buildings give an advantage during one specific phase, shown on the tile. Like a shop with no staff, they do nothing until a colonist sits on their circle.",
     ["s1#p9", "s1#p10"], title=("Petits bâtiments violets", "Small violet buildings"),
     highlight=hl(*[f"cat-{k}" for k in SMALLV]))
step("components-catalogue-large", "components",
     "Les cinq grands bâtiments coûtent dix doublons, valent quatre points et occupent deux cases de la cité. Si un colon y travaille, ils rapportent en plus un bonus en fin de partie.",
     "The five large buildings cost ten doubloons, are worth four points and take two city spaces. If a colonist works in one, it also gives a bonus at the end of the game.",
     ["s1#p10", "s1#p11"], title=("Grands bâtiments", "Large buildings"),
     highlight=hl(*[f"cat-{k}" for k in LARGE]))
hide_catalogue()
step("components-board", "components",
     "Autour des domaines, le matériel commun est rangé en quatre blocs. En haut, les rôles disponibles. Au milieu, le plateau commun, avec les plantations visibles, le bateau de colons, la maison de commerce et les navires. En bas, la réserve et le plateau des bâtiments.",
     "Around the estates, the shared components sit in four blocks. At the top, the available roles. In the middle, the shared board, with the face-up plantations, the colonist ship, the trading house and the cargo ships. At the bottom, the supply and the building board.",
     ["s1#p2"], title=("Le matériel commun", "Shared components"),
     highlight=hl("roles", "phase", "reserve", "market"))
step("components-ships", "components",
     "Le bateau de colons amène la main-d'œuvre depuis l'Europe. Les trois navires y emportent les marchandises, en échange de points. La maison de commerce, elle, achète les marchandises contre des doublons, selon leur valeur.",
     "The colonist ship brings workers over from Europe. The three cargo ships carry goods back there, in exchange for points. The trading house buys goods for doubloons, according to their value.",
     ["s1#p2", "s1#p5"], title=("Navires et commerce", "Ships and trade"),
     highlight=hl("col-ship", "ship4", "ship5", "ship6", "th", "th-prices"),
     callouts=[co("th-price", "Prix : maïs 0 … café 4", "Prices: corn 0 … coffee 4", "bottom")])

LATER = copy.deepcopy(S)
LATER_PLAYERS = (A, B, C)

# ================================================================== setup (tour 1)
S = base_state()
A1, B1, C1 = Player("p1"), Player("p2"), Player("p3")
for pl, k in ((A1, "indigo"), (B1, "indigo"), (C1, "corn")):
    t = plantation(new(f"t-{k}"), k)
    pl.island[(0, 0)] = (t, k)
    earn(pl, 2)
    pl.place_all()
roles_in_slots()
gov("p1")
put_market()
row1 = [plantation(new("t-corn"), "corn"), plantation(new("t-sugar"), "sugar"), plantation(new("t-coffee"), "coffee"), plantation(new("t-indigo"), "indigo")]
for t in row1:
    S[t] = {"zone": "plant-row", "scale": 0.8}
for t in quarry_pile:
    S[t] = {"zone": "quarries", "scale": 0.8}
ship_cols = [colonist() for _ in range(3)]
for c in ship_cols:
    S[c] = {"zone": "col-ship"}

step("setup-players", "setup",
     "À trois joueurs, chacun reçoit deux doublons. Alice commence, elle prend donc la carte Gouverneur et une plantation d'indigo. Bruno reçoit aussi un indigo, et Chloé un maïs.",
     "With three players, everyone gets two doubloons. Alice goes first, so she takes the governor card and an indigo plantation. Bruno also gets an indigo plantation, and Chloé a corn plantation.",
     ["s1#p2"], full=True, title=("Chaque joueur", "Each player"),
     views={"mat-p1": None, "mat-p2": None, "mat-p3": None},
     highlight=hl(A1.island[(0, 0)][0], "gold-p1", "governor", B1.island[(0, 0)][0], C1.island[(0, 0)][0]))
step("setup-supply", "setup",
     "On retourne autant de plantations que de joueurs, plus une, ici quatre. Les autres forment la pioche, face cachée. Le bateau embarque un colon par joueur. À trois, la réserve garde cinquante-cinq colons et soixante-quinze points en jetons.",
     "One more plantation than there are players is turned face up, here four. The rest form the face-down draw pile. The colonist ship takes one colonist per player. With three players, the supply keeps 55 colonists and 75 points in chips.",
     ["s1#p2"], title=("Les réserves", "The supplies"),
     highlight=hl("plant-row", "plant-deck", "col-ship", "col-supply", "vp-supply"))
step("setup-roles", "setup",
     "À trois, on joue avec six rôles et les navires de quatre, cinq et six places. À quatre ou cinq joueurs, on ajoute le Chercheur d'or et on prend de plus grands navires.",
     "With three players, use six roles and the ships with four, five and six spaces. With four or five players, add the prospector and use bigger ships.",
     ["s1#p2"], title=("Rôles et navires", "Roles and ships"),
     highlight=hl("roles", "ship4", "ship5", "ship6"))

# ================================================================== tour 1
step("turn-choose", "turn",
     "Une partie dure une quinzaine de tours. Pendant un tour, chaque joueur choisit un rôle, l'un après l'autre. Le gouverneur choisit en premier, puis les autres à tour de rôle vers la gauche, parmi les rôles qui restent.",
     "A game lasts about fifteen rounds. In a round, each player picks a role, one after another. The governor picks first, then each other player in turn to the left, from the roles still available.",
     ["s1#p3"], title=("Un tour de jeu", "A round"),
     highlight=hl("governor", "roles"))
step("turn-phase", "turn",
     "Un tour compte donc une phase par joueur. Une phase, c'est un rôle joué par tous, en commençant par celui qui l'a choisi. À la fin de chaque phase, on remet en place ce que le rôle a utilisé, comme les plantations, le bateau de colons, la maison de commerce ou les navires.",
     "So a round has one phase per player. A phase is one role played by everyone, starting with whoever picked it. At the end of each phase, whatever the role used is reset, such as the plantations, the colonist ship, the trading house or the cargo ships.",
     ["s1#p3"], title=("Une phase", "A phase"),
     highlight=hl("phase"))

# Paysan
roles_in_slots(taken={"settler": "p1"})
q = quarry_pile.pop()


def settler_quarry():
    A1.island[(1, 0)] = (q, "quarry")
    A1.place_all()


step("turn-settler", "turn",
     "Alice prend le Paysan, et la phase du Paysan commence. Chacun va défricher un nouveau champ en prenant une plantation visible. Grâce à son privilège, Alice peut prendre une carrière à la place. Elle la pose sur une case libre de son île.",
     "Alice takes the settler, and its phase begins. Everyone will clear a new field by taking a face-up plantation. Thanks to her privilege, Alice may take a quarry instead. She places it on a free space of her island.",
     ["s1#p3"], title=("Paysan", "Settler"),
     highlight=hl("r-settler", "plant-row"),
     beats=[{"at": ("Grâce à son privilège", "Thanks to her privilege"), "highlight": hl("r-settler", "quarries"),
             "callouts": [co("r-settler:priv", "Privilège : une carrière", "Privilege: a quarry", "right", [0, 20])]},
            {"at": ("Elle la pose", "She places it"), "do": settler_quarry, "highlight": hl("r-settler", q, "quarries")}])
B1.island[(1, 0)] = (row1[0], "corn")
C1.island[(1, 0)] = (row1[1], "sugar")
B1.place_all(); C1.place_all()
step("turn-settler-others", "turn",
     "Puis, dans le sens des aiguilles d'une montre, Bruno prend un maïs et Chloé un sucre. Une tuile posée sur l'île n'en bouge plus jamais.",
     "Then, clockwise, Bruno takes a corn plantation and Chloé a sugar plantation. A tile placed on the island never moves again.",
     ["s1#p3"], highlight=hl(row1[0], row1[1], "plant-row"),
     beats=[{"at": ("Puis, dans le sens", "Then, clockwise"), "take": ["*"], "seq": [["@island-p2"], ["@island-p3"]]}])
row2 = [plantation(new("t-tobacco"), "tobacco", "deck-1"), plantation(new("t-corn"), "corn", "deck-1"), plantation(new("t-indigo"), "indigo", "deck-1"), plantation(new("t-sugar"), "sugar", "deck-1")]


def settler_refill():
    for t in row1[2:]:
        S[t] = {"zone": "plant-discard", "scale": 0.8}
    for t in row2:
        S[t] = {"zone": "plant-row", "scale": 0.8}


step("turn-settler-refill", "turn",
     "Tout le monde a pris sa tuile, la phase du Paysan se termine. Les plantations restantes vont à la défausse, et on en retourne quatre nouvelles. Le tour, lui, continue, et c'est à Bruno de choisir un rôle.",
     "Everyone has taken a tile, so the settler phase ends. The remaining plantations are discarded, and four new ones are turned face up. The round goes on, and it is now Bruno's turn to pick a role.",
     ["s1#p3"], title=("Fin de phase : Paysan", "End of phase: settler"), highlight=hl("plant-row"),
     beats=[{"at": ("Les plantations restantes", "The remaining plantations"), "do": settler_refill,
             "seq": [["@plant-discard"], ["@plant-row"]], "highlight": hl("plant-row", "plant-discard", "plant-deck")}])

# Maire
roles_in_slots(taken={"settler": "p1", "mayor": "p2"})
priv = colonist()


def mayor_priv():
    B1.waiting = [priv]
    B1.place_all()


def mayor_ship():
    B1.waiting = [priv, ship_cols[0]]
    C1.waiting = [ship_cols[1]]
    A1.waiting = [ship_cols[2]]
    for pl in (A1, B1, C1):
        pl.place_all()


step("turn-mayor", "turn",
     "Bruno prend le Maire. Son privilège, c'est un colon de plus, pris dans la réserve. Puis on débarque les colons du bateau, un par un, en commençant par Bruno. Le bateau en a toujours au moins un par joueur. Ici chacun en reçoit un, mais s'il en reste, les premiers servis en ont un de plus.",
     "Bruno takes the mayor. His privilege is one extra colonist from the supply. Then the ship is unloaded one colonist at a time, starting with Bruno. It always holds at least one per player. Here everyone gets one, but any extra ones go to the first players served.",
     ["s1#p4"], title=("Maire", "Mayor"),
     highlight=hl("r-mayor"),
     beats=[{"at": ("Son privilège", "His privilege"), "highlight": hl("r-mayor:priv", "col-supply", "sanjuan-p2")},
            # fin de la phrase du privilège = début du débarquement : on allume déjà le bateau et les San Juan
            {"at": ("Son privilège", "His privilege"), "do": mayor_priv, "highlight": hl("col-ship", "sanjuan-p1", "sanjuan-p2", "sanjuan-p3")},
            {"at": ("Puis on débarque", "Then the ship is unloaded"), "do": mayor_ship,
             "seq": [[ship_cols[0]], [ship_cols[1]], [ship_cols[2]]],
             "highlight": hl("col-ship", "sanjuan-p1", "sanjuan-p2", "sanjuan-p3")}])
A1.occ[q] = A1.waiting; A1.waiting = []
B1.occ[B1.island[(0, 0)][0]] = [B1.waiting[0]]
B1.occ[B1.island[(1, 0)][0]] = [B1.waiting[1]]; B1.waiting = []
C1.occ[C1.island[(0, 0)][0]] = C1.waiting; C1.waiting = []
for pl in (A1, B1, C1):
    pl.place_all()
step("turn-mayor-place", "turn",
     "Chacun installe ses colons sur les cercles libres de ses plantations, carrières et bâtiments, et peut déplacer ceux déjà en place. Alice met le sien sur sa carrière. Un colon n'attend à San Juan que si tous les cercles sont déjà pris. Ensuite, les colons ne bougent plus jusqu'au prochain Maire.",
     "Everyone puts their colonists on free circles of their plantations, quarries and buildings, and may rearrange the ones already there. Alice puts hers on her quarry. A colonist only waits in San Juan when every circle is taken. After that, they all stay put until the next mayor.",
     ["s1#p4"], camera=["island-p1", "sanjuan-p1"], highlight=hl("sanjuan-p1", "sanjuan-p2", "sanjuan-p3"),
     beats=[{"at": ("Chacun installe", "Everyone puts"), "take": ["*"], "highlight": hl(q, "sanjuan-p1"), "seq": [["@island-p2", "@city-p2"], ["@island-p3", "@city-p3"], ["@island-p1", "@city-p1"]]}])
# remplissage : cercles vides des bâtiments = 0 -> minimum 3
empty_circles = sum(BLD[k]["circ"] - len(pl.occ.get(b, [])) for pl in (A1, B1, C1) for b, k in pl.city.values())
refill = max(empty_circles, 3)
assert refill == 3
ship_cols = [colonist() for _ in range(refill)]
for c in ship_cols:
    S[c] = {"zone": "col-ship"}
step("turn-mayor-refill", "turn",
     "Tout le monde est installé, la phase du Maire se termine. Le bateau repart chercher un colon par cercle vide sur les bâtiments de toutes les cités, et au moins un par joueur. Aucun bâtiment n'est encore construit, il en ramène donc trois.",
     "Everyone is settled, so the mayor phase ends. The ship goes back for one colonist per empty circle on the buildings of all cities, and at least one per player. No building exists yet, so it brings back three.",
     ["s1#p4"], title=("Fin de phase : Maire", "End of phase: mayor"), highlight=hl("col-ship", "col-supply", "city-p1"),
     beats=[{"at": ("Aucun bâtiment n'est", "No building exists"), "take": ["*"]}])

# Bâtisseur
roles_in_slots(taken={"settler": "p1", "mayor": "p2", "builder": "p3"})
bc = building(new("b-ssugar-c"), "ssugar", source="b-ssugar")
cost = BLD["ssugar"]["cost"] - 1  # privilège
assert cost == 1


def chloe_build():
    C1.city[(0, 0)] = (bc, "ssugar")
    C1.place_all()


def chloe_pay():
    pay(C1, cost)
    C1.place_all()


step("turn-builder-chloe", "turn",
     "Passons au domaine de Chloé. Elle prend le Bâtisseur. Elle construit une petite raffinerie de sucre, qui coûte deux doublons. Son privilège lui fait économiser un doublon, elle n'en paie donc qu'un.",
     "Over to Chloé's estate. She takes the builder. She builds a small sugar mill, which costs two doubloons. Her privilege saves her one, so she pays just one.",
     ["s1#p4"], title=("Bâtisseur", "Builder"),
     views={"mat-p3": {"x": 8, "y": 8, "scale": 1}, "mat-p1": {"x": 150, "y": 694, "scale": 0.2}},
     camera=["city-p3", "taken-p3", "gold-p3"],
     highlight=hl("r-builder"),
     beats=[{"at": ("Elle construit", "She builds"), "do": chloe_build, "highlight": hl(bc, "b-ssugar")},
            {"at": ("Son privilège", "Her privilege"), "do": chloe_pay, "highlight": hl("r-builder:priv", bc, "gold-p3", "bank"),
             "callouts": [co(f"{bc}:cost", "2 − 1 = 1 doublon", "2 − 1 = 1 doubloon", "bottom")]}])
ba = building(new("b-sindigo-a"), "sindigo", source="b-sindigo")
quarries_occ = sum(1 for t, k in A1.island.values() if k == "quarry" and A1.occupied(t))
cost = max(0, BLD["sindigo"]["cost"] - min(quarries_occ, BLD["sindigo"]["col"]))
assert cost == 0
A1.city[(0, 0)] = (ba, "sindigo")
A1.place_all()
step("turn-builder-alice", "turn",
     "Retour au domaine d'Alice. Elle construit une petite teinturerie d'indigo. Sa carrière est exploitée, la pierre lui fait économiser un doublon, et le bâtiment ne lui coûte rien. Bruno passe, car construire n'est jamais obligatoire.",
     "Back to Alice's estate. She builds a small indigo plant. Her quarry is worked, and the stone saves her one doubloon, so the building costs her nothing. Bruno passes, since building is never required.",
     ["s1#p4"], views={"mat-p3": None, "mat-p1": None}, camera=["island-p1", "city-p1"],
     highlight=hl("b-sindigo", q),
     beats=[{"at": ("Elle construit", "She builds"), "take": ["*"], "highlight": hl(ba, q, "b-sindigo"),
             "callouts": [co(f"{ba}:cost", "1 − 1 carrière = 0", "1 − 1 quarry = 0", "bottom"),
                          co(f"{q}:circle", "Colon sur le cercle : −1", "Colonist on the circle: −1", "bottom", [0, 10])]}])
assert [len(p.coins) for p in (A1, B1, C1)] == [2, 2, 1]
# fin de tour
end_coins = {r: [coin()] for r in ("craftsman", "trader", "captain")}
roles_in_slots(end_coins, taken={"settler": "p1", "mayor": "p2", "builder": "p3"})
step("turn-round-end", "turn",
     "Chaque joueur a choisi un rôle et toutes les phases sont jouées, le tour est fini. On pose un doublon de la banque sur chacun des trois rôles que personne n'a pris. Le joueur qui choisira l'un de ces rôles plus tard empochera ses doublons.",
     "Each player has picked a role and every phase has been played, so the round is over. One doubloon from the bank goes on each of the three roles nobody took. Whoever picks one of them later will pocket its doubloons.",
     ["s1#p3", "s1#p7"], title=("Fin du tour", "End of the round"),
     highlight=hl("r-craftsman", "r-trader", "r-captain", "bank"),
     beats=[{"at": ("On pose un doublon", "One doubloon from"), "take": ["*"]}])
roles_in_slots(end_coins)
gov("p2")
step("turn-governor", "turn",
     "Les rôles choisis reviennent au milieu, et la carte Gouverneur passe au joueur de gauche. Au tour suivant, c'est Bruno qui choisira son rôle le premier.",
     "The chosen roles go back to the middle, and the governor card passes to the left. Next round, Bruno will be the first to pick a role.",
     ["s1#p3", "s1#p7"], title=("Nouveau gouverneur", "New governor"),
     highlight=hl("governor", "roles"),
     beats=[{"at": ("Les rôles choisis", "The chosen roles"), "take": ["*"], "seq": [["@roles"], ["governor"]]}])

# ================================================================== quelques tours plus tard
S = copy.deepcopy(LATER)
A, B, C = LATER_PLAYERS
step("turn-later", "turn",
     "Quelques tours plus tard, Alice est de nouveau gouverneur. Son île compte sept tuiles, dont six sont exploitées par un colon. Sa cité a trois bâtiments, chacun avec son colon.",
     "A few rounds later, Alice is governor again. Her island has seven tiles, six of them worked by a colonist. Her city has three buildings, each with its colonist.",
     ["s1#p3"], full=True, title=("Quelques tours plus tard", "A few rounds later"),
     highlight=hl("island-p1", "city-p1", "governor"))

# Producteur
coins_on = {"mayor": role_coins["mayor"]}
roles_in_slots(coins_on, taken={"craftsman": "p1"})
A.coins += role_coins["craftsman"]
A.place_all()
prodA = A.production()
assert prodA == {"corn": 1, "indigo": 1, "sugar": 1, "tobacco": 0, "coffee": 0}, prodA
step("turn-craft-rule", "turn",
     "Alice prend le Producteur, avec le doublon posé dessus. Pour faire de l'indigo, il faut des colons à la fois dans les champs d'indigo et dans la teinturerie. Alice a deux champs cultivés, mais sa petite teinturerie n'a qu'une place. Elle ne traite qu'une récolte, et Alice ne produit qu'un baril d'indigo.",
     "Alice takes the craftsman, along with the doubloon on it. Making indigo takes colonists both in the indigo fields and in the indigo plant. Alice has two worked fields, but her small indigo plant has room for one colonist. It processes only one crop, so Alice makes a single barrel of indigo.",
     ["s1#p5", "s1#p8"], title=("Producteur", "Craftsman"),
     camera=["mat-p1", "taken-p1"], highlight=hl("r-craftsman", "gold-p1"),
     beats=[{"at": ("Alice prend le Producteur", "Alice takes the craftsman"), "take": ["*"], "seq": [["r-craftsman"], ["@gold-p1"]],
             "highlight": hl(a_ind1, a_ind2, a_sind),
             "callouts": [co(a_sind, "1 seul cercle → 1 indigo", "Only 1 circle → 1 indigo", "bottom", [0, 0])]}])
for g, n in prodA.items():
    for _ in range(n):
        A.goods.append(barrel(g))
A.place_all()
assert B.production() == {"corn": 3, "indigo": 1, "sugar": 0, "tobacco": 0, "coffee": 0}
assert C.production() == {"corn": 0, "indigo": 0, "sugar": 0, "tobacco": 0, "coffee": 2}


def craft_priv():
    A.goods.append(barrel("sugar"))  # privilège : un type produit
    A.place_all()


def craft_others():
    for pl in (B, C):
        for g, n in pl.production().items():
            for _ in range(n):
                pl.goods.append(barrel(g))
        pl.place_all()


step("turn-craft-produce", "turn",
     "Alice produit un maïs, un indigo et un sucre. Le maïs n'a pas besoin d'usine. Son privilège lui donne un baril de plus d'un type qu'elle vient de produire, et elle prend un sucre. Bruno et Chloé produisent aussi.",
     "Alice produces one corn, one indigo and one sugar. Corn needs no factory. Her privilege gives her one more barrel of a kind she just produced, and she takes one more sugar. Bruno and Chloé produce too.",
     ["s1#p5", "s1#p8"],
     highlight=hl("goods-p1", "supply"),
     beats=[{"at": ("Alice produit un maïs", "Alice produces one corn"), "take": ["*"], "highlight": hl("goods-p1", a_corn, a_sugar, a_ssug, "supply")},
            {"at": ("Son privilège", "Her privilege"), "do": craft_priv, "highlight": hl("r-craftsman:priv", "goods-p1", "supply")},
            {"at": ("Bruno et Chloé", "Bruno and Chloé"), "do": craft_others, "seq": [["@goods-p2"], ["@goods-p3"]],
             "highlight": hl("goods-p2", "goods-p3", "supply")}])
assert len(A.goods_of("sugar")) == 3

# Marchand
TH = list(th_later)
th_types = lambda: {x.split("-")[1] for x in TH}


def sell(pl, g, priv=False):
    assert len(TH) < 4 and g not in th_types(), g
    b = pl.goods_of(g)[0]
    pl.goods.remove(b)
    TH.append(b)
    S[b] = {"zone": "th"}
    gain = GOODS[g][5] + (1 if priv else 0) + (1 if pl.has("smarket") else 0)
    earn(pl, gain)
    pl.place_all()
    return gain


roles_in_slots(coins_on, taken={"craftsman": "p1", "trader": "p2"})
step("turn-trader-bruno", "turn",
     "Bruno prend le Marchand. La maison de commerce contient déjà un maïs, vendu lors d'un tour précédent. Bruno y vend un indigo, qui lui rapporte un doublon, plus un pour son privilège.",
     "Bruno takes the trader. The trading house already holds one corn, sold in an earlier round. Bruno sells one indigo there, which earns him one doubloon, plus one for his privilege.",
     ["s1#p5"], title=("Marchand", "Trader"),
     highlight=hl("r-trader"),
     beats=[{"at": ("La maison de commerce contient", "The trading house already"), "highlight": hl("th")},
            {"at": ("Bruno y vend", "Bruno sells"), "do": lambda: sell(B, "indigo", priv=True), "seq": [["@th"], ["@gold-p2"]],
             "highlight": hl("th", "th-price:indigo", "gold-p2", "bank")}])
gc = sell(C, "tobacco")
assert gc == 3
step("turn-trader-chloe", "turn",
     "Chloé vend un tabac, pour trois doublons. Chacun ne vend qu'un baril par phase, et la maison de commerce n'a que quatre places.",
     "Chloé sells one tobacco for three doubloons. Each player sells only one barrel per phase, and the trading house has just four spaces.",
     ["s1#p5"], highlight=hl("th", "th-price:tobacco", "gold-p3"),
     beats=[{"at": ("Chloé vend un tabac", "Chloé sells one tobacco"), "take": ["*"], "seq": [["@th", "@goods-p3"], ["@gold-p3"]]}])
a_indigo_barrel = A.goods_of("indigo")[0]
assert "indigo" in th_types()
step("turn-trader-alice", "turn",
     "Alice voudrait vendre son indigo, mais la maison de commerce en a déjà un, et n'achète jamais deux fois la même marchandise. Alice vend donc un sucre, pour deux doublons, plus un grâce au colon de son petit marché.",
     "Alice would like to sell her indigo, but the trading house already has one, and it only buys goods it does not have yet. So Alice sells one sugar for two doubloons, plus one thanks to the colonist in her small market.",
     ["s1#p5", "s1#p9"],
     highlight=hl(a_indigo_barrel, style="danger") + hl("th"),
     callouts=[co(a_indigo_barrel, "Indigo déjà vendu : refusé", "Indigo already there: refused", "bottom")],
     beats=[{"at": ("Alice vend donc", "So Alice sells"), "do": lambda: sell(A, "sugar"), "seq": [["@th"], ["@gold-p1"]],
             "highlight": hl("th", "th-price:sugar", a_smk, "gold-p1", "bank")}])
assert [len(p.coins) for p in (A, B, C)] == [7, 6, 5], [len(p.coins) for p in (A, B, C)]
assert len(TH) == 4
for b in TH:
    del S[b]
TH.clear()
step("turn-trader-end", "turn",
     "Tout le monde a vendu ou passé, la phase du Marchand se termine. La maison de commerce est pleine avec quatre barils, on la vide dans la réserve. Si elle n'était pas pleine, elle garderait ses barils pour la prochaine fois.",
     "Everyone has sold or passed, so the trader phase ends. The trading house is full with four barrels, so it is emptied into the supply. If it were not full, it would keep its barrels until next time.",
     ["s1#p5"], title=("Fin de phase : Marchand", "End of phase: trader"),
     camera=["trading", "supply"], highlight=hl("th", "supply"),
     beats=[{"at": ("La maison de commerce est pleine", "The trading house is full"), "take": ["*"]}])

# Capitaine
SHIPS = {4: [], 5: [], 6: []}
roles_in_slots(coins_on, taken={"craftsman": "p1", "trader": "p2", "captain": "p3"})


def ship_type(cap):
    return SHIPS[cap][0].split("-")[1] if SHIPS[cap] else None


def legal_ship(g):
    for cap, cargo in SHIPS.items():
        if ship_type(cap) == g:
            return cap if len(cargo) < cap else None
    empties = [cap for cap in SHIPS if not SHIPS[cap]]
    return max(empties) if empties else None


def can_load(pl):
    return any(legal_ship(x.split("-")[1]) for x in pl.goods)


captain_bonus = {"done": False}


def load(pl, g, captain=False):
    cap = legal_ship(g)
    assert cap, (pl.p, g)
    have = pl.goods_of(g)
    n = min(len(have), cap - len(SHIPS[cap]))
    for b in have[:n]:
        pl.goods.remove(b)
        SHIPS[cap].append(b)
        S[b] = {"zone": f"ship{cap}"}
    pts = n + (1 if captain and not captain_bonus["done"] else 0)
    if captain:
        captain_bonus["done"] = True
    pl.place_all()
    return cap, n, pts


def score(pl, pts):
    earn_vp(pl, pts)
    pl.place_all()


assert can_load(C)
cap, n, pts = load(C, "coffee", captain=True)
assert (cap, n, pts) == (6, 2, 3)
c_pts = pts
step("turn-captain-chloe", "turn",
     "Chloé prend le Capitaine. Tous les navires sont vides, elle doit donc prendre le plus grand pour charger ses deux cafés. Chaque baril rapporte un point, plus un pour son privilège, soit trois points.",
     "Chloé takes the captain. All the ships are empty, so she must use the largest one to load her two coffees. Each barrel earns one point, plus one for her privilege, three points in all.",
     ["s1#p5", "s1#p6"], title=("Capitaine", "Captain"),
     highlight=hl("r-captain", "ship6", "goods-p3"),
     beats=[{"at": ("Tous les navires", "All the ships"), "take": ["@ship6"], "highlight": hl("ship4", "ship5", "ship6", "goods-p3")},
            {"at": ("Chaque baril rapporte", "Each barrel earns"), "do": lambda: score(C, c_pts),
             "highlight": hl("r-captain:priv", "ship6", "vp-p3", "vp-supply")}])
alice_load = {}


def alice_sugar():
    alice_load["r"] = load(A, "sugar")


def alice_score():
    score(A, alice_load["r"][2])


step("turn-captain-alice", "turn",
     "C'est ensuite au tour d'Alice. Elle est obligée de charger, et autant de barils qu'elle peut. Elle choisit le sucre. Aucun navire n'en transporte, elle prend donc le plus grand navire vide pour charger ses deux barils. Ils lui rapportent deux points.",
     "Next it's Alice's turn. She has to load, and as many barrels as she can. She picks sugar. No ship carries any yet, so she takes the largest empty ship to load her two barrels. They earn her two points.",
     ["s1#p5", "s1#p6"], camera=["goods-p1", "ship4", "ship6"], highlight=hl("goods-p1"),
     beats=[{"at": ("Aucun navire n'en", "No ship carries"), "do": alice_sugar, "highlight": hl("ship5", "goods-p1")},
            {"at": ("Ils lui rapportent", "They earn her"), "do": alice_score, "highlight": hl("ship5", "vp-p1", "vp-supply")}])
assert alice_load["r"] == (5, 2, 2)
cap, n, pts = load(B, "corn")
assert (cap, n, pts) == (4, 4, 4)
score(B, pts)
step("turn-captain-bruno", "turn",
     "Bruno prend le dernier navire vide, celui de quatre places, pour charger ses quatre maïs. Le navire est maintenant plein, et Bruno gagne quatre points.",
     "Bruno takes the last empty ship, the one with four spaces, to load his four corn. The ship is now full, and Bruno scores four points.",
     ["s1#p5", "s1#p6"], camera=["ship4", "ship6", "mat-p2"], highlight=hl("ship4", "goods-p2"),
     beats=[{"at": ("Bruno prend le dernier", "Bruno takes the last"), "take": ["@ship4"]},
            {"at": ("Le navire est maintenant", "The ship is now"), "take": ["*"], "highlight": hl("ship4", "vp-p2", "vp-supply")}])
assert not any(can_load(p) for p in (C, A, B))
a_corn_b = A.goods_of("corn")[0]
step("turn-captain-stuck", "turn",
     "On refait le tour tant que quelqu'un peut charger. Alice a encore un maïs et un indigo, mais le navire du maïs est plein et chaque navire transporte déjà un autre type. Le chargement s'arrête.",
     "Players keep going round as long as someone can load. Alice still has one corn and one indigo, but the corn ship is full and every other ship already carries another kind. Loading stops.",
     ["s1#p5"], camera=["goods-p1", "ship4", "ship6"], highlight=hl(a_corn_b, a_indigo_barrel, style="danger") + hl("ship4", "ship5", "ship6"),
     callouts=[co("ship4", "Maïs : navire plein", "Corn: ship is full", "bottom"),
               co("ship6", "Pas de navire vide pour l'indigo", "No empty ship for indigo", "bottom")])


def alice_store():
    A.goods.remove(a_corn_b)
    del S[a_corn_b]
    A.place_all()
    assert len(A.goods) == 1


step("turn-captain-store", "turn",
     "Plus personne ne peut charger, la phase se termine. Sans entrepôt, les marchandises s'abîment, et chacun ne garde qu'un seul baril. Alice garde son indigo et rend son maïs. Un entrepôt où travaille un colon permet d'en garder plus.",
     "Nobody can load any more, so the phase ends. Without a warehouse, goods spoil, and each player keeps just one barrel. Alice keeps her indigo and returns her corn. A warehouse with a colonist working there lets its owner keep more.",
     ["s1#p6"], title=("Fin de phase : Capitaine", "End of phase: captain"), highlight=hl("goods-p1"),
     beats=[{"at": ("Alice garde son indigo", "Alice keeps her indigo"), "do": alice_store,
             "highlight": hl("goods-p1", "supply", "b-swarehouse", "b-lwarehouse")}])
for cap, cargo in SHIPS.items():
    if len(cargo) == cap:
        for b in cargo:
            del S[b]
        SHIPS[cap] = []
assert SHIPS[4] == [] and len(SHIPS[5]) == 2 and len(SHIPS[6]) == 2
step("turn-captain-ships", "turn",
     "Toujours en fin de phase, seuls les navires pleins partent pour l'Europe, et les quatre maïs retournent à la réserve. Le sucre et le café restent à bord jusqu'au prochain Capitaine.",
     "Still at the end of the phase, only full ships sail for Europe, and the four corn go back to the supply. The sugar and coffee stay on board until the next captain.",
     ["s1#p6"], camera=["ship4", "ship6", "supply"], highlight=hl("ship4", "ship5", "ship6", "sup-corn"),
     beats=[{"at": ("Toujours en fin de phase", "Still at the end"), "take": ["*"]}])

# ================================================================== special
b_hut, b_harbor = "b-hut", "b-harbor"
qa = sum(1 for t, k in A.island.values() if k == "quarry" and A.occupied(t))
assert qa == 2
cost_hut = BLD["hut"]["cost"] - min(qa, BLD["hut"]["col"])
cost_harbor = BLD["harbor"]["cost"] - min(qa, BLD["harbor"]["col"])
assert (cost_hut, cost_harbor) == (1, 6)
step("special-quarry-cap", "special",
     "Les carrières font baisser le prix d'un bâtiment, dans une limite fixée par sa colonne sur le plateau. Une seule carrière compte dans la première colonne, deux dans la deuxième, et ainsi de suite. Avec ses deux carrières exploitées, Alice paierait donc la baraque de chantier un doublon, et le port six doublons.",
     "Quarries lower a building's price, up to a limit set by its column on the board. Only one quarry counts in the first column, two in the second, and so on. With her two worked quarries, Alice would therefore pay one doubloon for the construction hut, and six for the harbor.",
     ["s1#p4"], title=("Le plafond des carrières", "The quarry limit"), camera=["island-p1", "mkt3"],
     highlight=hl(a_q1, a_q2, b_hut, b_harbor),
     callouts=[co(b_hut, "2 − 1 = 1", "2 − 1 = 1", "left"), co(b_harbor, "8 − 2 = 6", "8 − 2 = 6", "left")])
step("special-buildings", "special",
     "Pendant la phase du Bâtisseur, chacun construit au plus un bâtiment, et jamais deux fois le même dans sa cité. Un grand bâtiment occupe deux cases de la cité. Il vaut quatre points, plus un bonus en fin de partie si un colon y travaille.",
     "During the builder phase, each player builds at most one building, and never the same one twice in their city. A large building takes two city spaces. It is worth four points, plus an end-of-game bonus if a colonist works there.",
     ["s1#p4", "s1#p10"], title=("Règles de construction", "Building rules"),
     highlight=hl("city-p1"),
     beats=[{"at": ("Un grand bâtiment", "A large building"), "highlight": hl("mkt4", "city-p1")}])
step("special-violet", "special",
     "Un bâtiment violet n'agit que si un colon y travaille. Par exemple, le port rapporte un point de plus à chaque chargement. Le petit entrepôt, lui, protège tous les barils d'un type à la fin de la phase du Capitaine.",
     "A violet building only takes effect if a colonist works there. For example, the harbor earns one more point each time its owner loads a ship. The small warehouse protects all barrels of one kind at the end of the captain phase.",
     ["s1#p9", "s1#p10"], title=("Bâtiments violets", "Violet buildings"),
     camera=["market", "supply"], highlight=hl("b-harbor", "b-swarehouse"),
     beats=[{"at": ("Par exemple, le port", "For example, the harbor"), "highlight": hl("b-harbor"),
             "callouts": [co("b-harbor", "Port : +1 point par chargement", "Harbor: +1 point per load", "left")]},
            {"at": ("Le petit entrepôt", "The small warehouse"), "highlight": hl("b-swarehouse"),
             "callouts": [co("b-swarehouse", "Petit entrepôt : garde 1 type", "Small warehouse: store 1 kind", "left")]}])
S["r-prospector"] = {"zone": "showcase", "x": 320, "y": 40, "scale": 1.6}
step("special-prospector", "special",
     "Le Chercheur d'or est un rôle de plus, qui ne sert qu'à quatre ou cinq joueurs. On en ajoute un à quatre joueurs, et deux à cinq joueurs. Il n'a pas d'action, et rapporte simplement un doublon à qui le choisit.",
     "The prospector is an extra role, used only with four or five players. One is added with four players, two with five. It has no action and simply gives one doubloon to whoever picks it.",
     ["s1#p2", "s1#p6"], title=("Chercheur d'or", "Prospector"),
     highlight=hl("r-prospector"))
del S["r-prospector"]

# ================================================================== end : nouvel état final
S = base_state()
F = Player("p1")
fin_island = {(0, 0): "indigo", (1, 0): "quarry", (2, 0): "corn", (3, 0): "indigo", (4, 0): "sugar", (5, 0): "quarry",
              (0, 1): "tobacco", (1, 1): "corn", (2, 1): "sugar", (3, 1): "tobacco", (4, 1): "coffee"}
for (c, r), k in fin_island.items():
    t = plantation(new(f"t-{k}"), k)
    F.island[(c, r)] = (t, k)
    if (c, r) != (4, 1):
        F.occ[t] = [colonist()]
fin_city = {(0, 0): "sindigo", (1, 0): "ssugar", (2, 0): "smarket", (0, 1): "hut", (0, 2): "lsugar", (1, 1): "tobacco", (2, 1): "harbor", (3, 1): "residence"}
for (c, r), k in fin_city.items():
    b = building(new(f"b-{k}-f"), k)
    F.city[(c, r)] = (b, k)
    F.occ[b] = [colonist()]
# PV en jetons : 21 = 4×5 + 1
for _ in range(4):
    F.vp.append(vp(5))
F.vp.append(vp(1))
earn(F, 4)
F.goods = [barrel("tobacco")]
F.place_all()
# cases de cité : la résidence couvre (3,1) et (3,2)
used = sum(2 if BLD[k]["large"] else 1 for k in fin_city.values())
assert used == 9

# Bruno et Chloé : domaines remplis, cohérents avec la feuille de score (TOT).
def fill(pl, island, city, worked_island, chips5, chips1, coins):
    for (c, r), k in island.items():
        t = plantation(new(f"t-{k}"), k)
        pl.island[(c, r)] = (t, k)
        if (c, r) in worked_island:
            pl.occ[t] = [colonist()]
    for (c, r), k in city.items():
        b = building(new(f"b-{k}-{pl.p}"), k)
        pl.city[(c, r)] = (b, k)
        pl.occ[b] = [colonist() for _ in range(BLD[k]["circ"] if BLD[k]["good"] else 1)][:2]
    for _ in range(chips5):
        pl.vp.append(vp(5))
    for _ in range(chips1):
        pl.vp.append(vp(1))
    earn(pl, coins)
    pl.place_all()
FB, FC = Player("p2"), Player("p3")
fill(FB, {(0, 0): "corn", (1, 0): "corn", (2, 0): "indigo", (3, 0): "indigo", (4, 0): "quarry", (5, 0): "corn",
          (0, 1): "indigo", (1, 1): "sugar", (2, 1): "quarry"},
     {(0, 0): "sindigo", (1, 0): "lindigo", (2, 0): "hacienda", (3, 0): "office", (0, 1): "wharf", (1, 1): "factory", (2, 1): "lwarehouse"},
     {(0, 0), (1, 0), (2, 0), (3, 0), (4, 0), (0, 1), (1, 1)}, 5, 0, 3)
fill(FC, {(0, 0): "corn", (1, 0): "sugar", (2, 0): "coffee", (3, 0): "coffee", (4, 0): "tobacco", (5, 0): "tobacco",
          (0, 1): "sugar", (1, 1): "quarry", (2, 1): "indigo", (3, 1): "tobacco"},
     {(0, 0): "ssugar", (1, 0): "coffee", (2, 0): "tobacco", (3, 0): "hospice", (0, 1): "lmarket", (1, 1): "guild"},
     {(0, 0), (1, 0), (2, 0), (3, 0), (4, 0), (0, 1), (1, 1)}, 3, 3, 2)
# Vérification des scores de Bruno et Chloé.
def vp_of(pl):
    return sum(5 if k.startswith("vp5") else 1 for k in pl.vp)
assert vp_of(FB) == 25 and vp_of(FC) == 18
assert sum(BLD[k]["vp"] for _, k in FB.city.values()) == 14 and not any(BLD[k]["large"] for _, k in FB.city.values())
assert sum(BLD[k]["vp"] for _, k in FC.city.values()) == 15
# Guilde de Chloé (avec colon) : +1 par petit bâtiment de production, +2 par grand.
small = sum(1 for _, k in FC.city.values() if BLD[k]["good"] and BLD[k]["col"] == 1)
big = sum(1 for _, k in FC.city.values() if BLD[k]["good"] and BLD[k]["col"] > 1)
assert small + 2 * big == 5
put_market(exclude=())
del S["b-residence"]
del S["b-guild"]
# Fin déclenchée : la réserve de jetons de points est vide.
del S["vp-sup"], S["vp-sup5"]
roles_in_slots()
gov("p2")
for t in quarry_pile[:1]:
    S[t] = {"zone": "quarries", "scale": 0.8}

vp_tokens = 4 * 5 + 1
vp_bld = sum(BLD[k]["vp"] for k in fin_city.values())
filled = len(fin_island)
res_bonus = 4 if filled <= 9 else {10: 5, 11: 6, 12: 7}[filled]
assert (vp_tokens, vp_bld, res_bonus) == (21, 16, 6)
TOT = {"p1": (21, 16, 6), "p2": (25, 14, 0), "p3": (18, 15, 5)}
tot = {p: sum(v) for p, v in TOT.items()}
assert tot == {"p1": 43, "p2": 39, "p3": 38}


def sheet_row(cid, fr, en, vals, bold=False, fill="#fffaf0"):
    fields = [{"id": "label", "x": 0, "y": 0, "w": 0.46, "h": 1, "fill": fill, "text": T(fr, en), "size": 0.42, "bold": bold, "align": "start"}]
    for i, v in enumerate(vals):
        fields.append({"id": f"v{i}", "x": 0.46 + i * 0.18, "y": 0, "w": 0.18, "h": 1, "fill": fill, "text": str(v), "size": 0.5, "bold": bold,
                       **({"color": PLAYERS[i][2]} if bold else {})})
    return comp({"id": cid, "kind": "tile", "size": [460, 40], "fields": fields})


sheet_row("sh-head", "Score", "Score", ["Alice", "Bruno", "Chloé"], bold=True, fill="#f3e9d2")
sheet_row("sh-tok", "Jetons de points", "Point chips", [v[0] for v in TOT.values()])
sheet_row("sh-bld", "Points des bâtiments", "Building points", [v[1] for v in TOT.values()])
sheet_row("sh-bonus", "Bonus des grands bâtiments", "Large building bonus", [v[2] for v in TOT.values()])
sheet_row("sh-total", "Total", "Total", list(tot.values()), bold=True, fill="#f3e9d2")
SH = lambda i: {"zone": "sheet", "x": 20, "y": 10 + i * 46}

fres = F.city[(3, 1)][0]
# Le dernier jeton de la réserve : Chloé le prend en chargeant un navire, et la fin est déclenchée.
last_chip = FC.vp[-1]
assert not last_chip.startswith("vp5")
S[last_chip] = {"zone": "vp-supply"}


def last_chip_taken():
    S[last_chip] = {"zone": "vp-p3", "index": len(FC.vp) - 1}


step("end-triggers", "end",
     "La partie s'arrête à la fin du tour où l'une de ces trois choses arrive. Le bateau de colons ne peut plus être rempli. Ou une cité remplit ses douze cases. Ou il n'y a plus de jetons de points. Ici, Chloé vient de prendre le dernier en chargeant un navire.",
     "The game ends at the end of the round in which one of three things happens. The colonist ship can no longer be filled. Or a city fills its twelve spaces. Or the victory point chips run out. Here, Chloé has just taken the last one by loading a ship.",
     ["s1#p7"], full=True, title=("Quand la partie s'arrête", "When the game ends"),
     highlight=hl("col-ship", "city-p1", "vp-supply"),
     beats=[{"at": ("Le bateau de colons", "The colonist ship"), "highlight": hl("col-ship", "col-supply"),
             "callouts": [co("col-supply", "Fin quand il en manque pour le bateau", "Ends when too few are left for the ship", "top")]},
            {"at": ("Ou une cité", "Or a city"), "highlight": hl("city-p1"),
             "callouts": [co("city-p1", "Fin quand les 12 cases sont prises", "Ends when all 12 spaces are taken", "right")]},
            {"at": ("Ou il n'y a plus", "Or the victory point"), "highlight": hl("vp-supply"),
             "callouts": [co("vp-supply", "Fin quand elle est vide", "Ends when it is empty", "top")]},
            {"at": ("Ici, Chloé", "Here, Chloé"), "do": last_chip_taken, "highlight": hl("vp-supply", "vp-p3", "mat-p3"),
             "callouts": [co("vp-supply", "Plus de jetons : dernier tour", "No chips left: last round", "top")]}])
S["sh-head"] = SH(0)
S["sh-tok"] = SH(1)
step("end-score-tokens", "end",
     "Pour le décompte final, chacun additionne d'abord les points gagnés en expédiant des marchandises. Alice a vingt et un points en jetons.",
     "For the final scoring, everyone first counts the points earned by shipping goods. Alice has 21 points in chips.",
     ["s1#p7"], title=("Points des expéditions", "Shipping points"),
     highlight=hl("vp-p1", "sh-tok"),
     beats=[{"at": ("Pour le décompte final", "For the final scoring"), "take": ["*"]}])
S["sh-bld"] = SH(2)
step("end-score-buildings", "end",
     "On ajoute les points imprimés sur ses bâtiments, avec ou sans colon. Ceux d'Alice valent seize points.",
     "Each player then adds the points printed on their buildings, with or without a colonist. Alice's are worth 16 points.",
     ["s1#p7"], title=("Points des bâtiments", "Building points"), highlight=hl("city-p1", "sh-bld"),
     beats=[{"at": ("On ajoute", "Each player then adds"), "take": ["*"]}])
S["sh-bonus"] = SH(3)
S["sh-total"] = SH(4)
step("end-score-bonus", "end",
     "Enfin, chaque grand bâtiment où travaille un colon donne son bonus. La résidence d'Alice rapporte six points pour onze cases d'île remplies. Avec quarante-trois points, Alice gagne.",
     "Finally, each large building with a colonist working there gives its bonus. Alice's residence earns six points for eleven filled island spaces. With 43 points, Alice wins.",
     ["s1#p7", "s1#p11"], title=("Bonus et vainqueur", "Bonuses and winner"),
     # Cadre fixe sur toute l'étape (la feuille de score entière, même ses lignes pas encore remplies) : pas de recadrage en fin de voix.
     camera=["island-p1", "city-p1", "sheet"], highlight=hl(fres),
     beats=[{"at": ("La résidence d'Alice", "Alice's residence"), "highlight": hl(fres, "island-p1"),
             "callouts": [co("island-p1", "Résidence : 9 cases d'île ou moins = 4, 10 = 5, 11 = 6, 12 = 7", "Residence: 9 island spaces or less = 4, 10 = 5, 11 = 6, 12 = 7", "right")]},
            {"at": ("Avec quarante-trois", "With 43 points"), "end": False, "take": ["sh-bonus", "sh-total"],
             "seq": [["sh-bonus"], ["sh-total"]], "highlight": hl("sh-bonus", "sh-total")}])
step("end-tie", "end",
     "En cas d'égalité, le joueur qui a le plus de doublons et de marchandises l'emporte.",
     "In case of a tie, the player with the most doubloons and goods wins.",
     ["s1#p7"], title=("Égalité", "Tie"), highlight=hl("gold-p1", "goods-p1"))

# ------------------------------------------------------------------ écriture
# Menu : sections (niveau 2) et titres des étapes (niveau 3).
SECTIONS = {
    "components": [("tiles", "Tuiles et rôles", "Tiles and roles", ["components-plantation", "components-building", "components-role", "components-market"]),
                   ("catalogue", "Tous les bâtiments", "All buildings", ["components-catalogue", "components-catalogue-prod", "components-catalogue-violet", "components-catalogue-large"]),
                   ("shared", "Matériel commun", "Shared components", ["components-board", "components-ships"])],
    "turn": [("round", "Tour et phase", "Round and phase", ["turn-choose", "turn-phase"]),
             ("settler", "Paysan", "Settler", ["turn-settler", "turn-settler-others", "turn-settler-refill"]),
             ("mayor", "Maire", "Mayor", ["turn-mayor", "turn-mayor-place", "turn-mayor-refill"]),
             ("builder", "Bâtisseur", "Builder", ["turn-builder-chloe", "turn-builder-alice"]),
             ("round-end", "Fin du tour", "End of round", ["turn-round-end", "turn-governor"]),
             ("craftsman", "Producteur", "Craftsman", ["turn-later", "turn-craft-rule", "turn-craft-produce"]),
             ("trader", "Marchand", "Trader", ["turn-trader-bruno", "turn-trader-chloe", "turn-trader-alice", "turn-trader-end"]),
             ("captain", "Capitaine", "Captain", ["turn-captain-chloe", "turn-captain-alice", "turn-captain-bruno", "turn-captain-stuck", "turn-captain-store", "turn-captain-ships"])],
}
TITLES = {
    "components-market": ("Le plateau des bâtiments", "The building board"),
    "components-catalogue": ("Vue d'ensemble", "Overview"),
    "components-board": ("Les quatre blocs", "The four blocks"),
    "turn-choose": ("Choisir un rôle", "Picking a role"), "turn-phase": ("Une phase", "A phase"),
    "turn-settler": ("Alice prend le Paysan", "Alice takes the settler"), "turn-settler-others": ("Bruno et Chloé", "Bruno and Chloé"),
    "turn-settler-refill": ("Fin de phase", "End of phase"),
    "turn-mayor": ("Bruno prend le Maire", "Bruno takes the mayor"), "turn-mayor-place": ("Placer ses colons", "Placing colonists"),
    "turn-mayor-refill": ("Fin de phase", "End of phase"),
    "turn-builder-chloe": ("Chloé construit", "Chloé builds"), "turn-builder-alice": ("Alice construit", "Alice builds"),
    "turn-round-end": ("Doublons sur les rôles", "Doubloons on roles"), "turn-governor": ("Nouveau gouverneur", "New governor"),
    "turn-later": ("Quelques tours plus tard", "A few rounds later"), "turn-craft-rule": ("Une usine, une récolte", "One factory, one crop"),
    "turn-craft-produce": ("Alice produit", "Alice produces"),
    "turn-trader-bruno": ("Bruno vend", "Bruno sells"), "turn-trader-chloe": ("Chloé vend", "Chloé sells"),
    "turn-trader-alice": ("Jamais deux fois le même type", "No duplicate goods"), "turn-trader-end": ("Fin de phase", "End of phase"),
    "turn-captain-chloe": ("Chloé charge", "Chloé loads"), "turn-captain-alice": ("Alice charge", "Alice loads"),
    "turn-captain-bruno": ("Bruno charge", "Bruno loads"), "turn-captain-stuck": ("Plus personne ne charge", "Nobody can load"),
    "turn-captain-store": ("Stockage", "Storage"), "turn-captain-ships": ("Navires pleins", "Full ships"),
}
by_id = {st["id"]: st for st in steps}
for ch, secs in SECTIONS.items():
    for sec_id, fr_, en_, ids in secs:
        for i in ids:
            assert by_id[i]["chapter"] == ch, i
            by_id[i]["section"] = sec_id
for i, (fr_, en_) in TITLES.items():
    by_id[i]["title"] = T(fr_, en_)
for st in steps:  # ordre des clés : section juste après le chapitre
    if "section" in st:
        sec = st.pop("section")
        items = list(st.items())
        st.clear()
        for k, v in items:
            st[k] = v
            if k == "chapter":
                st["section"] = sec
used_ids = set()
for s in steps:
    for k in (s.get("state") or {}):
        used_ids.add(k)
    for k in (s.get("delta") or {}):
        used_ids.add(k)
    for b in s.get("beats", []):
        used_ids.update(b.get("delta") or {})
comps = [c for c in comps if c["id"] in used_ids]

scenario = {
    "$schema": "../../schema/scenario.schema.json",
    "schemaVersion": "0.1",
    "game": {
        "slug": "puerto-rico",
        "title": T("Puerto Rico", "Puerto Rico"),
        "tagline": T("Chaque joueur développe son domaine colonial, produit, vend et expédie ses marchandises pour marquer le plus de points.",
                     "Each player develops a colonial estate, producing, selling and shipping goods to score the most points."),
        "languages": ["fr", "en"],
        "players": [3, 5],
        "durationMin": 120,
        "age": 12,
        "year": 2002,
        "publisher": "alea / Ravensburger (EN : Rio Grande Games)",
        "designers": ["Andreas Seyfarth"],
        "sources": [
            {"id": "s1", "label": "Puerto Rico — Règle du jeu, édition française (alea / Ravensburger 2017)",
             "url": "https://www.LeTempleDuJeu.fr/IMG/pdf/puertorico_regles.pdf", "accessed": "2026-12-05"},
            {"id": "s2", "label": "Puerto Rico — Rules (Rio Grande Games)",
             "url": "https://world-of-board-games.com.sg/docs/PuertoRico.pdf", "accessed": "2026-12-05"},
        ],
    },
    "board": {"width": 1400, "height": 862, "cardSize": [88, 124], "tokenSize": 24},
    "players": [{"id": p, "name": T(n, n), "color": c} for p, n, c in PLAYERS],
    "zones": zones,
    "components": comps,
    "chapters": [{"id": "goal", "title": T("But du jeu", "Goal")},
                 {"id": "components", "title": T("Matériel", "Components"),
                  "sections": [{"id": x[0], "title": T(x[1], x[2])} for x in SECTIONS["components"]]},
                 {"id": "setup", "title": T("Mise en place", "Setup")},
                 {"id": "turn", "title": T("Tour de jeu", "A round"),
                  "sections": [{"id": x[0], "title": T(x[1], x[2])} for x in SECTIONS["turn"]]},
                 {"id": "special", "title": T("Cas particuliers", "Special cases")}, {"id": "end", "title": T("Fin de partie", "End of game")}],
    "steps": steps,
}
for z in scenario["zones"]:
    if z["id"] in SLOTZ:
        z["slots"] = True
json.dump(scenario, open(OUT, "w"), ensure_ascii=False, indent=1)
from collections import Counter
print("steps", len(steps), Counter(s["chapter"] for s in steps))
