"""
Michoro ya juu (hero) ya salamu za sikukuu: apps/static/images/greetings/<jina>.jpg (1200x520).

    python scripts/greeting_art.py        # inaandika upya michoro yote

Imechorwa kwa Pillow tu (hakuna picha za nje wala hakimiliki). Sehemu ya chini ya kila picha inayeyuka
kwenye rangi ya `base` ya mada yake (apps/greetings.py THEMES), ili maandishi ya HTML yaanze chini yake
bila mshono. JPEG kwa sababu Gmail/Outlook zinaichora kila mahali na ni ndogo.
"""
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter

W, H, S = 1200, 520, 2          # S = supersampling (kingo laini)
OUT = os.path.join(os.path.dirname(__file__), '..', 'apps', 'static', 'images', 'greetings')


def hexrgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def gradient(top, bottom, w=W * S, h=H * S):
    a, b = hexrgb(top), hexrgb(bottom)
    img = Image.new('RGB', (w, h))
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / (h - 1)
        d.line([(0, y), (w, y)], fill=tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3)))
    return img


def glow(img, xy, r, color, alpha=150, blur=40):
    layer = Image.new('RGBA', img.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).ellipse([xy[0] - r, xy[1] - r, xy[0] + r, xy[1] + r], fill=hexrgb(color) + (alpha,))
    layer = layer.filter(ImageFilter.GaussianBlur(blur * S))
    img.alpha_composite(layer)


def stars(d, rnd, n, color='#FFFFFF', ymax=0.7, size=(1, 3)):
    c = hexrgb(color)
    for _ in range(n):
        x, y = rnd.uniform(0, W * S), rnd.uniform(0, H * S * ymax)
        r = rnd.uniform(*size) * S
        d.ellipse([x - r, y - r, x + r, y + r], fill=c + (rnd.randint(90, 230),))


def star_shape(cx, cy, r_out, r_in, points=5, rot=-90):
    pts = []
    for i in range(points * 2):
        r = r_out if i % 2 == 0 else r_in
        a = math.radians(rot + i * 180 / points)
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def fade_bottom(img, base, start=0.72):
    """Sehemu ya chini inayeyuka kwenye rangi ya `base`."""
    w, h = img.size
    over = Image.new('RGBA', (w, h), hexrgb(base) + (0,))
    mask = Image.new('L', (w, h), 0)
    md = ImageDraw.Draw(mask)
    y0 = int(h * start)
    for y in range(y0, h):
        md.line([(0, y), (w, y)], fill=int(255 * ((y - y0) / (h - y0)) ** 1.6))
    over.putalpha(mask)
    img.alpha_composite(over)


def save(img, name):
    os.makedirs(OUT, exist_ok=True)
    img = img.convert('RGB').resize((W, H), Image.LANCZOS)
    img.save(os.path.join(OUT, f'{name}.jpg'), 'JPEG', quality=86, optimize=True, progressive=True)


# ── Christmas ─────────────────────────────────────────────────────────

def christmas():
    rnd = random.Random(25)
    img = gradient('#0A1433', '#1B3FD1').convert('RGBA')
    for x, y, r, c in ((180, 140, 120, '#2E5BFF'), (1020, 120, 140, '#FF6B2C'), (900, 360, 160, '#2E5BFF'),
                       (300, 380, 120, '#FFB020')):
        glow(img, (x * S, y * S), r * S, c, 70, 50)
    d = ImageDraw.Draw(img)
    stars(d, rnd, 160, ymax=0.9)
    cx, base_y = 600 * S, 470 * S
    # mti: tabaka tatu
    layers = [(170, 300, '#0E6B47'), (140, 220, '#12895A'), (105, 145, '#18A56C')]
    for half, top, col in layers:
        d.polygon([(cx, top * S - 60 * S), (cx - half * S, top * S + 120 * S), (cx + half * S, top * S + 120 * S)],
                  fill=hexrgb(col))
    d.rectangle([cx - 22 * S, 420 * S, cx + 22 * S, 470 * S], fill=hexrgb('#5A3A22'))
    # taa za mti
    rnd2 = random.Random(7)
    for half, top, _ in layers:
        y = top * S + 70 * S
        for i in range(9):
            t = (i + 0.5) / 9
            x = cx - half * S * 0.82 + t * half * S * 1.64
            yy = y + math.sin(t * math.pi) * 22 * S
            col = rnd2.choice(['#FFD166', '#FF6B2C', '#FFFFFF', '#7FD1FF'])
            glow(img, (x, yy), 10 * S, col, 160, 5)
            d.ellipse([x - 5 * S, yy - 5 * S, x + 5 * S, yy + 5 * S], fill=hexrgb(col))
    # nyota ya juu
    glow(img, (cx, 172 * S), 46 * S, '#FFD166', 200, 18)
    d.polygon(star_shape(cx, 172 * S, 34 * S, 14 * S), fill=hexrgb('#FFD166'))
    # zawadi
    for x, w, h, c, rib in ((cx - 190 * S, 78, 60, '#FF6B2C', '#FFD166'), (cx + 120 * S, 90, 70, '#2E5BFF', '#FFFFFF'),
                            (cx + 220 * S, 60, 46, '#E23B5A', '#FFD166')):
        top = base_y - h * S
        d.rounded_rectangle([x, top, x + w * S, base_y], 6 * S, fill=hexrgb(c))
        d.rectangle([x + w * S / 2 - 6 * S, top, x + w * S / 2 + 6 * S, base_y], fill=hexrgb(rib))
        d.rectangle([x, top + 14 * S, x + w * S, top + 24 * S], fill=hexrgb(rib))
    # kilima cha theluji: ukingo mweupe juu ya ardhi ya bluu nzito (inaungana na rangi ya maandishi chini)
    d.ellipse([-200 * S, 446 * S, 1400 * S, 640 * S], fill=hexrgb('#DCE6FF'))
    d.ellipse([-200 * S, 458 * S, 1400 * S, 660 * S], fill=hexrgb('#0B1530'))
    for _ in range(120):
        x, y, r = rnd.uniform(0, W * S), rnd.uniform(0, 440 * S), rnd.uniform(1.5, 4) * S
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, rnd.randint(120, 230)))
    fade_bottom(img, '#0B1530', 0.93)
    save(img, 'christmas')


# ── Mwaka Mpya ────────────────────────────────────────────────────────

def new_year():
    rnd = random.Random(1)
    img = gradient('#0D0626', '#3B1E8A').convert('RGBA')
    d = ImageDraw.Draw(img)
    stars(d, rnd, 140, ymax=0.8)
    for cx, cy, r, col in ((330, 170, 120, '#FFB020'), (640, 120, 150, '#FF5FA2'), (930, 190, 120, '#5FE0FF'),
                           (480, 300, 80, '#FFFFFF'), (820, 320, 70, '#FFD166')):
        glow(img, (cx * S, cy * S), r * S * 0.9, col, 90, 30)
        for i in range(36):
            a = math.radians(i * 10 + rnd.uniform(-3, 3))
            r1, r2 = r * 0.25 * S, r * rnd.uniform(0.8, 1.05) * S
            x1, y1 = cx * S + r1 * math.cos(a), cy * S + r1 * math.sin(a)
            x2, y2 = cx * S + r2 * math.cos(a), cy * S + r2 * math.sin(a)
            d.line([(x1, y1), (x2, y2)], fill=hexrgb(col) + (220,), width=3 * S)
            d.ellipse([x2 - 4 * S, y2 - 4 * S, x2 + 4 * S, y2 + 4 * S], fill=hexrgb(col))
    # mji
    x = 0
    rnd3 = random.Random(9)
    while x < W * S:
        w = rnd3.randint(40, 110) * S
        h = rnd3.randint(60, 190) * S
        d.rectangle([x, H * S - h, x + w, H * S], fill=hexrgb('#140A35'))
        for wy in range(int(H * S - h + 14 * S), int(H * S - 10 * S), 22 * S):
            for wx in range(int(x + 10 * S), int(x + w - 10 * S), 18 * S):
                if rnd3.random() < 0.45:
                    d.rectangle([wx, wy, wx + 7 * S, wy + 10 * S], fill=hexrgb('#FFD166') + (200,))
        x += w + rnd3.randint(4, 16) * S
    fade_bottom(img, '#14082E', 0.8)
    save(img, 'new-year')


# ── Eid / Maulid ──────────────────────────────────────────────────────

def muslim():
    rnd = random.Random(3)
    img = gradient('#04211E', '#0B5D4F').convert('RGBA')
    d = ImageDraw.Draw(img)
    stars(d, rnd, 150, color='#FFF3C4', ymax=0.75)
    # mwezi mwandamo: duara la mwezi ukiondoa duara lililosogezwa
    glow(img, (790 * S, 150 * S), 110 * S, '#E9B949', 110, 40)
    moon = Image.new('L', img.size, 0)
    ImageDraw.Draw(moon).ellipse([720 * S, 70 * S, 880 * S, 230 * S], fill=255)
    ImageDraw.Draw(moon).ellipse([762 * S, 50 * S, 922 * S, 210 * S], fill=0)
    img.paste(Image.new('RGBA', img.size, hexrgb('#F4D27A') + (255,)), (0, 0), moon)
    d = ImageDraw.Draw(img)
    d.polygon(star_shape(930 * S, 120 * S, 22 * S, 9 * S), fill=hexrgb('#F4D27A'))
    # taa za kuning'inia
    for x, l, sc in ((180, 120, 1.0), (300, 70, 0.8), (1040, 100, 0.9), (420, 150, 0.7)):
        d.line([(x * S, 0), (x * S, l * S)], fill=hexrgb('#E9B949'), width=2 * S)
        top = l * S
        w, h = 34 * S * sc, 56 * S * sc
        glow(img, (x * S, top + h * 0.6), 40 * S * sc, '#FFB547', 150, 14)
        d.polygon([(x * S - w * 0.35, top), (x * S + w * 0.35, top), (x * S + w / 2, top + h * 0.25),
                   (x * S + w * 0.4, top + h), (x * S - w * 0.4, top + h), (x * S - w / 2, top + h * 0.25)],
                  fill=hexrgb('#E9B949'))
        d.rectangle([x * S - w * 0.22, top + h * 0.3, x * S + w * 0.22, top + h * 0.85], fill=hexrgb('#FFE7A3'))
    # msikiti
    sil = hexrgb('#052A25')
    d.rectangle([380 * S, 400 * S, 820 * S, H * S], fill=sil)
    d.ellipse([500 * S, 300 * S, 700 * S, 500 * S], fill=sil)
    d.polygon([(600 * S, 262 * S), (590 * S, 302 * S), (610 * S, 302 * S)], fill=sil)
    for mx, mh in ((420, 240), (780, 240), (300, 300), (900, 300)):
        d.rectangle([mx * S - 12 * S, mh * S, mx * S + 12 * S, H * S], fill=sil)
        d.polygon([(mx * S, mh * S - 40 * S), (mx * S - 16 * S, mh * S), (mx * S + 16 * S, mh * S)], fill=sil)
    for dx in (430, 770):
        d.ellipse([dx * S - 50 * S, 360 * S, dx * S + 50 * S, 460 * S], fill=sil)
    d.rectangle([0, 470 * S, W * S, H * S], fill=sil)
    fade_bottom(img, '#062A26', 0.86)
    save(img, 'muslim')


# ── Pasaka ────────────────────────────────────────────────────────────

def easter():
    img = gradient('#2A1240', '#F28C38').convert('RGBA')
    d = ImageDraw.Draw(img)
    glow(img, (600 * S, 400 * S), 260 * S, '#FFD08A', 170, 60)
    for i in range(18):
        a = math.radians(180 + i * 10)
        d.line([(600 * S, 400 * S), (600 * S + 900 * S * math.cos(a), 400 * S + 900 * S * math.sin(a))],
               fill=(255, 235, 200, 18), width=10 * S)
    d.ellipse([480 * S, 280 * S, 720 * S, 520 * S], fill=hexrgb('#FFE3A8'))
    d.ellipse([-300 * S, 400 * S, 700 * S, 760 * S], fill=hexrgb('#5B2A6E'))
    d.ellipse([500 * S, 380 * S, 1500 * S, 780 * S], fill=hexrgb('#4A2160'))
    rnd = random.Random(4)
    for _ in range(26):
        x, y = rnd.uniform(40, 1160) * S, rnd.uniform(440, 510) * S
        d.line([(x, y), (x, y + 30 * S)], fill=hexrgb('#7FB069'), width=3 * S)
        for k in range(5):
            a = math.radians(k * 72 - 90)
            px, py = x + 8 * S * math.cos(a), y + 8 * S * math.sin(a)
            d.ellipse([px - 6 * S, py - 6 * S, px + 6 * S, py + 6 * S], fill=hexrgb(rnd.choice(['#FFFFFF', '#FFE08A', '#FFC2D9'])))
        d.ellipse([x - 4 * S, y - 4 * S, x + 4 * S, y + 4 * S], fill=hexrgb('#F28C38'))
    fade_bottom(img, '#2A1240', 0.9)
    save(img, 'easter')


# ── Sikukuu za kitaifa: Kilimanjaro + bendera ─────────────────────────

def national():
    rnd = random.Random(61)
    img = gradient('#0A1433', '#1B3FD1').convert('RGBA')
    d = ImageDraw.Draw(img)
    stars(d, rnd, 90, ymax=0.5)
    glow(img, (260 * S, 120 * S), 140 * S, '#FCD116', 60, 50)
    # Kilimanjaro
    d.polygon([(120 * S, H * S), (520 * S, 250 * S), (640 * S, 232 * S), (760 * S, 260 * S), (1120 * S, H * S)],
              fill=hexrgb('#16224F'))
    d.polygon([(470 * S, 290 * S), (520 * S, 250 * S), (640 * S, 232 * S), (760 * S, 260 * S), (810 * S, 296 * S),
               (760 * S, 284 * S), (700 * S, 300 * S), (640 * S, 280 * S), (580 * S, 302 * S), (520 * S, 286 * S)],
              fill=hexrgb('#F1F5FF'))
    d.polygon([(0, H * S), (0, 420 * S), (300 * S, 380 * S), (600 * S, 440 * S), (900 * S, 390 * S), (W * S, 430 * S),
               (W * S, H * S)], fill=hexrgb('#0F1A40'))
    # bendera inayopepea
    fx, fy, fw, fh = 820 * S, 80 * S, 260 * S, 170 * S
    flag = Image.new('RGBA', (fw, fh))
    px = flag.load()
    norm = math.hypot(fw, fh)
    black, yellow = fh * 0.17, fh * 0.065
    for yy in range(fh):
        for xx in range(fw):
            dist = (fh * xx + fw * yy - fw * fh) / norm     # umbali kutoka mstari wa kona ya chini kushoto -> juu kulia
            if abs(dist) < black:
                px[xx, yy] = (0, 0, 0, 255)
            elif abs(dist) < black + yellow:
                px[xx, yy] = hexrgb('#FCD116') + (255,)
            elif dist < 0:
                px[xx, yy] = hexrgb('#1EB53A') + (255,)
            else:
                px[xx, yy] = hexrgb('#00A3DD') + (255,)
    waved = Image.new('RGBA', (fw, fh + 40 * S), (0, 0, 0, 0))
    for x in range(fw):
        off = int(math.sin(x / fw * math.pi * 2) * 14 * S + 20 * S)
        waved.paste(flag.crop((x, 0, x + 1, fh)), (x, off))
    img.alpha_composite(waved, (fx, fy))
    d.rectangle([fx - 8 * S, fy, fx, 470 * S], fill=hexrgb('#C9D3EA'))
    for _ in range(70):
        x, y = rnd.uniform(0, W * S), rnd.uniform(0, 330 * S)
        c = rnd.choice(['#1EB53A', '#FCD116', '#00A3DD', '#FFFFFF'])
        d.rectangle([x, y, x + 6 * S, y + 3 * S], fill=hexrgb(c) + (200,))
    fade_bottom(img, '#0B1530', 0.86)
    save(img, 'national')


# ── Nane Nane ─────────────────────────────────────────────────────────

def nane_nane():
    img = gradient('#10301A', '#5BAF3E').convert('RGBA')
    d = ImageDraw.Draw(img)
    glow(img, (850 * S, 150 * S), 160 * S, '#F2B233', 170, 50)
    d.ellipse([780 * S, 80 * S, 920 * S, 220 * S], fill=hexrgb('#FFD36B'))
    for i, (y, col) in enumerate(((330, '#2F7D32'), (380, '#3E9440'), (430, '#256B2B'), (480, '#1B5520'))):
        pts = [(0, H * S)] + [(x * S, (y + 18 * math.sin(x / 140 + i)) * S) for x in range(0, W + 20, 20)] + [(W * S, H * S)]
        d.polygon(pts, fill=hexrgb(col))
    rnd = random.Random(8)
    for k in range(14):
        x = (90 + k * 80 + rnd.uniform(-20, 20)) * S
        base = 520 * S
        top = (300 + rnd.uniform(-30, 30)) * S
        d.line([(x, base), (x, top)], fill=hexrgb('#E8C14F'), width=4 * S)
        for j in range(7):
            yy = top + j * 16 * S
            d.ellipse([x - 12 * S, yy, x - 1 * S, yy + 14 * S], fill=hexrgb('#F2C94C'))
            d.ellipse([x + 1 * S, yy + 6 * S, x + 12 * S, yy + 20 * S], fill=hexrgb('#F2C94C'))
    fade_bottom(img, '#10301A', 0.88)
    save(img, 'nane-nane')


if __name__ == '__main__':
    for fn in (christmas, new_year, muslim, easter, national, nane_nane):
        fn()
        print('ok', fn.__name__)
