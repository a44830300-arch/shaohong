# 단기예보 강수확률(shrt_fetch.py 결과) → 제주도만 나오는 세로 영상 (하루 = 영상 1개, 1시간 간격)
# 디자인: 피그마 "분실물" 파일 「날씨지도 11/29 (일)」(241:2) 모양 — 하늘 사진 배경 · 흰 제목 · 흰 표 카드 · 흰 테두리 섬 지도
# 사용: python shrt_make.py 자료폴더 출력폴더 [간격시간=1]  → 출력폴더/1_제주_비올확률_MMDD.mp4 …
import io, json, math, os, subprocess, sys, urllib.request
from datetime import datetime
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import imageio_ffmpeg

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = sys.argv[1]; OUT = sys.argv[2]; STEP = int(sys.argv[3]) if len(sys.argv) > 3 else 1
z = np.load(os.path.join(SRC, 'POP.npz')); DATA, LAT, LON = z['data'], z['lat'], z['lon']
META = json.load(open(os.path.join(SRC, 'meta.json'), encoding='utf-8'))
TIMES = [datetime.strptime(t, '%Y-%m-%d %H:%M') for t in META['times_kst']]
ISSUED = datetime.strptime(META['issued_kst'], '%Y-%m-%d %H:%M')

W, H = 1080, 1350
FB = 'C:/Windows/Fonts/msyhbd.ttc'; FR = 'C:/Windows/Fonts/msyh.ttc'
_fc = {}
def f(p, s):
    if (p, s) not in _fc: _fc[(p, s)] = ImageFont.truetype(p, s)
    return _fc[(p, s)]
WD = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']
INK = (31, 41, 56); GREY = (115, 128, 148); RED = (229, 71, 77); CARD = (245, 246, 249)
REG = [  # 이름, 설명, 색(피그마 색점·이름표 색)
    ('济州市', '城区 · 北部', (94, 212, 161)),
    ('汉拿山', '山区 · 海拔高', (140, 184, 153)),
    ('西归浦市', '南部 · 海边', (143, 168, 255)),
]
# 비 올 확률 4단계 (색은 지도·표·범례 같음)
LVC = [None, (172, 211, 245), (66, 151, 222), (0, 92, 205)]
WORD = ['几乎不下雨', '可能飘点雨', '有可能下雨', '很可能下雨']
def level(p): return 0 if p < 20 else 1 if p < 40 else 2 if p < 70 else 3

# ── 배경 지도 (기상청 날씨누리 지도 조각, z11) → 섬 모양만 씀 ──
Z, TX0, TY0, NTX, NTY = 11, 1741, 820, 6, 4
CROP = (130, 250, 1390, 1000)
U = 'https://www.weather.go.kr/wgis-geos/kma/gwc/service/wmts?layer=kma%3Akorea_dark&style={s}&tilematrixset=EPSG%3A900913&Service=WMTS&Request=GetTile&Version=1.0.0&Format=image%2Fpng&TileMatrix=EPSG%3A900913%3A{z}&TileCol={x}&TileRow={y}'
def basemap(style):
    p = os.path.join(SRC, f'base_{style or "line"}.png')
    if os.path.exists(p): return Image.open(p).convert('RGB')
    im = Image.new('RGBA', (256 * NTX, 256 * NTY))
    for i in range(NTX):
        for j in range(NTY):
            d = urllib.request.urlopen(urllib.request.Request(U.format(s=style, z=Z, x=TX0 + i, y=TY0 + j), headers={'User-Agent': 'Mozilla/5.0'}), timeout=60).read()
            im.paste(Image.open(io.BytesIO(d)).convert('RGBA'), (i * 256, j * 256))
    bg = Image.new('RGBA', im.size, (255, 255, 255, 255)); bg.alpha_composite(im)
    bg = bg.convert('RGB'); bg.save(p); return bg

MAPTOP, MAPBOT = 760, 1262
SC = (MAPBOT - MAPTOP) / (CROP[3] - CROP[1])
MW, MH = int((CROP[2] - CROP[0]) * SC), MAPBOT - MAPTOP
MX, MY = (W - MW) // 2, MAPTOP

big = np.asarray(basemap('basic_style').crop(CROP), float)
landbig = (np.abs(big - [211, 214, 207]).sum(-1) < 60).astype(np.uint8) * 255
landbig = Image.fromarray(landbig).filter(ImageFilter.MaxFilter(3))  # 해안선 검은 줄까지 섬으로
landbig = landbig.filter(ImageFilter.GaussianBlur(7)).point(lambda v: 255 if v > 110 else 0)  # 해안선 매끈하게, 작은 바위섬 지움
landbig = landbig.filter(ImageFilter.GaussianBlur(1.5))
mask = landbig.resize((MW, MH), Image.LANCZOS)
LAND = np.asarray(mask, float) / 255
ring = mask.filter(ImageFilter.MaxFilter(9))
RING = np.clip(np.asarray(ring, float) / 255 - LAND, 0, 1)  # 섬 바깥쪽 흰 테두리만
SHADOW = np.asarray(ring.filter(ImageFilter.GaussianBlur(10)), float) / 255

# 출력 지도 픽셀 → 위경도 → 자료 칸 위치(아핀 맞춤)
N = 256 * 2 ** Z
px, py = np.meshgrid(np.arange(MW), np.arange(MH))
gx = TX0 * 256 + CROP[0] + px / SC; gy = TY0 * 256 + CROP[1] + py / SC
plon = gx / N * 360 - 180; plat = np.degrees(np.arctan(np.sinh(np.pi * (1 - 2 * gy / N))))
jj, ii = np.meshgrid(np.arange(LAT.shape[1]), np.arange(LAT.shape[0]))
A = np.c_[LON.ravel(), LAT.ravel(), np.ones(LAT.size)]
ci = np.linalg.lstsq(A, ii.ravel(), rcond=None)[0]; cj = np.linalg.lstsq(A, jj.ravel(), rcond=None)[0]
fi = np.clip(ci[0] * plon + ci[1] * plat + ci[2], 0, LAT.shape[0] - 1.001)
fj = np.clip(cj[0] * plon + cj[1] * plat + cj[2], 0, LAT.shape[1] - 1.001)
i0, j0 = fi.astype(int), fj.astype(int); di, dj = fi - i0, fj - j0
def sample(g):
    g = np.nan_to_num(g)
    return g[i0, j0] * (1 - di) * (1 - dj) + g[i0 + 1, j0] * di * (1 - dj) + g[i0, j0 + 1] * (1 - di) * dj + g[i0 + 1, j0 + 1] * di * dj
def to_xy(lat, lon):
    gx = (lon + 180) / 360 * N; gy = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * N
    return MX + (gx - TX0 * 256 - CROP[0]) * SC, MY + (gy - TY0 * 256 - CROP[1]) * SC

# ── 지역(제주시·한라산·서귀포시)별 날짜별 최고 확률 ──
def region_of(lat, lon):
    if math.hypot((lat - 33.3617) * 111, (lon - 126.5292) * 93) < 9: return 1
    line = [(126.15, 33.29), (126.53, 33.36), (126.91, 33.48)]
    for (x0, y0), (x1, y1) in zip(line, line[1:]):
        if x0 <= lon <= x1 or (lon < line[0][0] and x0 == line[0][0]) or (lon > line[-1][0] and x1 == line[-1][0]):
            yb = y0 + (y1 - y0) * (lon - x0) / (x1 - x0); return 0 if lat > yb else 2
    return 0
REGG = np.full(LAT.shape, -1)
for a in range(LAT.shape[0]):
    for b in range(LAT.shape[1]):
        x, y = to_xy(LAT[a, b], LON[a, b]); x, y = int(x - MX), int(y - MY)
        if 0 <= x < MW and 0 <= y < MH and LAND[y, x] > 0.5: REGG[a, b] = region_of(LAT[a, b], LON[a, b])
# ── 하루 = 한 페이지(영상 1개). 표 = 지역 × 시간대 최고 확률 ──
BLOCKS = [('凌晨', 0, 6), ('上午', 6, 12), ('下午', 12, 18), ('晚上', 18, 24)]
ALLD = sorted({t.date() for t in TIMES})
def table_for(day):
    tb = [[None] * len(BLOCKS) for _ in REG]
    for k, t in enumerate(TIMES):
        if t.date() != day: continue
        b = t.hour // 6
        for r in range(len(REG)):
            sel = DATA[k][REGG == r]
            if sel.size:
                v = int(np.nanmax(sel)); tb[r][b] = v if tb[r][b] is None else max(tb[r][b], v)
    return tb

# ── 고정 화면 (사진 + 제목 + 표 카드) ──
photo = Image.open(os.path.join(HERE, '디자인', '배경_하늘.png')).convert('RGB').resize((W, H))
DROP = Image.open(os.path.join(HERE, '디자인', '물방울.png')).convert('RGBA').resize((22, 22), Image.LANCZOS)

def shadow_text(im, xy, s, fn, fill, blur=6, alpha=90):
    sh = Image.new('RGBA', im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(sh)
    d.text((xy[0], xy[1] + 3), s, font=fn, fill=(20, 30, 60, alpha)); sh = sh.filter(ImageFilter.GaussianBlur(blur))
    im.alpha_composite(sh); ImageDraw.Draw(im).text(xy, s, font=fn, fill=fill)

CX0, CY0, CX1 = 40, 212, 1040
COL0, COLW, ROWH, HEADH = CX0 + 28 + 190, 188.5, 118, 96
CY1 = CY0 + 22 + HEADH + ROWH * len(REG) + 16

def card(day, page, tb, cur):
    im = photo.convert('RGBA')
    T = f(FB, 92); t = '济州每日降水'; w = ImageDraw.Draw(im).textlength(t, font=T)
    shadow_text(im, ((W - w) / 2, 22), t, T, (255, 255, 255))
    s1 = f'{day.month}月{day.day}日 {WD[day.weekday()]}' + ('（今天）' if day == ISSUED.date() else '')
    s2 = '韩国气象厅预报 · 降水概率'
    a1, a2 = f(FB, 40), f(FR, 24); dr = ImageDraw.Draw(im)
    w1, w2 = dr.textlength(s1, font=a1), dr.textlength(s2, font=a2); x = (W - w1 - 16 - w2) / 2
    shadow_text(im, (x, 138), s1, a1, (255, 255, 255)); shadow_text(im, (x + w1 + 16, 154), s2, a2, (255, 255, 255))
    pg = f'{page[0]}/{page[1]}'; fn = f(FB, 26); pw = dr.textlength(pg, font=fn)
    lay = Image.new('RGBA', im.size, (0, 0, 0, 0)); ImageDraw.Draw(lay).rounded_rectangle((W - 48 - pw - 28, 30, W - 48, 72), 21, fill=(31, 41, 56, 150))
    im.alpha_composite(lay); ImageDraw.Draw(im).text((W - 48 - pw - 14, 33), pg, font=fn, fill=(255, 255, 255))
    sh = Image.new('RGBA', im.size, (0, 0, 0, 0)); ImageDraw.Draw(sh).rounded_rectangle((CX0, CY0 + 8, CX1, CY1 + 8), 36, fill=(20, 30, 60, 70))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(16)))
    lay = Image.new('RGBA', im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.rounded_rectangle((CX0, CY0, CX1, CY1), 36, fill=CARD + (245,))
    if cur is not None:
        x0 = COL0 + cur * COLW
        d.rounded_rectangle((x0 + 8, CY0 + 12, x0 + COLW - 8, CY1 - 12), 22, fill=(224, 234, 252, 255))
    im.alpha_composite(lay); d = ImageDraw.Draw(im)
    for j, (nm, h0, h1) in enumerate(BLOCKS):
        cx = COL0 + j * COLW + COLW / 2
        fn = f(FB, 30); d.text((cx - d.textlength(nm, font=fn) / 2, CY0 + 22), nm, font=fn, fill=INK)
        s = f'{h0}-{h1}点'; fn = f(FR, 20); d.text((cx - d.textlength(s, font=fn) / 2, CY0 + 62), s, font=fn, fill=GREY)
    for r, (name, desc, col) in enumerate(REG):
        y = CY0 + 22 + HEADH + r * ROWH
        d.rounded_rectangle((CX0 + 28, y - 1, CX1 - 28, y + 1), 1, fill=(226, 230, 236))
        d.ellipse((CX0 + 28, y + 36, CX0 + 46, y + 54), fill=col)
        d.text((CX0 + 56, y + 24), name, font=f(FB, 32), fill=INK)
        d.text((CX0 + 28, y + 70), desc, font=f(FR, 18), fill=GREY)
        for j in range(len(BLOCKS)):
            v = tb[r][j]; cx = COL0 + j * COLW + COLW / 2
            if v is None:
                fn = f(FB, 38); s = '--'; d.text((cx - d.textlength(s, font=fn) / 2, y + 14), s, font=fn, fill=(190, 196, 206))
                fn = f(FR, 20); s = '暂无预报'; d.text((cx - d.textlength(s, font=fn) / 2, y + 70), s, font=fn, fill=(170, 178, 190)); continue
            lv = level(v); s = f'{v}%'; fn = f(FB, 38); w = d.textlength(s, font=fn)
            c = [GREY, (84, 160, 230), (46, 112, 219), (0, 80, 200)][lv]
            im.alpha_composite(DROP, (int(cx - (w + 28) / 2), int(y + 32)))
            d.text((cx - (w + 28) / 2 + 28, y + 14), s, font=fn, fill=c)
            s = WORD[lv]; fn = f(FB if lv else FR, 20); d.text((cx - d.textlength(s, font=fn) / 2, y + 70), s, font=fn, fill=c if lv else GREY)
    return im

def comp(base, rgb, a):
    a = a[..., None]; return base * (1 - a) + rgb * a

def frame(cardimg, v, t, kidx, nkey):
    im = cardimg.copy()
    reg = np.asarray(im.crop((MX, MY, MX + MW, MY + MH)).convert('RGB'), float)
    reg = comp(reg, np.array([20, 30, 60.]), SHADOW * 0.25)
    reg = comp(reg, np.array([255, 255, 255.]), RING)            # 흰 테두리
    rgb = np.broadcast_to(np.array([255, 255, 255.]), v.shape + (3,)).copy(); al = np.full(v.shape, 0.45)
    for lv, (lo, hi) in enumerate([(20, 40), (40, 70), (70, 101)], 1):
        m = (v >= lo) & (v < hi); rgb[m] = LVC[lv]; al[m] = 0.9
    rgb = np.asarray(Image.fromarray(rgb.astype(np.uint8)).filter(ImageFilter.GaussianBlur(6)), float)
    al = np.asarray(Image.fromarray((al * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(6)), float) / 255
    reg = comp(reg, rgb, al * LAND)
    im.paste(Image.fromarray(reg.clip(0, 255).astype(np.uint8)), (MX, MY))
    d = ImageDraw.Draw(im)
    def pill(lat, lon, s, col, dy=0):
        x, y = to_xy(lat, lon); fn = f(FB, 34); w = d.textlength(s, font=fn)
        d.rounded_rectangle((x - w / 2 - 16, y + dy, x + w / 2 + 16, y + dy + 54), 18, fill=col)
        d.text((x - w / 2, y + dy + 3), s, font=fn, fill=INK)
    pill(33.47, 126.50, '济州市', REG[0][2])
    pill(33.36, 126.60, '汉拿山', REG[1][2], -27)
    pill(33.27, 126.56, '西归浦市', REG[2][2], -54)
    s = f'{t.month}月{t.day}日 {WD[t.weekday()]}  {t:%H}:00'; fn = f(FB, 40); w = d.textlength(s, font=fn)
    bx, by = 48, MAPTOP - 50
    lay = Image.new('RGBA', im.size, (0, 0, 0, 0)); ImageDraw.Draw(lay).rounded_rectangle((bx, by, bx + w + 44, by + 66), 33, fill=(31, 41, 56, 215))
    im.alpha_composite(lay); d = ImageDraw.Draw(im); d.text((bx + 22, by + 7), s, font=fn, fill=(255, 255, 255))
    ly = H - 74; x = 48
    shadow_text(im, (x, ly - 4), '降水概率', f(FB, 22), (255, 255, 255), 4, 140); d = ImageDraw.Draw(im); x += 112
    for lv, name in [(0, '≤20%'), (1, '20-40%'), (2, '40-70%'), (3, '≥70%')]:
        col = (255, 255, 255) if lv == 0 else LVC[lv]
        d.rounded_rectangle((x, ly, x + 26, ly + 26), 7, fill=col, outline=(255, 255, 255), width=2)
        fn = f(FB, 22); shadow_text(im, (x + 34, ly - 4), name, fn, (255, 255, 255), 4, 140); d = ImageDraw.Draw(im)
        x += 34 + d.textlength(name, font=fn) + 30
    py = H - 30
    lay = Image.new('RGBA', im.size, (0, 0, 0, 0)); dl = ImageDraw.Draw(lay)
    dl.rounded_rectangle((48, py, W - 48, py + 10), 5, fill=(255, 255, 255, 90))
    dl.rounded_rectangle((48, py, 48 + int((W - 96) * (kidx + 1) / nkey), py + 10), 5, fill=(255, 255, 255, 255))
    im.alpha_composite(lay)
    return im.convert('RGB')

os.makedirs(OUT, exist_ok=True)
ff = imageio_ffmpeg.get_ffmpeg_exe()
ease = lambda t: t * t * (3 - 2 * t)
PAGES = [dd for dd in ALLD if any(t.date() == dd and t.hour % STEP == 0 for t in TIMES)]
ONLY = os.environ.get('ONLY_PAGE')  # 한 페이지만 만들 때 (예: 2)
for pi, day in enumerate(PAGES, 1):
    if ONLY and int(ONLY) != pi: continue
    keys = [k for k, t in enumerate(TIMES) if t.date() == day and t.hour % STEP == 0]
    tb = table_for(day)
    cards = {b: card(day, (pi, len(PAGES)), tb, b) for b in range(len(BLOCKS))}
    fields = [sample(DATA[k]) for k in keys]
    mp4 = os.path.join(OUT, f'{pi}_제주_비올확률_{day:%m%d}.mp4')
    if os.environ.get('PREVIEW'):
        m = len(keys) // 2; t = TIMES[keys[m]]
        frame(cards[t.hour // 6], fields[m], t, m, len(keys)).save(mp4.replace('.mp4', '_미리보기.png')); continue
    p = subprocess.Popen([ff, '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', '30', '-i', '-',
                          '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', '-preset', 'fast', '-movflags', '+faststart', mp4], stdin=subprocess.PIPE)
    n = 0
    for k, v in enumerate(fields):
        t = TIMES[keys[k]]; fr = frame(cards[t.hour // 6], v, t, k, len(keys))
        for _ in range(4): p.stdin.write(fr.tobytes()); n += 1
        if k + 1 < len(fields):
            t2 = TIMES[keys[k + 1]]
            for s in range(1, 9):
                a = ease(s / 9); tt = t if a < 0.5 else t2
                p.stdin.write(frame(cards[tt.hour // 6], v * (1 - a) + fields[k + 1] * a, tt, k if a < 0.5 else k + 1, len(keys)).tobytes()); n += 1
        else:
            for _ in range(41): p.stdin.write(fr.tobytes()); n += 1
    p.stdin.close(); p.wait()
    print(f'{pi}/{len(PAGES)}', day, len(keys), '시간', n, 'frames ->', mp4, flush=True)
    print('   표:', [(REG[r][0], tb[r]) for r in range(len(REG))], flush=True)
