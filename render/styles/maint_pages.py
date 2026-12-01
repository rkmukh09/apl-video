# Padel court maintenance video stills, illustrated style (same scene and text system as pages_fmt.py).
# Usage: FMT=reel|feed|square|wide python3 maint_pages.py [page ...]
# Facts: americanpadellabs.com/padel-court-maintenance and /padel-court-cleaning-machine (website repo, origin/main).
import os, math, numpy as np, cv2
os.environ.setdefault('TURF','blue')   # maintenance video turf: blue (Raj, Dec 1: new turf color per video)
from PIL import Image, ImageDraw
from pages_fmt import (C, W, H, FMT, COURT, PAD, TERRA, SC, scene, court, walls, page, lbl, stxt, LBLF, P, R, up,
                       dashed, F)
w, l = COURT; hw, hl = w/2, l/2
rs = np.random.default_rng(5)
LEAF = [(196, 110, 52), (214, 150, 60), (160, 84, 48), (228, 178, 88)]

def leaves(a, pts, size=1.0, seed=0):
    r = np.random.default_rng(seed)
    for (x, y) in pts:
        p = P([(x, y)])[0]; s = (7 + 5*r.random())*SC*size*1.6; ang = r.uniform(0, 180)
        cv2.ellipse(a, (int(p[0]), int(p[1])), (int(s*1.6), int(s*0.75)), ang, 0, 360, LEAF[r.integers(4)], -1, cv2.LINE_AA)
        cv2.line(a, (int(p[0]-s*1.4*math.cos(math.radians(ang))), int(p[1]-s*1.4*math.sin(math.radians(ang)))),
                 (int(p[0]+s*1.4*math.cos(math.radians(ang))), int(p[1]+s*1.4*math.sin(math.radians(ang)))), (110, 60, 36), 1, cv2.LINE_AA)

def felt(a, n=160, seed=3):
    r = np.random.default_rng(seed)
    for _ in range(n):
        p = P([(r.uniform(-hw+1, hw-1), r.uniform(-hl+1, hl-1))])[0]
        cv2.circle(a, (int(p[0]), int(p[1])), int(r.choice([2, 2, 3])*SC*1.5), (222, 230, 120), -1, cv2.LINE_AA)

def arrow(d, p0, p1, col=(255, 255, 255, 255), wd=5):
    d.line((p0[0], p0[1], p1[0], p1[1]), fill=col, width=wd)
    ang = math.atan2(p1[1]-p0[1], p1[0]-p0[0]); L = 18*SC+6
    for s in (-0.5, 0.5): d.line((p1[0], p1[1], p1[0]-L*math.cos(ang+s), p1[1]-L*math.sin(ang+s)), fill=col, width=wd)

def net(a):
    # net across the middle: posts at the side walls, mesh band 36.2" at the posts, 34.6" at center
    hp, hc = 36.2/12, 34.6/12; n = 24
    top = [up(-hw + w*k/n, 0, hp + (hc-hp)*(1-abs(2*k/n-1))) for k in range(n+1)]
    bot = [P([(-hw + w*k/n, 0)])[0] for k in range(n+1)]
    o = a.copy(); cv2.fillPoly(o, [np.int32(top + bot[::-1])], (40, 44, 52), cv2.LINE_AA); a[:] = a*0.3 + o*0.7
    cv2.polylines(a, [np.int32(np.array(top)*4)], False, (250, 248, 240), max(3, int(5*SC)), cv2.LINE_AA, shift=2)
    for x in (-hw, hw):
        b = P([(x, 0)])[0]; t = up(x, 0, hp); cv2.line(a, (int(b[0]), int(b[1])), (int(t[0]), int(t[1])), (46, 50, 58), max(4, int(7*SC)), cv2.LINE_AA)
    return top

def pg_hook():
    # key answer page (thumbnail)
    return page(walls(court(scene())), "How often does a padel court need maintenance?",
                "Every 3-4 months: turf deep clean and sand top-up", "Every 6 months if lightly used")

def pg_wear():
    a = court(scene())
    leaves(a, [(-hw+2+3*k, -hl+3+1.5*(k % 3)) for k in range(6)] + [(hw-3, 8), (hw-2, 12)], seed=2)
    felt(a)
    # sand drifted to the walls: pale bands along the back glass
    for y0 in (-hl, hl):
        s = 1 if y0 < 0 else -1
        a[:] = (lambda m: a*(1-m[..., None]*0.8) + np.array((226, 184, 104))*m[..., None]*0.8)(
            cv2.fillPoly(np.zeros((H, W), np.float32), [np.int32(P([(-hw, y0), (hw, y0), (hw, y0+s*3.5), (-hw, y0+s*3.5)]))], 1.0, cv2.LINE_AA))
    a = walls(a)
    def ex(img, d):
        lbl(d, "leaves and dust", tuple(P([(-hw+8, -hl-6)])[0]))
        lbl(d, "ball felt", tuple(P([(0, -SVY)])[0]))
        lbl(d, "sand pushed to the walls", tuple(P([(0, hl-1.7)])[0]))
    return page(a, "What wears a court down", None, None, ex)
SVY = 11

def pg_leaves():
    a = court(scene())
    # leaves blown toward the side wall, airflow dashes behind them
    leaves(a, [(hw-2-1.2*k, -18+5*k) for k in range(7)], 1.1, seed=4)
    for k in range(3):
        y = -12+9*k; dashed(a, P([(-hw+6, y), (hw-9, y+2)]), closed=False, col=(255, 248, 230), seg=16, th=3)
    a = walls(a)
    return page(a, "Tip 1", "Blow leaves off every 1-2 weeks", "Use a low setting. A strong blast moves the sand too.")

def bags(img, cx, cy, sc):
    d = ImageDraw.Draw(img, 'RGBA'); bw, bh = 92*sc, 54*sc
    rows = [(0, 3), (1, 2), (2, 1)]
    for r_, n in rows:
        for k in range(n):
            x = cx + (k - (n-1)/2)*bw*1.02; y = cy - r_*bh*0.92
            d.rounded_rectangle((x-bw/2, y-bh/2, x+bw/2, y+bh/2), radius=int(18*sc), fill=(232, 214, 178, 255), outline=(120, 96, 70, 255), width=3)
            d.line((x-bw*0.3, y, x+bw*0.3, y), fill=(160, 130, 96, 255), width=3)

def pg_sand():
    a = walls(court(scene()))
    def ex(img, d):
        g = P([(-hw-5.5, hl-6)])[0]
        sc = {'reel': 1.0, 'feed': 0.85, 'square': 0.7, 'wide': 0.9}[FMT]
        bags(img, g[0], g[1], sc)
        lbl(d, "50 lb bags", (g[0], g[1] + 70*sc))
    return page(a, "Tip 2", "Top up the sand every 3-4 months", "Usually 10-20 bags across the court", ex)

def pg_net():
    a = court(scene()); top = net(a); a = walls(a)
    def ex(img, d):
        c = top[len(top)//2]; lbl(d, '34.6"', (c[0], c[1] - 40*SC))
        p = top[-1]; lbl(d, '36.2"', (p[0] + 60*SC, p[1] - 10*SC))
    return page(a, "Tip 3", "Check the net height", '34.6" at center, 36.2" at the posts', ex)

def pg_drains():
    a = court(scene())
    a = a*np.array((0.62, 0.66, 0.74)) + np.array((20, 24, 34))   # overcast grade
    # drain channel along the pad edge, water arrows run to it
    e = P([(-PAD[0]/2, PAD[1]/2-0.6), (PAD[0]/2, PAD[1]/2-0.6)])
    cv2.line(a, tuple(map(int, e[0])), tuple(map(int, e[1])), (70, 76, 86), max(6, int(12*SC)), cv2.LINE_AA)
    for k in range(13):
        q = e[0] + (e[1]-e[0])*(k+0.5)/13; cv2.line(a, (int(q[0]), int(q[1]-5*SC)), (int(q[0]), int(q[1]+5*SC)), (150, 156, 166), 2, cv2.LINE_AA)
    a = walls(a)
    r = np.random.default_rng(9)
    for _ in range(int(260*W/1080)):   # rain
        x, y = r.uniform(0, W), r.uniform(0, H); L = r.uniform(18, 34)*SC
        cv2.line(a, (int(x), int(y)), (int(x-L*0.25), int(y+L)), (200, 210, 225), 1, cv2.LINE_AA)
    def ex(img, d):
        for x in (-8, 0, 8): arrow(d, P([(x, hl-10)])[0], P([(x, hl+0.8)])[0], (200, 232, 255, 255), 4)
        m = (e[0]+e[1])/2; lbl(d, "drain", (m[0], m[1] + 40*SC))
    return page(a, "Tip 4", "Clear the drains", "Before and after the rainy season", ex)

def machine(a, x, y, k=1.8):
    # generic battery court cleaner (no brand marks): body, handle, wheels, clean stripe behind it
    b = P([(x-1.6*k, y), (x+1.6*k, y), (x+1.6*k, y+2.2*k), (x-1.6*k, y+2.2*k)])
    body = [up(x-1.6*k, y, 0), up(x+1.6*k, y, 0), up(x+1.6*k, y, 2.2*k), up(x-1.6*k, y, 2.2*k)]
    cv2.fillPoly(a, [np.int32(b)], (36, 40, 48), cv2.LINE_AA)
    cv2.fillPoly(a, [np.int32(body)], (210, 60, 52), cv2.LINE_AA)
    cv2.polylines(a, [np.int32(body)], True, (40, 30, 30), 2, cv2.LINE_AA)
    h0 = up(x, y+2.2*k, 2.0*k); h1 = up(x, y+5.0*k, 3.6*k)
    cv2.line(a, (int(h0[0]), int(h0[1])), (int(h1[0]), int(h1[1])), (46, 50, 58), max(4, int(6*SC)), cv2.LINE_AA)
    g0 = up(x-1.2*k, y+5.0*k, 3.6*k); g1 = up(x+1.2*k, y+5.0*k, 3.6*k)
    cv2.line(a, (int(g0[0]), int(g0[1])), (int(g1[0]), int(g1[1])), (46, 50, 58), max(4, int(6*SC)), cv2.LINE_AA)
    for sx in (-1.7*k, 1.7*k):
        c = P([(x+sx, y+1.6*k)])[0]; cv2.circle(a, (int(c[0]), int(c[1])), int(14*SC*k)+3, (30, 30, 34), -1, cv2.LINE_AA)

def pg_machine():
    a = court(scene()); felt(a, 260, 6)
    # cleaned stripe behind the machine: felt gone, turf a touch brighter
    m = cv2.fillPoly(np.zeros((H, W), np.float32), [np.int32(P([(-3.2, -hl+0.3), (3.2, -hl+0.3), (3.2, 12), (-3.2, 12)]))], 1.0, cv2.LINE_AA)
    clean = np.clip(court(scene())*1.08, 0, 255)
    a = a*(1-m[..., None]) + clean*m[..., None]
    machine(a, 0, 12)
    a = walls(a)
    return page(a, "Between visits", "Deep clean it yourself in about 20 minutes", "We sell the Wema PadelPro, the same machine we use")

def robot_broom(img, x, y, s):
    d = ImageDraw.Draw(img, 'RGBA'); G = (205, 210, 218, 255); D = (60, 64, 74, 255)
    d.ellipse((x-40*s, y-8*s, x+40*s, y+8*s), fill=(0, 0, 0, 60))
    d.rounded_rectangle((x-26*s, y-60*s, x-10*s, y), radius=int(5*s), fill=G, outline=D, width=3)
    d.rounded_rectangle((x+10*s, y-60*s, x+26*s, y), radius=int(5*s), fill=G, outline=D, width=3)
    d.rounded_rectangle((x-40*s, y-140*s, x+40*s, y-55*s), radius=int(14*s), fill=G, outline=D, width=3)
    d.rounded_rectangle((x-18*s, y-118*s, x+18*s, y-92*s), radius=int(5*s), fill=(240, 150, 90, 255), outline=D, width=2)
    d.rounded_rectangle((x-34*s, y-205*s, x+34*s, y-148*s), radius=int(16*s), fill=G, outline=D, width=3)
    d.line((x, y-205*s, x, y-228*s), fill=D, width=3); d.ellipse((x-7*s, y-240*s, x+7*s, y-226*s), fill=(240, 150, 90, 255), outline=D, width=2)
    for e in (-14, 14): d.ellipse((x+(e-7)*s, y-186*s, x+(e+7)*s, y-172*s), fill=(40, 44, 54, 255))
    d.arc((x-12*s, y-172*s, x+12*s, y-158*s), 200, 340, fill=D, width=3)
    d.line((x+40*s, y-120*s, x+66*s, y-84*s), fill=D, width=int(7*s))
    d.line((x-40*s, y-120*s, x-60*s, y-90*s), fill=D, width=int(7*s))
    # push broom: handle, then a head lying flat on the turf
    d.line((x+64*s, y-96*s, x+118*s, y-6*s), fill=(150, 104, 64, 255), width=int(7*s))
    d.rounded_rectangle((x+84*s, y-10*s, x+152*s, y+4*s), radius=int(4*s), fill=(90, 70, 54, 255), outline=D, width=2)
    for k in range(9): d.line((x+(88+8*k)*s, y+4*s, x+(86+8*k)*s, y+14*s), fill=(210, 180, 120, 255), width=max(2, int(3*s)))

def pg_ai_end():
    a = court(scene()); leaves(a, [(-4+2*k, 10+1.5*(k % 2)) for k in range(5)], seed=8); a = walls(a)
    def ex(img, d):
        gx, gy = P([(-4, 14)])[0]
        robot_broom(img, int(gx), int(gy), {'reel': 1.5, 'feed': 1.2, 'square': 0.95, 'wide': 1.2}[FMT])
    return page(a, "AI can't sweep a court", "Book your first court check", "americanpadellabs.com", ex)

PAGES = {'01_hook': pg_hook, '02_wear': pg_wear, '03_leaves': pg_leaves, '04_sand': pg_sand, '05_net': pg_net,
         '06_drains': pg_drains, '07_machine': pg_machine, '08_ai': pg_ai_end}
if __name__ == '__main__':
    import sys
    out = f"/home/claude/video/maint{os.environ.get('VARIANT','_blue')}/{FMT}"; os.makedirs(out, exist_ok=True)
    for k, fn in PAGES.items():
        if len(sys.argv) > 1 and k not in sys.argv[1:]: continue
        fn().convert('RGB').save(f'{out}/{k}.jpg', quality=90)
