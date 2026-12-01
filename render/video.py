"""Render the padel-court-dimensions video in one format, no voiceover.
Usage: FMT=reel python3 video.py
Each page = one encoded scene file; scenes joined with the concat demuxer.
Motion: slow continuous push-in on the scene, each page's scene changes (pad, clearance, night, etc.)
dissolve in from the previous page, then labels/extras fade in, then title rises in, then captions.
Outgoing labels and text fade out at the end of each page.
"""
import os, sys, subprocess, numpy as np, cv2
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'styles'))
import pages_fmt as pf

FPS = 30
FMT = pf.FMT
W, H = pf.W, pf.H
OUT = f'/home/claude/video/out/{FMT}'
os.makedirs(OUT, exist_ok=True)

# page order and on-screen hold times (seconds, set for reading speed; total stays under 60 s)
ORDER = [('01_hook', 3.0), ('02_court', 3.5), ('03_pad', 4.0), ('04_total', 4.5),
         ('055_tips', 2.0), ('06_setback', 4.0), ('07_orientation', 3.5), ('09_lights', 4.0),
         ('10_cta_permits', 4.5), ('11_cta_help', 4.0), ('12_ai', 3.0)]   # 40 s for Instagram; steel page dropped (Raj, Nov 30)

def capture(fn):
    """Run a page function, but split it into layers instead of flattening."""
    got = {}
    def fake_page(a, title, big, small=None, extra=None, top=0):
        got.update(a=a, title=title, big=big, small=small, extra=extra, top=top)
        return None
    real = pf.page; pf.page = fake_page
    try: fn()
    finally: pf.page = real
    base = pf.finish(got['a']).astype(np.float32)
    ext = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    if got['extra']: got['extra'](ext, ImageDraw.Draw(ext, 'RGBA'))
    full = Image.new('RGBA', (W, H), (0, 0, 0, 0)); pf.textblock(ImageDraw.Draw(full, 'RGBA'), got['title'], got['big'], got['small'], got['top'])
    tonly = Image.new('RGBA', (W, H), (0, 0, 0, 0)); pf.textblock(ImageDraw.Draw(tonly, 'RGBA'), got['title'], None, None, got['top'])
    fa = np.array(full).astype(np.float32) / 255; ta = np.array(tonly).astype(np.float32) / 255
    cap = fa.copy(); cap[..., 3] *= (ta[..., 3] < 0.02)          # caption layer = full text minus title
    return dict(base=base, ext=np.array(ext).astype(np.float32) / 255, title=ta, cap=cap)

def ease(x): x = min(max(x, 0.0), 1.0); return x * x * (3 - 2 * x)

def over(dst, layer, alpha, dy=0):
    """Composite an RGBA float layer (0..1) onto an RGB float image (0..255) with extra alpha and vertical offset."""
    if alpha <= 0: return dst
    L = layer
    s = int(round(dy))
    if s > 0:
        L = np.zeros_like(layer); L[s:] = layer[:-s]
    a = L[..., 3:4] * alpha
    return dst * (1 - a) + L[..., :3] * 255 * a

TOTAL = sum(d for _, d in ORDER)
CX, CY = W / 2, H * 0.58
def push(img, T):
    s = 1.0 + 0.03 * T / TOTAL                          # slow push-in across the whole video
    M = np.float32([[s, 0, CX * (1 - s)], [0, s, CY * (1 - s)]])
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

def encode(path, frames_iter):
    tmp = path[:-4] + '.part.mp4'
    p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
                          '-i', '-', '-c:v', 'libx264', '-crf', '18', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', tmp], stdin=subprocess.PIPE)
    for fr in frames_iter: p.stdin.write(fr.tobytes())
    p.stdin.close()
    if p.wait() == 0: os.replace(tmp, path)
    else: raise SystemExit(f'ffmpeg failed on {path}')

def main(only=None):
    layers = {k: capture(pf.PAGES[k]) for k, _ in ORDER}
    T0 = 0.0; prev = None; files = []
    for i, (k, D) in enumerate(ORDER):
        L = layers[k]; nxt_exists = i < len(ORDER) - 1
        path = f'{OUT}/{i+1:02d}_{k}.mp4'; files.append(path)
        if only and k not in only: T0 += D; prev = L; continue
        def frames():
            n = int(round(D * FPS))
            for f in range(n):
                t = f / FPS; T = T0 + t
                kb = ease((t - 0.0) / 0.6) if prev is not None else 1.0       # scene change dissolves in
                img = L['base'] if kb >= 1 else prev['base'] * (1 - kb) + L['base'] * kb
                out_a = ease((D - t) / 0.3) if nxt_exists else 1.0           # fade out labels/text at the end
                img = over(img, L['ext'], ease((t - 0.5) / 0.4) * out_a)
                img = push(img, T)
                ta = ease((t - 0.1) / 0.4); img = over(img, L['title'], ta * out_a, dy=(1 - ta) * 24)
                ca = ease((t - 0.5) / 0.4); img = over(img, L['cap'], ca * out_a, dy=(1 - ca) * 24)
                yield np.clip(img, 0, 255).astype(np.uint8)
        encode(path, frames()); print('done', path, flush=True)
        T0 += D; prev = L
    lst = f'{OUT}/list.txt'
    open(lst, 'w').write(''.join(f"file '{os.path.basename(f)}'\n" for f in files))
    silent = f'{OUT}/joined.mp4'
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', silent], check=True)
    final = f'/home/claude/video/padel-court-dimensions_{FMT}.mp4'
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', silent, '-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo',
                    '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-shortest', '-movflags', '+faststart', final], check=True)
    print('final', final)

if __name__ == '__main__':
    main(sys.argv[1:] or None)
