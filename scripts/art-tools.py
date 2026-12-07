#!/usr/bin/env python3
"""Outils pour préparer les visuels officiels d'un jeu (licence libre ou accord éditeur).

Sans IA, sans numpy : Pillow seulement, plus poppler (`pdfimages`) pour `pdf`.
Chaque commande écrit des fichiers et imprime un résumé court : l'agent ne regarde
que les planches contact et les superpositions de contrôle, jamais les images une à une.

  pdf      PDF → images intégrées (taille d'origine), index.tsv (page, taille) et planche contact
  contact  planche contact numérotée d'une liste d'images
  corners  coins d'un plateau / d'une carte posé sur un fond uni (photo, rendu)
  rectify  redresse une perspective (4 coins → rectangle)
  circle   disque vu de biais → disque rond, fond transparent
  trim     recadre en retirant le fond uni ou un cadre autour
  grid     découpe une planche régulière (cartes, tuiles) en cases
  slots    mesure les empreintes imprimées d'un plateau (cases d'une grille) + image de contrôle
  webp     conversion finale pour games/<slug>/images/ (taille max, qualité)

Lancer `python3 scripts/art-tools.py <commande> -h` pour les options.
"""
import argparse
import json
import os
import subprocess
import sys
from collections import deque

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps


# ------------------------------------------------------------------ utilitaires

def font(size):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Pillow < 10.1
        return ImageFont.load_default()


def border_color(im):
    """Couleur de fond : médiane des pixels du pourtour."""
    rgb = im.convert('RGB')
    w, h = rgb.size
    px = rgb.load()
    pts = [px[x, y] for x in range(0, w, max(1, w // 200)) for y in (0, h - 1)]
    pts += [px[x, y] for y in range(0, h, max(1, h // 200)) for x in (0, w - 1)]
    return tuple(sorted(p[i] for p in pts)[len(pts) // 2] for i in range(3))


def foreground_mask(im, tol):
    """Masque (L, 255 = objet) des pixels qui s'écartent du fond, ou de l'alpha s'il existe."""
    if im.mode in ('RGBA', 'LA') and im.getextrema()[-1][0] < 250:
        return im.getchannel('A').point(lambda a: 255 if a > 32 else 0)
    bg = Image.new('RGB', im.size, border_color(im))
    diff = ImageChops.difference(im.convert('RGB'), bg).convert('L')
    return diff.point(lambda d: 255 if d > tol else 0)


def largest_component(mask):
    """Plus grande composante connexe d'un masque réduit (liste de (x, y))."""
    w, h = mask.size
    px = mask.load()
    seen = bytearray(w * h)
    best = []
    for y0 in range(h):
        for x0 in range(w):
            if px[x0, y0] and not seen[y0 * w + x0]:
                comp, q = [], deque([(x0, y0)])
                seen[y0 * w + x0] = 1
                while q:
                    x, y = q.popleft()
                    comp.append((x, y))
                    for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                        if 0 <= nx < w and 0 <= ny < h and px[nx, ny] and not seen[ny * w + nx]:
                            seen[ny * w + nx] = 1
                            q.append((nx, ny))
                if len(comp) > len(best):
                    best = comp
    return best


def solve(a, b):
    """Système linéaire (élimination de Gauss avec pivot)."""
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        m[c], m[p] = m[p], m[c]
        for r in range(n):
            if r != c:
                f = m[r][c] / m[c][c]
                m[r] = [x - f * y for x, y in zip(m[r], m[c])]
    return [m[i][n] / m[i][i] for i in range(n)]


def perspective_coeffs(dst, src):
    """Coefficients PIL : point de sortie (dst) → point source (src)."""
    a, b = [], []
    for (x, y), (u, v) in zip(dst, src):
        a.append([x, y, 1, 0, 0, 0, -u * x, -u * y]); b.append(u)
        a.append([0, 0, 0, x, y, 1, -v * x, -v * y]); b.append(v)
    return solve(a, b)


def pts(s):
    v = [float(x) for x in s.replace(';', ',').split(',')]
    return list(zip(v[0::2], v[1::2]))


def save(im, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    im.save(path)
    print(f'{path} {im.size[0]}x{im.size[1]}')


# ------------------------------------------------------------------ commandes

def cmd_contact(a):
    files = a.images
    cols = a.cols or min(6, len(files))
    tw, th = a.thumb
    lab = 22
    rows = (len(files) + cols - 1) // cols
    sheet = Image.new('RGB', (cols * (tw + 8) + 8, rows * (th + lab + 8) + 8), '#d8d8d8')
    d = ImageDraw.Draw(sheet)
    f = font(14)
    for i, p in enumerate(files):
        im = Image.open(p)
        im = im.convert('RGBA')
        im.thumbnail((tw, th))
        x, y = 8 + (i % cols) * (tw + 8), 8 + (i // cols) * (th + lab + 8)
        checker = Image.new('RGB', im.size, '#ffffff')
        checker.paste(im, (0, 0), im)
        sheet.paste(checker, (x + (tw - im.width) // 2, y + (th - im.height) // 2))
        name = a.labels[i] if a.labels else f'{i + 1}. {os.path.basename(p)}'
        d.text((x, y + th + 3), name[:42], fill='#111', font=f)
    save(sheet, a.out)


def cmd_pdf(a):
    os.makedirs(a.outdir, exist_ok=True)
    lst = subprocess.run(['pdfimages', '-list', a.pdf], capture_output=True, text=True).stdout.splitlines()[2:]
    kinds, uses = {}, {}
    for line in lst:
        c = line.split()
        if len(c) > 10:
            # page, type, largeur, hauteur, couleur, objet (une image réutilisée garde son numéro d'objet)
            kinds[int(c[1])] = (int(c[0]), c[2], int(c[3]), int(c[4]), c[5], c[10])
            uses[c[10]] = uses.get(c[10], 0) + 1
    subprocess.run(['pdfimages', '-png', a.pdf, os.path.join(a.outdir, 'img')], check=True, stderr=subprocess.DEVNULL)
    kept, rows, seen = [], ['fichier\tpage\tlargeur\thauteur'], set()
    dropped = {'masque': 0, 'petite': 0, 'gris': 0, 'répétée': 0}
    for name in sorted(os.listdir(a.outdir)):
        if not name.startswith('img-') or not name.endswith('.png'):
            continue
        n = int(name[4:-4])
        page, kind, w, h, color, obj = kinds.get(n, (0, 'image', 0, 0, 'rgb', str(n)))
        path = os.path.join(a.outdir, name)
        # Masques de transparence, vignettes et filets, masques en niveaux de gris (détourages),
        # images reprises sur plusieurs pages (fonds, cadres décoratifs) : rien à découper.
        why = ('masque' if kind != 'image' else 'petite' if min(w, h) < a.min
               else 'gris' if color in ('gray', 'index') and not a.keep_gray
               else 'répétée' if obj in seen or (uses.get(obj, 1) >= 3 and not a.keep_repeated) else None)
        seen.add(obj)
        if why:
            dropped[why] += 1
            os.remove(path)
            continue
        new = os.path.join(a.outdir, f'p{page:02d}-{n:03d}.png')
        os.replace(path, new)
        kept.append(new)
        rows.append(f'{os.path.basename(new)}\t{page}\t{w}\t{h}')
    with open(os.path.join(a.outdir, 'index.tsv'), 'w') as fh:
        fh.write('\n'.join(rows) + '\n')
    print(f'{len(kept)} image(s) gardée(s) sur {len(kinds)} ; écartées : ' + ', '.join(f'{v} {k}' for k, v in dropped.items() if v) + ' ; index.tsv')
    for i in range(0, len(kept), a.per_sheet):
        part = kept[i:i + a.per_sheet]
        cmd_contact(argparse.Namespace(images=part, out=os.path.join(a.outdir, f'planche-{i // a.per_sheet + 1}.jpg'),
                                       cols=6, thumb=(220, 160), labels=[os.path.basename(p)[:-4] for p in part]))


def cmd_corners(a):
    im = Image.open(a.image)
    scale = min(1, 500 / max(im.size))
    small = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))))
    mask = foreground_mask(small, a.tol).filter(ImageFilter.MedianFilter(3))
    comp = largest_component(mask)
    if not comp:
        sys.exit('aucun objet trouvé : fond non uni ? essayer --tol')
    tl = min(comp, key=lambda p: p[0] + p[1]); br = max(comp, key=lambda p: p[0] + p[1])
    tr = max(comp, key=lambda p: p[0] - p[1]); bl = min(comp, key=lambda p: p[0] - p[1])
    c = [(round(x / scale), round(y / scale)) for x, y in (tl, tr, br, bl)]
    print(';'.join(f'{x},{y}' for x, y in c), ' # haut-gauche ; haut-droit ; bas-droit ; bas-gauche')
    if a.check:
        chk = im.convert('RGB')
        d = ImageDraw.Draw(chk)
        d.line(c + [c[0]], fill='#ff0080', width=max(2, im.width // 300))
        save(chk, a.check)


def cmd_rectify(a):
    im = Image.open(a.image)
    src = pts(a.corners)
    if len(src) != 4:
        sys.exit('--corners : 4 points x,y;x,y;x,y;x,y (haut-gauche, haut-droit, bas-droit, bas-gauche)')
    if a.size:
        w, h = a.size
    else:  # taille naturelle : moyenne des côtés opposés
        dist = lambda p, q: ((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2) ** .5
        w = round((dist(src[0], src[1]) + dist(src[3], src[2])) / 2)
        h = round((dist(src[0], src[3]) + dist(src[1], src[2])) / 2)
        if a.ratio:
            h = round(w / a.ratio)
    dst = [(0, 0), (w, 0), (w, h), (0, h)]
    out = im.transform((w, h), Image.PERSPECTIVE, perspective_coeffs(dst, src), Image.BICUBIC)
    save(out, a.out)


def cmd_circle(a):
    im = Image.open(a.image).convert('RGBA')
    mask = foreground_mask(im, a.tol)
    box = mask.getbbox()
    if not box:
        sys.exit('aucun objet trouvé')
    n = a.size or max(box[2] - box[0], box[3] - box[1])
    disc = im.crop(box).resize((n, n), Image.LANCZOS)
    alpha = Image.new('L', (n * 4, n * 4), 0)
    ImageDraw.Draw(alpha).ellipse((a.inset * 4, a.inset * 4, n * 4 - a.inset * 4 - 1, n * 4 - a.inset * 4 - 1), fill=255)
    disc.putalpha(ImageChops.multiply(disc.getchannel('A'), alpha.resize((n, n), Image.LANCZOS)))
    save(disc, a.out)


def cmd_trim(a):
    im = Image.open(a.image)
    if a.box:
        x, y, w, h = a.box
        box = (x, y, x + w, y + h)
    else:
        box = foreground_mask(im, a.tol).getbbox() or (0, 0, *im.size)
    b = a.inset
    save(im.crop((box[0] + b, box[1] + b, box[2] - b, box[3] - b)), a.out)


def cmd_grid(a):
    im = Image.open(a.image)
    x0, y0, x1, y1 = a.region or (0, 0, *im.size)
    cw, ch = (x1 - x0) / a.cols, (y1 - y0) / a.rows
    names = a.names.split(',') if a.names else []
    for r in range(a.rows):
        for c in range(a.cols):
            i = r * a.cols + c
            if names and (i >= len(names) or not names[i]):
                continue
            box = (round(x0 + c * cw + a.inset), round(y0 + r * ch + a.inset), round(x0 + (c + 1) * cw - a.inset), round(y0 + (r + 1) * ch - a.inset))
            save(im.crop(box), os.path.join(a.outdir, f'{names[i] if names else f"case-{r + 1}-{c + 1}"}.png'))


def line_map(gray, k, dark):
    """Traits fins (plus fins que k px) : chapeau haut-de-forme morphologique."""
    if dark:
        gray = ImageOps.invert(gray)
    opened = gray.filter(ImageFilter.MinFilter(k)).filter(ImageFilter.MaxFilter(k))
    return ImageChops.subtract(gray, opened)


def profile(lines, axis, region):
    x0, y0, x1, y1 = region
    px = lines.load()
    if axis == 'x':
        return [sum(px[x, y] for y in range(y0, y1)) for x in range(x0, x1)]
    return [sum(px[x, y] for x in range(x0, x1)) for y in range(y0, y1)]


def smooth(prof, r=1):
    return [sum(prof[max(0, i - r):i + r + 1]) / len(prof[max(0, i - r):i + r + 1]) for i in range(len(prof))]


def grid_fit(sm, n, pitch=None):
    """Grille régulière de n cases (début s, largeur w, pas p) qui passe par les traits les plus forts.
    Cherche d'abord grossièrement (pas de 2 px) puis affine au quart de pixel."""
    L = len(sm)
    at = lambda x: sm[min(L - 1, max(0, round(x)))]
    score = lambda s, w, p: sum(at(s + i * p) + at(s + w + i * p) for i in range(n))
    ps = [pitch] if pitch else range(int(L / n * 0.55), int(L / (n - 0.45)) + 1, 2)
    best = (-1, 0, 0, 0)
    for p in ps:
        for w in range(int(0.45 * p), int(0.97 * p), 2):
            for s in range(0, int(L - (n - 1) * p - w), 2):
                v = score(s, w, p)
                if v > best[0]:
                    best = (v, s, w, p)
    _, s0, w0, p0 = best
    q = [x / 4 for x in range(-12, 13)]
    for _ in range(2):
        cand = [(score(s0 + a, w0 + b, p0), s0 + a, w0 + b, p0) for a in q for b in q]
        _, s0, w0, p0 = max(cand)
        if not pitch:
            _, s0, w0, p0 = max((score(s0, w0, p0 + c), s0, w0, p0 + c) for c in q)
    return s0, w0, p0


def snap(sm, x, r=3):
    """Pic local le plus proche (grille un peu irrégulière) et épaisseur du trait à mi-hauteur."""
    L = len(sm)
    i = max(range(max(0, round(x) - r), min(L, round(x) + r + 1)), key=lambda k: sm[k])
    base = sorted(sm)[len(sm) // 4]
    half = base + (sm[i] - base) / 2
    l = i
    while l > 0 and sm[l - 1] > half and i - l < 10:
        l -= 1
    rr = i
    while rr < L - 1 and sm[rr + 1] > half and rr - i < 10:
        rr += 1
    return (l + rr) / 2, rr - l + 1


def cmd_slots(a):
    im = Image.open(a.image).convert('RGB')
    gray = im.convert('L')
    region = a.region and (a.region[0], a.region[1], a.region[0] + a.region[2], a.region[1] + a.region[3]) or (0, 0, *im.size)
    lines = line_map(gray, a.line_width * 2 + 1, a.dark)
    res = {}
    for axis, n, off in (('x', a.cols, region[0]), ('y', a.rows, region[1])):
        sm = smooth(profile(lines, axis, region))
        s, w, p = grid_fit(sm, n)
        edges = [snap(sm, s + i * p + d) for i in range(n) for d in (0, w)]
        starts = [edges[2 * i][0] + off for i in range(n)]
        ends = [edges[2 * i + 1][0] + off for i in range(n)]
        err = max(abs(e[0] - (s + i // 2 * p + (w if i % 2 else 0))) for i, e in enumerate(edges))
        res[axis] = {'starts': starts, 'ends': ends, 'stroke': sum(t for _, t in edges) / len(edges), 'size': w, 'pitch': p,
                     'first_center': off + s + w / 2, 'max_error': err}
    # Empreinte = milieu des traits (un trait de 4 px : moitié dans la case, moitié dehors).
    rects = [[round(res['x']['starts'][c], 1), round(res['y']['starts'][r], 1), round(res['x']['ends'][c] - res['x']['starts'][c], 1),
              round(res['y']['ends'][r] - res['y']['starts'][r], 1)] for r in range(a.rows) for c in range(a.cols)]
    k = lambda key: [round(res['x'][key], 1), round(res['y'][key], 1)]
    out = {'image': os.path.basename(a.image), 'image_size': list(im.size), 'cols': a.cols, 'rows': a.rows,
           'size': k('size'), 'pitch': k('pitch'), 'first_center': k('first_center'), 'stroke': k('stroke'), 'max_error': k('max_error'),
           'rects': rects,
           'note': "Grille régulière : case n° c (0…) centrée en first_center + c·pitch. size et rects = milieu des traits ; "
                   "l'intérieur visible d'une case est réduit de stroke/2 de chaque côté. max_error > 3 px : grille irrégulière "
                   "(redressement imparfait) ; size x ≠ size y pour des cases carrées : proportions à corriger (rectify --size)."}
    js = json.dumps(out, ensure_ascii=False, indent=1)
    if a.json:
        with open(a.json, 'w') as fh:
            fh.write(js + '\n')
        print(f"{a.json} : cases {out['size']} px, pas {out['pitch']}, trait {out['stroke']}, écart max {out['max_error']}")
    else:
        print(js)
    if a.check:
        chk = im.copy()
        d = ImageDraw.Draw(chk)
        for x, y, w, h in rects:
            d.rectangle((x, y, x + w, y + h), outline='#ff0080', width=max(1, round(res['x']['stroke'] / 2)))
        save(chk, a.check)


def cmd_webp(a):
    im = Image.open(a.image)
    if a.max:
        im.thumbnail((a.max, a.max), Image.LANCZOS)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    im.save(a.out, 'WEBP', quality=a.quality, method=6)
    print(f'{a.out} {im.size[0]}x{im.size[1]} {os.path.getsize(a.out) // 1024} Ko')


# ------------------------------------------------------------------ arguments

def nums(n):
    def parse(s):
        v = [int(float(x)) for x in s.split(',')]
        if len(v) != n:
            raise argparse.ArgumentTypeError(f'{n} nombres séparés par des virgules')
        return v
    return parse


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='cmd', required=True)

    s = sub.add_parser('pdf', help='images intégrées à un PDF + index + planches contact')
    s.add_argument('pdf'); s.add_argument('outdir')
    s.add_argument('--min', type=int, default=80, help='plus petit côté gardé, en px (défaut 80)')
    s.add_argument('--per-sheet', type=int, default=24)
    s.add_argument('--keep-gray', action='store_true', help='garder les images en niveaux de gris (règle en noir et blanc)')
    s.add_argument('--keep-repeated', action='store_true', help='garder les images reprises sur 3 pages ou plus')
    s.set_defaults(f=cmd_pdf)

    s = sub.add_parser('contact', help='planche contact numérotée')
    s.add_argument('out'); s.add_argument('images', nargs='+')
    s.add_argument('--cols', type=int); s.add_argument('--thumb', type=nums(2), default=[220, 160])
    s.set_defaults(f=cmd_contact, labels=None)

    s = sub.add_parser('corners', help='coins d\'un objet sur fond uni')
    s.add_argument('image'); s.add_argument('--tol', type=int, default=40); s.add_argument('--check', help='image de contrôle')
    s.set_defaults(f=cmd_corners)

    s = sub.add_parser('rectify', help='redresse une perspective')
    s.add_argument('image'); s.add_argument('out')
    s.add_argument('--corners', required=True, help='x,y;x,y;x,y;x,y : haut-gauche, haut-droit, bas-droit, bas-gauche')
    s.add_argument('--size', type=nums(2), help='taille de sortie L,H (sinon taille naturelle)')
    s.add_argument('--ratio', type=float, help='largeur / hauteur réelle du composant, si connue')
    s.set_defaults(f=cmd_rectify)

    s = sub.add_parser('circle', help='disque vu de biais → rond, fond transparent')
    s.add_argument('image'); s.add_argument('out')
    s.add_argument('--size', type=int); s.add_argument('--tol', type=int, default=40); s.add_argument('--inset', type=int, default=0)
    s.set_defaults(f=cmd_circle)

    s = sub.add_parser('trim', help='recadre (fond uni ou --box)')
    s.add_argument('image'); s.add_argument('out')
    s.add_argument('--box', type=nums(4), help='x,y,l,h'); s.add_argument('--tol', type=int, default=40)
    s.add_argument('--inset', type=int, default=0, help='px retirés en plus de chaque côté (cadre)')
    s.set_defaults(f=cmd_trim)

    s = sub.add_parser('grid', help='découpe une planche en cases')
    s.add_argument('image'); s.add_argument('outdir')
    s.add_argument('--cols', type=int, required=True); s.add_argument('--rows', type=int, required=True)
    s.add_argument('--region', type=nums(4), help='x0,y0,x1,y1 de la grille'); s.add_argument('--inset', type=int, default=0)
    s.add_argument('--names', help='noms des cases, ligne par ligne, séparés par des virgules (vide = ignorer)')
    s.set_defaults(f=cmd_grid)

    s = sub.add_parser('slots', help='mesure les empreintes imprimées (grille de cases)')
    s.add_argument('image'); s.add_argument('--cols', type=int, required=True); s.add_argument('--rows', type=int, required=True)
    s.add_argument('--region', type=nums(4), help='x,y,l,h de la zone des cases (exclut portrait, titre…)')
    s.add_argument('--line-width', type=int, default=4, help='épaisseur max des traits, en px (défaut 4)')
    s.add_argument('--dark', action='store_true', help='traits foncés sur fond clair (défaut : traits clairs)')
    s.add_argument('--json', help='écrit la mesure dans ce fichier'); s.add_argument('--check', help='image de contrôle')
    s.set_defaults(f=cmd_slots)

    s = sub.add_parser('webp', help='conversion finale')
    s.add_argument('image'); s.add_argument('out')
    s.add_argument('--max', type=int, help='plus grand côté, en px'); s.add_argument('--quality', type=int, default=82)
    s.set_defaults(f=cmd_webp)

    a = p.parse_args()
    a.f(a)


if __name__ == '__main__':
    main()
