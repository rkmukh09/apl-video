"""Render the padel-court-dimensions video in one format, no voiceover.
Usage: FMT=reel python3 video.py [page keys to re-render]
One encoded file per page, joined with the concat demuxer, plus a silent audio track.

Motion (Raj, Nov 30 draft with animations):
  whole video   slow push-in on the scene; titles rise in, captions follow; labels fade
  pad           pad dissolves in under the court, then 36' / 69' labels
  total         6' clearance outline draws itself around the pad, then fills in
  setback       clearance fades away, property line draws top to bottom, then the setback line
  orientation   compass swings round to north-south
  lights        dusk falls, then the four lights switch on one by one
  permits       clipboard appears and the items tick off one by one
  ending        robot drops in
"""
import os, sys, subprocess, numpy as np, cv2
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'styles'))
import pages_fmt as pf

FPS = 30
FMT = pf.FMT
W, H, SC, C = pf.W, pf.H, pf.SC, pf.C
OUT = f'/home/claude/video/out/{FMT}'
os.makedirs(OUT, exist_ok=True)

ORDER = [('01_hook', 5.0), ('03_pad', 4.5), ('04_total', 5.5), ('06_setback', 5.0), ('07_orientation', 4.0),
         ('09_lights', 5.5), ('10_cta_permits', 5.0), ('12_ai', 5.5)]          # 40 s

def capture(fn):
    got = {}
    def fake_page(a, title, big, small=None, extra=None, top=0):
        got.update(a=a, title=title, big=big, small=small, extra=extra, top=top)
    real = pf.page; pf.page = fake_page
    try: fn()
    finally: pf.page = real
    base = pf.finish(got['a']).astype(np.float32)
    ext = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    pf.LBL_N[0] = 0
    if got['extra']: got['extra'](ext, ImageDraw.Draw(ext, 'RGBA'))
    full = Image.new('RGBA', (W, H), (0, 0, 0, 0)); pf.textblock(ImageDraw.Draw(full, 'RGBA'), got['title'], got['big'], got['small'], got['top'])
    tonly = Image.new('RGBA', (W, H), (0, 0, 0, 0)); pf.textblock(ImageDraw.Draw(tonly, 'RGBA'), got['title'], None, None, got['top'])
    fa = np.array(full).astype(np.float32) / 255; ta = np.array(tonly).astype(np.float32) / 255
    cap = fa.copy(); cap[..., 3] *= (ta[..., 3] < 0.02)
    return dict(a=got['a'], base=base, ext=np.array(ext).astype(np.float32) / 255, title=ta, cap=cap)

def ease(x): x = min(max(x, 0.0), 1.0); return x * x * (3 - 2 * x)
def back(x):
    x = min(max(x, 0.0), 1.0); c = 1.7; return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2

def over(dst, layer, alpha, dy=0):
    if alpha <= 0: return dst
    L = layer; s = int(round(dy))
    if s > 0: L = np.zeros_like(layer); L[s:] = layer[:-s]
    elif s < 0: L = np.zeros_like(layer); L[:s] = layer[-s:]
    a = L[..., 3:4] * alpha
    return dst * (1 - a) + L[..., :3] * 255 * a

def mix(a, b, k): return a if k <= 0 else b if k >= 1 else a * (1 - k) + b * k

def path_mask(pts, frac, width):
    pts = np.float32(pts); seg = np.linalg.norm(np.diff(pts, axis=0), axis=1); tot = seg.sum(); want = tot * frac
    out = [pts[0]]; acc = 0
    for p0, p1, Ls in zip(pts[:-1], pts[1:], seg):
        if acc + Ls >= want: out.append(p0 + (p1 - p0) * ((want - acc) / max(Ls, 1e-6))); break
        out.append(p1); acc += Ls
    m = np.zeros((H, W), np.float32)
    if frac > 0: cv2.polylines(m, [np.int32(np.array(out) * 4)], False, 1.0, int(width), cv2.LINE_AA, shift=2)
    return cv2.GaussianBlur(m, (0, 0), 3)[..., None]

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


# ---------- ambient: drifting clouds and birds (Raj, Nov 30) ----------
CLOUD_PX_S = 14 * SC                       # cloud drift speed, px per second
def ambient_setup(L):
    pf.NOCLOUD = True
    nc_day = capture(pf.PAGES['03_pad']); nc_night = capture(pf.pg_lights)
    pf.SKYONLY = True; sky = pf.scene(); pf.SKYONLY = False
    pf.NOCLOUD = False
    m = (np.abs(nc_day['a'] - sky).max(axis=2) < 1.0).astype(np.float32)          # pixels where the sky shows
    m = cv2.GaussianBlur(m, (0, 0), 1.5)[..., None]
    return dict(mask=m, day=L['03_pad']['base'] - nc_day['base'], night=L['09_lights']['base'] - nc_night['base'])

TAPER = np.clip(np.minimum(np.arange(W), W - 1 - np.arange(W)) / (140 * SC), 0, 1).astype(np.float32)[None, :, None]   # clouds fade at the frame edges, so the wrap has no seam
def drift(img, D, mask, T):
    s = int(round(CLOUD_PX_S * T)) % W
    if s == 0: return img
    return img + mask * (np.roll(D * TAPER, s, axis=1) - D)

# flocks: (start s, end s, y as fraction of horizon, direction, count)
FLOCKS = [(0.5, 12.0, 0.30, 1, 4), (13.0, 23.5, 0.20, -1, 3), (30.5, 40.0, 0.36, 1, 5)]
def birds(img, T):
    hz = C['hz']; rng = np.random.default_rng(3)
    for i, (t0, t1, fy, d, n) in enumerate(FLOCKS):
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

def build():
    L = {k: capture(pf.PAGES[k]) for k, _ in ORDER}
    plain = L['03_pad']['base']
    lab = {}                                          # width label first, then length (Raj, Nov 30)
    for k in ('01_hook', '03_pad'):
        pf.LBL_ONLY = [0]; w_ = capture(pf.PAGES[k])['ext']; pf.LBL_ONLY = [1]; l_ = capture(pf.PAGES[k])['ext']; pf.LBL_ONLY = None
        lab[k] = (w_, l_)
    pf.LIT = []; night_off = capture(pf.pg_lights)['base']
    lit_states = []
    for order in ([0], [0, 2], [0, 2, 1], [0, 2, 1, 3]):
        pf.LIT = order; lit_states.append(capture(pf.pg_lights)['base'])
    pf.LIT = None
    ticks = []
    for n in range(4):
        pf.TICKS = n; ticks.append(capture(pf.pg_cta1)['ext'])
    pf.TICKS = 3
    acc = np.float32(pf.R(*pf.ACC)); acc = np.vstack([acc, acc[:1]])
    xl = pf.ACC[0] / 2 + 17; prop = pf.P([(xl, -pf.ACC[1] / 2), (xl, pf.ACC[1] / 2)])
    r = 60 * SC
    comp = {'wide': (C['safe'][0] + 640 + 110, H * 0.5), 'reel': (C['safe'][0] + r + 20, 1080),
            'square': (C['safe'][0] + r + 60, 560)}.get(FMT)
    if comp is None: cb = pf.P([(0, pf.COURT[1] / 2 + 4.5)])[0][1]; comp = (C['cx'], cb + r + 40 * SC)

    def hook(t, prev): return L['01_hook']['base'], [(lab['01_hook'][0], ease((t - 0.9) / 0.35), 0), (lab['01_hook'][1], ease((t - 1.3) / 0.35), 0)]
    def pad(t, prev):
        return mix(prev, L['03_pad']['base'], ease(t / 0.6)), [(lab['03_pad'][0], ease((t - 0.6) / 0.35), 0), (lab['03_pad'][1], ease((t - 1.0) / 0.35), 0)]
    def total(t, prev):
        img = mix(prev, plain, ease(t / 0.3))
        m = path_mask(acc, ease((t - 0.3) / 1.2), 46 * SC)
        img = img * (1 - m) + L['04_total']['base'] * m
        img = mix(img, L['04_total']['base'], ease((t - 1.5) / 0.4))
        return img, [(L['04_total']['ext'], ease((t - 1.6) / 0.4), 0)]
    def setback(t, prev):
        img = mix(prev, plain, ease(t / 0.5))
        m = path_mask(prop, ease((t - 0.5) / 0.8), 40 * SC)
        img = img * (1 - m) + L['06_setback']['base'] * m
        img = mix(img, L['06_setback']['base'], ease((t - 1.3) / 0.2))
        return img, [(L['06_setback']['ext'], ease((t - 1.3) / 0.4), 0)]
    def orient(t, prev):
        deg = -95 * (1 - back((t - 0.4) / 1.1))
        e = rotate_patch(L['07_orientation']['ext'], comp[0], comp[1], r + 60 * SC, deg) if abs(deg) > 0.3 else L['07_orientation']['ext']
        return mix(prev, L['07_orientation']['base'], ease(t / 0.5)), [(e, ease((t - 0.4) / 0.3), 0)]
    def lights(t, prev):
        img = mix(prev, night_off, ease(t / 0.9))
        for n, st in enumerate(lit_states):
            img = mix(img, st, ease((t - (1.1 + 0.35 * n)) / 0.15))
        return img, [(L['09_lights']['ext'], ease((t - 2.6) / 0.4), 0)]
    def permits(t, prev):
        img = mix(prev, L['10_cta_permits']['base'], ease(t / 0.7))
        n = 0 if t < 1.3 else 1 if t < 1.8 else 2 if t < 2.3 else 3
        return img, [(ticks[n], ease((t - 0.5) / 0.4), (1 - ease((t - 0.5) / 0.4)) * 30)]
    def ending(t, prev):
        img = mix(prev, L['12_ai']['base'], ease(t / 0.6))
        k = (t - 0.5) / 0.7
        return img, [(L['12_ai']['ext'], ease(k * 3), -(1 - back(k)) * 260 * SC)]
    fns = dict(zip([k for k, _ in ORDER], [hook, pad, total, setback, orient, lights, permits, ending]))
    return L, fns

def encode(path, frames_iter):
    tmp = path[:-4] + '.part.mp4'
    p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
                          '-i', '-', '-c:v', 'libx264', '-crf', '18', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', tmp], stdin=subprocess.PIPE)
    for fr in frames_iter: p.stdin.write(fr.tobytes())
    p.stdin.close()
    if p.wait() == 0: os.replace(tmp, path)
    else: raise SystemExit(f'ffmpeg failed on {path}')

def cloud_layer(k, t):
    A = AMB
    if k == '09_lights': return mix(A['day'], A['night'], ease(t / 0.9))
    if k == '10_cta_permits': return mix(A['night'], A['day'], ease(t / 0.7))
    return A['day']

def compose(L, fns, k, t, prev, T, last, D):
    img, exts = fns[k](t, prev)
    img = drift(img, cloud_layer(k, t), AMB['mask'], T)
    if k != '09_lights': img = birds(img, T)
    out_a = 1.0 if last else ease((D - t) / 0.3)
    for layer, a, dy in exts: img = over(img, layer, a * out_a, dy)
    img = push(img, T)
    ta = ease((t - 0.1) / 0.4); img = over(img, L[k]['title'], ta * out_a, dy=(1 - ta) * 24)
    ca = ease((t - 0.5) / 0.4); img = over(img, L[k]['cap'], ca * out_a, dy=(1 - ca) * 24)
    return np.clip(img, 0, 255).astype(np.uint8)

AMB = None
def main(only=None):
    global AMB
    L, fns = build(); AMB = ambient_setup(L)
    T0 = 0.0; prev = L[ORDER[0][0]]['base']; files = []
    for i, (k, D) in enumerate(ORDER):
        path = f'{OUT}/{i+1:02d}_{k}.mp4'; files.append(path)
        last = i == len(ORDER) - 1
        if not only or k in only:
            def frames(k=k, D=D, T0=T0, prev=prev, last=last):
                for f in range(int(round(D * FPS))):
                    yield compose(L, fns, k, f / FPS, prev, T0 + f / FPS, last, D)
            encode(path, frames()); print('done', path, flush=True)
        prev = fns[k](D, prev)[0]          # next page dissolves from this page's final scene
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
