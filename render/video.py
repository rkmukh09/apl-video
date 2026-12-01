"""Render the padel-court-dimensions video in one format, no voiceover.
Usage: FMT=reel python3 video.py [page keys to re-render]
One encoded file per page, joined with the concat demuxer, plus a silent audio track.

Motion (Raj, Nov 30):
  hook          empty lawn; the court gets built: dig out, pour the pad, lay the turf, steel rises, glass goes in;
                then the court size counts up (width first, then length) and a ball bounces around
  pad           36' then 69' count up
  total         6' clearance outline draws itself, fills in, 6' labels count up
  setback       clearance fades away, property line draws top to bottom, then the setback line
  orientation   sun travels east to west; compass swings round to north-south
  lights        dusk falls, lights switch on one by one, then a short rally
  permits       clipboard appears and items tick off one by one
  ending        robot drops in, tries to dig, the shovel bends, it shrugs; then the punchline
  end card      logo
  always        slow push-in, drifting clouds, a few birds
"""
import os, sys, re, subprocess, numpy as np, cv2
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'styles'))
import pages_fmt as pf

FPS = 30
FMT = pf.FMT
W, H, SC, C = pf.W, pf.H, pf.SC, pf.C
OUT = f'/home/claude/video/out/{FMT}'
os.makedirs(OUT, exist_ok=True)

ORDER = [('01_hook', 6.5), ('03_pad', 4.0), ('04_total', 5.0), ('06_setback', 4.5), ('07_orientation', 4.0),
         ('09_lights', 5.0), ('10_cta_permits', 4.0), ('12_ai', 5.5), ('end', 1.5)]               # 40 s
# when the title and caption come in on each page (seconds into the page)
TEXT_T = {'01_hook': (0.1, 3.8), '12_ai': (0.1, 4.0), 'end': (99, 99)}

# ---------- capture ----------
def capture(fn, rec=False):
    got = {}
    def fake_page(a, title, big, small=None, extra=None, top=0):
        got.update(a=a, title=title, big=big, small=small, extra=extra, top=top)
    real = pf.page; pf.page = fake_page
    try: fn()
    finally: pf.page = real
    base = pf.finish(got['a']).astype(np.float32)
    ext = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    pf.LBL_N[0] = 0; pf.LBL_REC = [] if rec else None
    if got['extra']: got['extra'](ext, ImageDraw.Draw(ext, 'RGBA'))
    labels = pf.LBL_REC; pf.LBL_REC = None
    def part(p):                                     # title and captions drawn separately, in the full layout
        im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); pf.TEXT_PART = p
        pf.textblock(ImageDraw.Draw(im, 'RGBA'), got['title'], got['big'], got['small'], got['top']); pf.TEXT_PART = None
        return np.array(im).astype(np.float32) / 255
    ta = part('title'); cap = part('cap')
    return dict(a=got['a'], base=base, ext=np.array(ext).astype(np.float32) / 255, title=ta, cap=cap, labels=labels)

def ease(x): x = min(max(x, 0.0), 1.0); return x * x * (3 - 2 * x)
def back(x):
    x = min(max(x, 0.0), 1.0); c = 1.7; return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2
def mix(a, b, k): return a if k <= 0 else b if k >= 1 else a * (1 - k) + b * k

def over(dst, layer, alpha, dy=0):
    if alpha <= 0: return dst
    L = layer; s = int(round(dy))
    if s > 0: L = np.zeros_like(layer); L[s:] = layer[:-s]
    elif s < 0: L = np.zeros_like(layer); L[:s] = layer[-s:]
    a = L[..., 3:4] * alpha
    return dst * (1 - a) + L[..., :3] * 255 * a

def poly_mask(pts, blur=2):
    m = np.zeros((H, W), np.float32); cv2.fillPoly(m, [np.int32(np.array(pts) * 4)], 1.0, cv2.LINE_AA, shift=2)
    return cv2.GaussianBlur(m, (0, 0), blur)[..., None]

def path_mask(pts, frac, width):
    pts = np.float32(pts); seg = np.linalg.norm(np.diff(pts, axis=0), axis=1); want = seg.sum() * frac
    out = [pts[0]]; acc = 0
    for p0, p1, Ls in zip(pts[:-1], pts[1:], seg):
        if acc + Ls >= want: out.append(p0 + (p1 - p0) * ((want - acc) / max(Ls, 1e-6))); break
        out.append(p1); acc += Ls
    m = np.zeros((H, W), np.float32)
    if frac > 0: cv2.polylines(m, [np.int32(np.array(out) * 4)], False, 1.0, int(width), cv2.LINE_AA, shift=2)
    return cv2.GaussianBlur(m, (0, 0), 3)[..., None]

def plan_rect(w, l, y0, y1):
    """Screen polygon of the plan rectangle of width w between y0 (far) and y1 (near)."""
    return pf.P([(-w / 2, y0), (w / 2, y0), (w / 2, y1), (-w / 2, y1)])

WATERMARK = None
if FMT == 'wide':
    _x0, _y0, _x1, _y1 = C['safe']; _h = 90
    _lg = pf.LOGO.resize((int(pf.LOGO.width * _h / pf.LOGO.height), _h), Image.LANCZOS)
    _wm = Image.new('RGBA', (W, H), (0, 0, 0, 0)); _wm.alpha_composite(_lg, (int(_x1 - _lg.width), int(_y1 - _lg.height)))
    WATERMARK = np.array(_wm).astype(np.float32) / 255
TOTAL = sum(d for _, d in ORDER)
CX, CY = W / 2, H * 0.58
def push(img, T):
    s = 1.0 + 0.03 * T / TOTAL
    M = np.float32([[s, 0, CX * (1 - s)], [0, s, CY * (1 - s)]])
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

def rotate_patch(layer, cx, cy, rad, deg):
    x0, y0 = int(cx - rad), int(cy - rad); x1, y1 = int(cx + rad), int(cy + rad)
    out = layer.copy(); patch = layer[y0:y1, x0:x1]
    M = cv2.getRotationMatrix2D((cx - x0, cy - y0), deg, 1.0)
    out[y0:y1, x0:x1] = cv2.warpAffine(patch, M, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0, 0))
    return out

def rgba(img): return np.array(img).astype(np.float32) / 255

# ---------- counting labels ----------
def counted(s, e):
    m = re.match(r"(\d+)'(\d+)\"", s)
    if m:
        v = int(m.group(1)) * 12 + int(m.group(2)); n = int(round(v * e)); return f"{n // 12}'{n % 12}\""
    m = re.match(r"(\d+)'", s)
    return f"{int(round(int(m.group(1)) * e))}'" if m else s

def label_layer(recs, prog):
    """prog: list of (alpha, count progress) per recorded label."""
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im, 'RGBA'); any_ = False
    for (s, xy), (al, e) in zip(recs, prog):
        if al <= 0: continue
        any_ = True; pf.stxt(d, counted(s, max(e, 0.0)), xy, pf.LBLF())
        if al < 1: pass
    return rgba(im) if any_ else None

# ---------- ambient ----------
CLOUD_PX_S = 14 * SC
TAPER = np.clip(np.minimum(np.arange(W), W - 1 - np.arange(W)) / (140 * SC), 0, 1).astype(np.float32)[None, :, None]
def drift(img, D, mask, T):
    s = int(round(CLOUD_PX_S * T)) % W
    return img if s == 0 else img + mask * (np.roll(D * TAPER, s, axis=1) - D)

FLOCKS = [(0.5, 12.0, 0.30, 1, 4), (13.0, 22.5, 0.20, -1, 3), (30.5, 38.5, 0.36, 1, 5)]
def birds(img, T):
    hz = C['hz']; rng = np.random.default_rng(3)
    for t0, t1, fy, d, n in FLOCKS:
        offs = rng.uniform(-1, 1, (n, 2)); ph = rng.uniform(0, 6.28, n)
        if not (t0 <= T <= t1): continue
        k = (T - t0) / (t1 - t0)
        x0 = -80 + k * (W + 160) if d > 0 else W + 80 - k * (W + 160)
        y0 = fy * hz - 30 * SC * np.sin(k * 3.1)
        for j in range(n):
            x = x0 - d * j * 46 * SC + offs[j, 0] * 20 * SC; y = y0 + offs[j, 1] * 26 * SC + (j % 2) * 18 * SC
            sz = 11 * SC * (0.8 + 0.2 * (j % 3)); flap = np.sin(T * 9 + ph[j]) * sz * 0.6
            pts = np.float32([(x - sz, y - flap), (x - sz * 0.45, y - flap * 0.2 - sz * 0.15), (x, y),
                              (x + sz * 0.45, y - flap * 0.2 - sz * 0.15), (x + sz, y - flap)])
            cv2.polylines(img, [np.int32(pts * 4)], False, (62, 44, 52), max(2, int(3 * SC)), cv2.LINE_AA, shift=2)
    return img

# ---------- ball ----------
def rally(t, seed, shots=6, dur=0.55):
    """Plan position and height of a ball in a simple rally, t seconds in."""
    rng = np.random.default_rng(seed); w, l = pf.COURT
    pts = [(rng.uniform(-w / 2 + 3, w / 2 - 3), (l / 2 - 4) * (1 if i % 2 else -1) * rng.uniform(0.55, 0.95)) for i in range(shots + 1)]
    i = int(t // dur)
    if i >= shots: return None
    u = (t - i * dur) / dur; (x0, y0), (x1, y1) = pts[i], pts[i + 1]
    # one bounce after the net: two arcs
    if u < 0.7: v = u / 0.7; h = 3 + 5 * 4 * v * (1 - v) - 3 * v
    else: v = (u - 0.7) / 0.3; h = 3.2 * 4 * v * (1 - v)
    return x0 + (x1 - x0) * u, y0 + (y1 - y0) * u, max(h, 0)

def draw_ball(img, b, alpha=1.0):
    if b is None or alpha <= 0: return img
    x, y, h = b; g = pf.P([(x, y)])[0]; t = pf.up(x, y, h); r = max(4, 0.45 * pf.ppf(x, y))
    o = img.copy()
    cv2.ellipse(o, (int(g[0]), int(g[1])), (int(r * 1.2), int(r * 0.5)), 0, 0, 360, (40, 40, 40), -1, cv2.LINE_AA)
    img = img * (1 - 0.35 * alpha) + o * 0.35 * alpha
    o = img.copy(); cv2.circle(o, (int(t[0]), int(t[1])), int(r), (222, 238, 80), -1, cv2.LINE_AA)
    cv2.circle(o, (int(t[0]), int(t[1])), int(r), (150, 160, 40), max(1, int(r / 4)), cv2.LINE_AA)
    return img * (1 - alpha) + o * alpha

# ---------- robot ----------
def robot_layer(x, y, s, lift=0.0, bend=0.0, dropped=False, look=0.0, shrug=0.0, drop=0.0, spark=0.0, bob=0.0):
    """lift: shovel raised (0..1); bend: blade bent (0..1); dropped: shovel lying on the ground;
    look: head turned down to the shovel (0..1); shrug: arms up (0..1); spark: impact flash (0..1)."""
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im, 'RGBA')
    G = (205, 210, 218, 255); D = (60, 64, 74, 255); OR = (240, 150, 90, 255); WOOD = (150, 104, 64, 255); STL = (150, 156, 168, 255)
    gy = y; y = y - drop
    d.ellipse((x - 40 * s, gy - 8 * s, x + 40 * s, gy + 8 * s), fill=(0, 0, 0, int(60 * max(0.2, 1 - drop / (300 * s)))))
    d.rounded_rectangle((x - 26 * s, y - 60 * s, x - 10 * s, y), radius=int(5 * s), fill=G, outline=D, width=3)
    d.rounded_rectangle((x + 10 * s, y - 60 * s, x + 26 * s, y), radius=int(5 * s), fill=G, outline=D, width=3)
    by = y + bob * 8 * s - shrug * 6 * s
    d.rounded_rectangle((x - 40 * s, by - 140 * s, x + 40 * s, by - 55 * s), radius=int(14 * s), fill=G, outline=D, width=3)
    d.rounded_rectangle((x - 18 * s, by - 118 * s, x + 18 * s, by - 92 * s), radius=int(5 * s), fill=OR, outline=D, width=2)
    hx = x + look * 10 * s - shrug * 6 * s; hy = by + look * 6 * s - shrug * 4 * s
    d.rounded_rectangle((hx - 34 * s, hy - 205 * s, hx + 34 * s, hy - 148 * s), radius=int(16 * s), fill=G, outline=D, width=3)
    d.line((hx, hy - 205 * s, hx, hy - 228 * s), fill=D, width=3)
    d.ellipse((hx - 7 * s, hy - 240 * s, hx + 7 * s, hy - 226 * s), fill=OR, outline=D, width=2)
    ey = hy - 179 * s + look * 6 * s
    for ex in (-14, 14): d.ellipse((hx + (ex - 7 + look * 4) * s, ey - 7 * s, hx + (ex + 7 + look * 4) * s, ey + 7 * s), fill=(40, 44, 54, 255))
    if shrug > 0.3 or look > 0.5: d.arc((hx - 12 * s, hy - 172 * s, hx + 12 * s, hy - 158 * s), 200, 340, fill=D, width=3)
    else: d.line((hx - 10 * s, hy - 164 * s, hx + 10 * s, hy - 164 * s), fill=D, width=3)
    # shovel and right arm
    sx = x + 70 * s; top = by - 150 * s - lift * 60 * s; bot = gy - 20 * s - lift * 60 * s
    if not dropped:
        kink = bend * 30 * s; mid = top + (bot - top) * 0.55
        d.line((sx, top, sx, mid), fill=WOOD, width=int(7 * s))
        d.line((sx, mid, sx + kink, bot - bend * 8 * s), fill=WOOD, width=int(7 * s))
        bx, bb = sx + kink, bot - bend * 8 * s
        d.polygon([(bx - 18 * s, bb - 4 * s), (bx + 18 * s, bb - 4 * s), (bx + 14 * s, bb + 26 * s), (bx, bb + 36 * s), (bx - 14 * s, bb + 26 * s)], fill=STL, outline=D)
        hand = (sx - 4 * s, top + 60 * s)
    else:
        lx = x + 70 * s
        d.line((lx, gy + 4 * s, lx + 70 * s, gy - 2 * s), fill=WOOD, width=int(7 * s)); d.line((lx + 70 * s, gy - 2 * s, lx + 96 * s, gy - 24 * s), fill=WOOD, width=int(7 * s))
        d.polygon([(lx + 92 * s, gy - 40 * s), (lx + 120 * s, gy - 22 * s), (lx + 108 * s, gy - 4 * s), (lx + 84 * s, gy - 14 * s)], fill=STL, outline=D)
        hand = (x + 62 * s, by - 86 * s)
    def arm(side, ax, ay): d.line((x + side * 40 * s, by - 120 * s, ax, ay), fill=D, width=int(7 * s))
    rx = hand[0] + (x + 80 * s - hand[0]) * shrug; ry = hand[1] + (by - 165 * s - hand[1]) * shrug
    arm(1, rx, ry)
    lx0, ly0 = x - 60 * s, by - 90 * s                                   # left arm stays at the side
    arm(-1, lx0 + (x - 80 * s - lx0) * shrug, ly0 + (by - 165 * s - ly0) * shrug)
    if shrug > 0.4:
        for side in (-1, 1):
            cx_ = x + side * 80 * s; d.ellipse((cx_ - 9 * s, by - 174 * s, cx_ + 9 * s, by - 156 * s), fill=G, outline=D, width=2)
    if spark > 0:                                                   # impact: short white lines at the blade tip
        tx, ty = sx + bend * 30 * s, gy + 14 * s
        for ang in (-150, -115, -65, -30):
            a = np.radians(ang); r0, r1 = 14 * s, (14 + 26 * spark) * s
            d.line((tx + np.cos(a) * r0, ty + np.sin(a) * r0, tx + np.cos(a) * r1, ty + np.sin(a) * r1), fill=(255, 255, 255, int(255 * (1 - spark * 0.6))), width=max(2, int(3 * s)))
    if shrug > 0.6:
        f = pf.F(int(40 * s)); d.text((hx + 56 * s, hy - 250 * s), "?", font=f, fill=(255, 255, 255, int(255 * min(1, (shrug - 0.6) / 0.3))), anchor='mm', stroke_width=3, stroke_fill=(15, 15, 15, 255))
    return rgba(im)

# ---------- build all layers and page timelines ----------
def build():
    L = {k: capture(pf.PAGES[k], rec=k in ('01_hook', '03_pad', '04_total')) for k, _ in ORDER if k != 'end'}
    plain = L['03_pad']['base']
    fin = lambda a: pf.finish(a).astype(np.float32)
    # build sequence states for the hook
    lawn = fin(pf.scene())
    pit_a = pf.scene(); pit_poly = pf.R(*(np.array(pf.PAD) + 2))
    pit_a = pf.fillR(pit_a, pit_poly, (122, 88, 62), 1.0); pit_a = pf.fillR(pit_a, pf.R(*(np.array(pf.PAD) - 1)), (104, 74, 52), 1.0)
    pit = fin(pit_a)
    padonly = fin(pf.fillR(pit_a, pf.R(*pf.PAD), (214, 204, 188), 1.0))
    turf = fin(pf.court(pit_a))
    steel = []
    pf.NOGLASS = True
    for k in (0.12, 0.3, 0.5, 0.7, 0.88, 1.0):
        pf.UPSCALE = k; steel.append(fin(pf.walls(pf.court(pit_a))))
    pf.UPSCALE = 1.0; pf.NOGLASS = False
    glass = fin(pf.walls(pf.court(pit_a)))
    hookL = L['01_hook']
    # lights and checklist states
    pf.LIT = []; night_off = capture(pf.pg_lights)['base']
    lit_states = []
    for order in ([0], [0, 2], [0, 2, 1], [0, 2, 1, 3]):
        pf.LIT = order; lit_states.append(capture(pf.pg_lights)['base'])
    pf.LIT = None
    ticks = []
    for n in range(4):
        pf.TICKS = n; ticks.append(capture(pf.pg_cta1)['ext'])
    pf.TICKS = 3
    # ending: scene without the static robot
    end_base = L['12_ai']['base']
    rx, ry = pf.P([(-2, 14)])[0]; rs = {'reel': 1.5, 'feed': 1.2, 'square': 0.95, 'wide': 1.2}[FMT]
    # moving sun for the orientation tip
    pf.NOSUN = True; nosun = capture(pf.pg_orient)['base']; pf.NOSUN = False
    sunD = L['07_orientation']['base'] - nosun
    # ambient
    pf.NOCLOUD = True; nc_day = capture(pf.PAGES['03_pad']); nc_night = capture(pf.pg_lights); pf.NOCLOUD = False
    pf.SKYONLY = True; sky = pf.scene(); pf.SKYONLY = False
    mask = cv2.GaussianBlur((np.abs(nc_day['a'] - sky).max(axis=2) < 1.0).astype(np.float32), (0, 0), 1.5)[..., None]
    amb = dict(mask=mask, day=plain - nc_day['base'], night=L['09_lights']['base'] - nc_night['base'])
    # geometry
    acc = np.float32(pf.R(*pf.ACC)); acc = np.vstack([acc, acc[:1]])
    xl = pf.ACC[0] / 2 + 17; prop = pf.P([(xl, -pf.ACC[1] / 2), (xl, pf.ACC[1] / 2)])
    r = 60 * SC
    comp = {'wide': (C['safe'][0] + 640 + 110, H * 0.5), 'reel': (C['safe'][0] + r + 20, 1080),
            'square': (C['safe'][0] + r + 60, 560)}.get(FMT)
    if comp is None: cb = pf.P([(0, pf.COURT[1] / 2 + 4.5)])[0][1]; comp = (C['cx'], cb + r + 40 * SC)
    pw, pl = pf.PAD
    logo_h = int(H * 0.22) if FMT == 'reel' else int(H * 0.34) if FMT == 'wide' else int(C['hz'] * 0.58)   # feed/square: fits the sky above the court
    lg = pf.LOGO.resize((int(pf.LOGO.width * logo_h / pf.LOGO.height), logo_h), Image.LANCZOS)
    lx = (C['safe'][0] + 350) if FMT == 'wide' else C['cx']                     # logo sits in the sky / text column, clear of the robot
    ly = (H * 0.45) if FMT == 'wide' else (C['safe'][1] + (40 * SC if FMT == 'reel' else 10) + lg.height / 2)
    logo = Image.new('RGBA', (W, H), (0, 0, 0, 0)); logo.alpha_composite(lg, (int(lx - lg.width / 2), int(ly - lg.height / 2)))
    logo = rgba(logo)

    def labels(k, t0, gap, dur=0.7, t=0.0):
        recs = L[k]['labels']
        return label_layer(recs, [(ease((t - (t0 + i * gap)) / 0.25), ease((t - (t0 + i * gap)) / dur)) for i in range(len(recs))])

    def hook(t, prev):
        k = ease((t - 0.5) / 0.7)                                          # dig out
        cy = 0; img = lawn
        if k > 0:
            ctr = pit_poly.mean(0); m = poly_mask(ctr + (pit_poly - ctr) * k); img = img * (1 - m) + pit * m
        p = ease((t - 1.2) / 0.7)                                          # pour the pad, far end first
        if p > 0: m = poly_mask(plan_rect(pw, pl, -pl / 2, -pl / 2 + pl * p)); img = img * (1 - m) + padonly * m
        q = ease((t - 1.9) / 0.4)                                          # lay the turf
        if q > 0: m = poly_mask(plan_rect(pw, pl, -pl / 2, -pl / 2 + pl * q)); img = img * (1 - m) + turf * m
        s = (t - 2.3) / 1.0                                                # steel rises
        if s > 0:
            pos = min(s, 1.0) * (len(steel) - 1); i = int(pos); f = pos - i
            st = steel[i] if i >= len(steel) - 1 else mix(steel[i], steel[i + 1], f)
            img = mix(img, st, ease(s / 0.15))
        g = ease((t - 3.3) / 0.4)                                          # glass goes in
        if g > 0: img = mix(img, glass, g)
        img = mix(img, hookL['base'], ease((t - 3.7) / 0.2))
        lay = labels('01_hook', 4.1, 0.45, 0.6, t=t)
        b = rally(t - 4.2, 11) if t > 4.2 else None
        return img, ([(lay, 1.0, 0)] if lay is not None else []), [(b, ease((t - 4.2) / 0.2) * (1 - ease((t - 6.1) / 0.3)))]
    def pad(t, prev):
        lay = labels('03_pad', 0.5, 0.4, t=t)
        return mix(prev, L['03_pad']['base'], ease(t / 0.6)), ([(lay, 1.0, 0)] if lay is not None else []), []
    def total(t, prev):
        img = mix(prev, plain, ease(t / 0.3))
        m = path_mask(acc, ease((t - 0.3) / 1.2), 46 * SC)
        img = img * (1 - m) + L['04_total']['base'] * m
        img = mix(img, L['04_total']['base'], ease((t - 1.5) / 0.4))
        lay = labels('04_total', 1.6, 0.0, 0.6, t=t)
        return img, ([(lay, 1.0, 0)] if lay is not None else []), []
    def setback(t, prev):
        img = mix(prev, plain, ease(t / 0.5))
        m = path_mask(prop, ease((t - 0.5) / 0.8), 40 * SC)
        img = img * (1 - m) + L['06_setback']['base'] * m
        img = mix(img, L['06_setback']['base'], ease((t - 1.3) / 0.2))
        return img, [(L['06_setback']['ext'], ease((t - 1.3) / 0.4), 0)], []
    def orient(t, prev):
        img = mix(prev, nosun, ease(t / 0.4))
        u = ease((t - 0.2) / 3.6); dx = (0.32 - 0.64 * u) * W; dy = (-0.10 * np.sin(u * np.pi) + 0.05) * C['hz']
        M = np.float32([[1, 0, dx], [0, 1, dy]]); sd = cv2.warpAffine(sunD, M, (W, H), borderValue=(0, 0, 0))
        img = img + amb['mask'] * sd * ease(t / 0.4)
        deg = -95 * (1 - back((t - 0.4) / 1.1))
        e = rotate_patch(L['07_orientation']['ext'], comp[0], comp[1], r + 60 * SC, deg) if abs(deg) > 0.3 else L['07_orientation']['ext']
        return img, [(e, ease((t - 0.4) / 0.3), 0)], []
    def lights(t, prev):
        img = mix(prev, night_off, ease(t / 0.9))
        for n, st in enumerate(lit_states):
            img = mix(img, st, ease((t - (1.1 + 0.35 * n)) / 0.15))
        b = rally(t - 2.6, 5, shots=4, dur=0.6) if t > 2.6 else None
        return img, [(L['09_lights']['ext'], ease((t - 2.6) / 0.4), 0)], [(b, 1.0)]
    def permits(t, prev):
        img = mix(prev, L['10_cta_permits']['base'], ease(t / 0.7))
        n = 0 if t < 1.2 else 1 if t < 1.6 else 2 if t < 2.0 else 3
        return img, [(ticks[n], ease((t - 0.4) / 0.4), (1 - ease((t - 0.4) / 0.4)) * 30)], []
    def ending(t, prev):
        # title and robot first; then two tries with the shovel, it bends, the robot looks at it, drops it, shrugs
        img = mix(prev, end_base_norobot, ease(t / 0.6))
        drop = (1 - back((t - 0.3) / 0.6)) * 300 * rs
        def stroke(t0):                                     # raise, then stab down; returns lift, hit flash
            if t < t0: return 0.0, 0.0
            u = t - t0
            if u < 0.35: return ease(u / 0.35), 0.0
            if u < 0.47: return 1 - ease((u - 0.35) / 0.12), 0.0
            return 0.0, max(0.0, 1 - (u - 0.47) / 0.3)
        l1, s1 = stroke(1.1) if t < 1.9 else (0.0, 0.0)
        l2, s2 = stroke(1.9)
        lift = l1 if t < 1.9 else l2; spark = max(s1, s2)
        bob = 1.0 if (1.57 < t < 1.75 or 2.37 < t < 2.55) else 0.0
        bend = ease((t - 2.37) / 0.2)
        look = ease((t - 2.7) / 0.25) * (1 - ease((t - 3.3) / 0.2))
        dropped = t > 3.3
        shrug = ease((t - 3.4) / 0.4)
        rob = robot_layer(rx, ry, rs, lift=lift, bend=bend, dropped=dropped, look=look, shrug=shrug, drop=drop, spark=spark, bob=bob)
        return img, [(rob, ease((t - 0.3) / 0.15), 0)], []
    def endcard(t, prev):
        img = prev * (1 - 0.6 * ease(t / 0.5))
        return img, [(logo, ease((t - 0.2) / 0.5), (1 - ease((t - 0.2) / 0.5)) * 20)], []
    pf_robot = pf.robot; pf.robot = lambda *a, **k: None
    end_base_norobot = capture(pf.pg_ai_end)['base']; pf.robot = pf_robot
    fns = dict(zip([k for k, _ in ORDER], [hook, pad, total, setback, orient, lights, permits, ending, endcard]))
    L['end'] = dict(title=np.zeros((H, W, 4), np.float32), cap=np.zeros((H, W, 4), np.float32), base=None)
    return L, fns, amb

def encode(path, frames_iter):
    tmp = path[:-4] + '.part.mp4'
    p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
                          '-i', '-', '-c:v', 'libx264', '-crf', '18', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', tmp], stdin=subprocess.PIPE)
    for fr in frames_iter: p.stdin.write(fr.tobytes())
    p.stdin.close()
    if p.wait() == 0: os.replace(tmp, path)
    else: raise SystemExit(f'ffmpeg failed on {path}')

def cloud_D(amb, k, t):
    if k == '09_lights': return mix(amb['day'], amb['night'], ease(t / 0.9))
    if k == '10_cta_permits': return mix(amb['night'], amb['day'], ease(t / 0.7))
    return amb['day']

def scene_at(L, fns, amb, k, t, prev, T):
    img, exts, balls = fns[k](t, prev)
    if k != 'end':
        img = drift(img, cloud_D(amb, k, t), amb['mask'], T)
        if k != '09_lights': img = birds(img, T)
        for b, a in balls: img = draw_ball(img, b, a)
    return img, exts

def compose(L, fns, amb, k, t, prev, T, last, D):
    img, exts = scene_at(L, fns, amb, k, t, prev, T)
    out_a = 1.0 if last or k == 'end' else ease((D - t) / 0.3)
    if k == '12_ai': out_a = 1.0                     # ending text stays under the end card
    for layer, a, dy in exts:
        if k == 'end': continue
        img = over(img, layer, a * out_a, dy)
    img = push(img, T)
    if k == 'end':
        fo = 1 - ease(t / 0.4)                        # ending text fades as the logo comes in
        img = over(img, L['12_ai']['title'], fo); img = over(img, L['12_ai']['cap'], fo)
        for layer, a, dy in exts: img = over(img, layer, a, dy)
        return np.clip(img, 0, 255).astype(np.uint8)
    if WATERMARK is not None: img = over(img, WATERMARK, 0.85)
    t1, t2 = TEXT_T.get(k, (0.1, 0.5))
    ta = ease((t - t1) / 0.4); img = over(img, L[k]['title'], ta * out_a, dy=(1 - ta) * 24)
    ca = ease((t - t2) / 0.4); img = over(img, L[k]['cap'], ca * out_a, dy=(1 - ca) * 24)
    return np.clip(img, 0, 255).astype(np.uint8)

def main(only=None):
    L, fns, amb = build()
    T0 = 0.0; prev = L['01_hook']['base']; files = []
    for i, (k, D) in enumerate(ORDER):
        path = f'{OUT}/{i+1:02d}_{k}.mp4'; files.append(path)
        last = i == len(ORDER) - 1
        if k == 'end':
            # the end card sits on the last frame of the ending, as composed (robot and text included)
            # the end card sits on the ending's last scene (robot included, text handled below)
            img, exts = scene_at(L, fns, amb, '12_ai', ORDER[i - 1][1], prev_end, T0)
            for layer, a, dy in exts: img = over(img, layer, a, dy)
            prev = img
        if not only or k in only or k == 'end':
            def frames(k=k, D=D, T0=T0, prev=prev, last=last):
                for f in range(int(round(D * FPS))):
                    yield compose(L, fns, amb, k, f / FPS, prev, T0 + f / FPS, last, D)
            encode(path, frames()); print('done', path, flush=True)
        if k == '12_ai': prev_end = prev
        if k != 'end': prev = fns[k](D, prev)[0]
        T0 += D
    lst = f'{OUT}/list.txt'
    open(lst, 'w').write(''.join(f"file '{os.path.basename(f)}'\n" for f in files))
    joined = f'{OUT}/joined.mp4'
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', joined], check=True)
    final = f'/home/claude/video/padel-court-dimensions_{FMT}.mp4'
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', joined, '-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo',
                    '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-shortest', '-movflags', '+faststart', final], check=True)
    print('final', final)

if __name__ == '__main__':
    main(sys.argv[1:] or None)
