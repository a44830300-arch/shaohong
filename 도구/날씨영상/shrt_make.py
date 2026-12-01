# 단기예보 강수확률(shrt_fetch.py 결과) → 제주도만 나오는 세로 영상 (하루 = 영상 1개, 1시간 간격)
# 디자인: 피그마 "분실물" 파일 「날씨지도 11/29 (일)」(241:2) 모양 — 하늘 사진 배경 · 흰 제목 · 흰 표 카드 · 흰 테두리 섬 지도
# (2026-12-01 바꿈) 위 = 4일 날씨표(매일 날씨지도 「每日济州天气」 표 그대로: 아이콘·최저/최고·강수확률, 그 페이지 날짜 칸에 파란 테두리)
#                   아래 = 기상청 선 지도(실제 해안선 + 읍면 점선) 위에서 시간별 비 올 확률이 바뀜
# 4일 날씨표 자료 = .claude/skills/weather-calendar/kma_4days.sh 결과(자료폴더/days.json, 없으면 이 스크립트가 직접 받음)
# 사용: python shrt_make.py 자료폴더 출력폴더 [간격시간=1]  → 출력폴더/1_제주_비올확률_MMDD.mp4 …
import io, json, math, os, shutil, subprocess, sys, tempfile, urllib.request
from scipy import ndimage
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

# ── 4일 날씨표 자료 (제주시·한라산·서귀포시 × 오늘~3일 뒤) ──
DAYS_P = os.path.join(SRC, 'days.json')
if not os.path.exists(DAYS_P):
    sh = os.path.join(HERE, '..', '..', '.claude', 'skills', 'weather-calendar', 'kma_4days.sh')
    open(DAYS_P, 'w', encoding='utf-8').write(subprocess.run(['bash', sh], capture_output=True, text=True, encoding='utf-8').stdout)
DAYS = json.load(open(DAYS_P, encoding='utf-8'))
DDATES = [datetime.strptime(x, '%Y-%m-%d').date() for x in DAYS['dates']]
ROWS = [DAYS['북'], DAYS['산'], DAYS['남']]  # REG 순서(济州市·汉拿山·西归浦市)
ICON_DIR = os.path.join(HERE, '..', '..', '.claude', 'skills', 'weather-calendar', 'icons')
def icon(name, h=48):
    im = Image.open(os.path.join(ICON_DIR, f'{name}.png')).convert('RGBA')
    return im.resize((round(im.width * h / im.height), h), Image.LANCZOS)
ICONS = {k: icon(k) for k in ['sun', 'partly', 'cloudy', 'rain']}

# ── 배경 지도 (기상청 날씨누리 선 지도 조각, z11) → 실제 해안선 + 읍면 점선 ──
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

MAPTOP, MAPBOT = 806, 1302
SC = (MAPBOT - MAPTOP) / (CROP[3] - CROP[1])
MW, MH = int((CROP[2] - CROP[0]) * SC), MAPBOT - MAPTOP
MX, MY = (W - MW) // 2, MAPTOP

ln = np.asarray(basemap('').crop(CROP).convert('L'), float)   # 선 지도 (style 없음 = 해안선·읍면 경계선)
dark = ln < 200
sea_lab, _ = ndimage.label(~ndimage.binary_closing(dark, iterations=2))
landbig = ~(sea_lab == sea_lab[0, 0])                           # 바깥 바다에서 못 닿는 곳 = 섬
lab, n = ndimage.label(landbig); sz = ndimage.sum(landbig, lab, range(1, n + 1))
landbig = np.isin(lab, 1 + np.where(sz > 1500)[0])                # 작은 바위섬·항구 조각은 지움(우도·가파도·마라도는 남김)
landbig = np.asarray(Image.fromarray((landbig * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3)), float) > 128  # 해안선 톱니 다듬기
inner = ndimage.binary_erosion(landbig, iterations=5)
dash = (ln < 215) & (ln > 40) & inner                           # 회색 점선 = 읍면 경계
mask = Image.fromarray((landbig * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1)).resize((MW, MH), Image.LANCZOS)
LAND = np.asarray(mask, float) / 255
ring = mask.filter(ImageFilter.MaxFilter(9))
RING = np.clip(np.asarray(ring, float) / 255 - LAND, 0, 1)  # 섬 바깥쪽 흰 테두리만
SHADOW = np.asarray(ring.filter(ImageFilter.GaussianBlur(10)), float) / 255
DASH = np.asarray(Image.fromarray((dash * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3)).resize((MW, MH), Image.LANCZOS), float) / 255 * 0.4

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

ALLD = sorted({t.date() for t in TIMES})

# ── 고정 화면 (사진 + 제목 + 4일 날씨표 카드) ──
# 배경 사진: 배경 폴더(OneDrive\나들로그\샤오홍슈\분실물\날씨\배경)에 가장 최근에 넣은 사진을 씀 (2026-12-01 요청)
#           BG=사진경로 로 직접 고를 수도 있음. 폴더가 비면 기본 하늘 사진.
BG_DIR = os.environ.get('BG_DIR', os.path.join(os.path.expanduser('~'), 'OneDrive', '나들로그', '샤오홍슈', '분실물', '날씨', '배경'))
def pick_bg():
    if os.environ.get('BG'): return os.environ['BG']
    if os.path.isdir(BG_DIR):
        ims = [os.path.join(BG_DIR, n) for n in os.listdir(BG_DIR) if n.lower().endswith(('.png', '.jpg', '.jpeg', '.webp'))]
        if ims: return max(ims, key=lambda p: max(os.path.getctime(p), os.path.getmtime(p)))  # 폴더에 넣은 시각 기준(복사한 사진은 수정 날짜가 옛날 그대로라서)
    return os.path.join(HERE, '디자인', '배경_하늘.png')
def cover(im, w, h):  # 비율 유지하며 꽉 채우고 가운데 자르기
    r = max(w / im.width, h / im.height); im = im.resize((round(im.width * r), round(im.height * r)), Image.LANCZOS)
    x, y = (im.width - w) // 2, (im.height - h) // 2; return im.crop((x, y, x + w, y + h))
BG_PATH = pick_bg(); print('배경:', BG_PATH, flush=True)
photo = cover(Image.open(BG_PATH).convert('RGB'), W, H)
DROP = Image.open(os.path.join(HERE, '디자인', '물방울.png')).convert('RGBA').resize((20, 20), Image.LANCZOS)

def shadow_text(im, xy, s, fn, fill, blur=6, alpha=90):
    sh = Image.new('RGBA', im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(sh)
    d.text((xy[0], xy[1] + 3), s, font=fn, fill=(20, 30, 60, alpha)); sh = sh.filter(ImageFilter.GaussianBlur(blur))
    im.alpha_composite(sh); ImageDraw.Draw(im).text(xy, s, font=fn, fill=fill)

CX0, CY0, CX1 = 40, 204, 1040
COL0 = CX0 + 28 + 190; COLW = (CX1 - 28 - COL0) / 4; ROWH, HEADH = 128, 92
CY1 = CY0 + 16 + HEADH + ROWH * len(REG) + 16
LEGY = CY1 + 22  # 범례 줄 위치
BLUE_T, RED_T, HL = (46, 112, 219), (229, 71, 77), (46, 112, 219)

def card(day, page):
    im = photo.convert('RGBA')
    T = f(FB, 92); t = '济州每日降水'; w = ImageDraw.Draw(im).textlength(t, font=T)
    shadow_text(im, ((W - w) / 2, 22), t, T, (255, 255, 255))
    a0, a1 = DDATES[0], DDATES[-1]
    s1 = f'{a0.month}月{a0.day}日-' + (f'{a1.day}日' if a1.month == a0.month else f'{a1.month}月{a1.day}日')
    s2 = '韩国气象厅预报'
    a1f, a2f = f(FB, 40), f(FR, 24); dr = ImageDraw.Draw(im)
    w1, w2 = dr.textlength(s1, font=a1f), dr.textlength(s2, font=a2f); x = (W - w1 - 16 - w2) / 2
    shadow_text(im, (x, 136), s1, a1f, (255, 255, 255)); shadow_text(im, (x + w1 + 16, 152), s2, a2f, (255, 255, 255))
    pg = f'{page[0]}/{page[1]}'; fn = f(FB, 26); pw = dr.textlength(pg, font=fn)
    lay = Image.new('RGBA', im.size, (0, 0, 0, 0)); ImageDraw.Draw(lay).rounded_rectangle((W - 48 - pw - 28, 30, W - 48, 72), 21, fill=(31, 41, 56, 150))
    im.alpha_composite(lay); ImageDraw.Draw(im).text((W - 48 - pw - 14, 33), pg, font=fn, fill=(255, 255, 255))
    sh = Image.new('RGBA', im.size, (0, 0, 0, 0)); ImageDraw.Draw(sh).rounded_rectangle((CX0, CY0 + 8, CX1, CY1 + 8), 36, fill=(20, 30, 60, 70))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(16)))
    lay = Image.new('RGBA', im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.rounded_rectangle((CX0, CY0, CX1, CY1), 36, fill=CARD + (245,))
    for r in range(len(REG)):  # 줄 사이 가는 선 (테두리 칸보다 먼저 그림)
        y = CY0 + 16 + HEADH + r * ROWH; d.rounded_rectangle((CX0 + 28, y - 1, CX1 - 28, y + 1), 1, fill=(226, 230, 236))
    cur = DDATES.index(day) if day in DDATES else None
    if cur is not None:  # 이 페이지 날짜 칸 = 연한 파랑 + 파란 테두리
        x0 = COL0 + cur * COLW
        d.rounded_rectangle((x0 + 6, CY0 + 10, x0 + COLW - 6, CY1 - 10), 24, fill=(228, 237, 252, 255), outline=HL, width=5)
    im.alpha_composite(lay); d = ImageDraw.Draw(im)
    for j, dd in enumerate(DDATES):
        cx = COL0 + j * COLW + COLW / 2
        s = f'{dd.month}.{dd.day:02d}'; fn = f(FB, 32); d.text((cx - d.textlength(s, font=fn) / 2, CY0 + 18), s, font=fn, fill=HL if j == cur else INK)
        s = '今天' if dd == ISSUED.date() else WD[dd.weekday()]; fn = f(FB if s == '今天' else FR, 21)
        d.text((cx - d.textlength(s, font=fn) / 2, CY0 + 58), s, font=fn, fill=RED_T if s == '今天' else GREY)
    for r, (name, desc, col) in enumerate(REG):
        y = CY0 + 16 + HEADH + r * ROWH
        d.ellipse((CX0 + 28, y + 40, CX0 + 46, y + 58), fill=col)
        d.text((CX0 + 56, y + 28), name, font=f(FB, 32), fill=INK)
        d.text((CX0 + 28, y + 74), desc, font=f(FR, 18), fill=GREY)
        for j in range(len(DDATES)):
            _, ic, lo, hi, pop = ROWS[r][j]; cx = COL0 + j * COLW + COLW / 2
            if ic in ICONS:
                ic_ = ICONS[ic]; im.alpha_composite(ic_, (int(cx - ic_.width / 2), int(y + 10))); d = ImageDraw.Draw(im)
            fn = f(FB, 34)
            parts = [('--', GREY), ('/', GREY), ('--', GREY)] if lo == '--' else [(f'{lo}°', BLUE_T), ('/', GREY), (f'{hi}°', RED_T)]
            tw = sum(d.textlength(p, font=fn) for p, _ in parts) + 8; x = cx - tw / 2
            for p, c in parts:
                d.text((x, y + 58), p, font=fn, fill=c); x += d.textlength(p, font=fn) + 4
            fn = f(FB, 21); w = d.textlength(pop, font=fn) + 26; x = cx - w / 2
            im.alpha_composite(DROP, (int(x), int(y + 103))); d = ImageDraw.Draw(im)
            d.text((x + 26, y + 98), pop, font=fn, fill=GREY)
    # 강수확률 범례: 날씨표 바로 아래, 반투명 어두운 띠 (어떤 배경 사진에서도 잘 보이게, 2026-12-01 요청)
    items = [(0, '0-10%'), (1, '20-30%'), (2, '40-60%'), (3, '≥70%')]; fl = f(FB, 22); dr = ImageDraw.Draw(im)
    tw = dr.textlength('降水概率', font=fl) + 24 + sum(34 + dr.textlength(n, font=fl) + 26 for _, n in items) - 26
    lx, ly = (W - tw) / 2, LEGY
    lay = Image.new('RGBA', im.size, (0, 0, 0, 0)); ImageDraw.Draw(lay).rounded_rectangle((lx - 24, ly - 9, lx + tw + 24, ly + 37), 23, fill=(31, 41, 56, 170))
    im.alpha_composite(lay); d = ImageDraw.Draw(im)
    d.text((lx, ly - 3), '降水概率', font=fl, fill=(255, 255, 255)); x = lx + dr.textlength('降水概率', font=fl) + 24
    for lv, name in items:
        col = (255, 255, 255) if lv == 0 else LVC[lv]
        d.rounded_rectangle((x, ly + 1, x + 26, ly + 27), 7, fill=col, outline=(255, 255, 255), width=2)
        d.text((x + 34, ly - 3), name, font=fl, fill=(255, 255, 255)); x += 34 + d.textlength(name, font=fl) + 26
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
    rgb = np.asarray(Image.fromarray(rgb.astype(np.uint8)).filter(ImageFilter.GaussianBlur(10)), float)
    al = np.asarray(Image.fromarray((al * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(10)), float) / 255
    reg = comp(reg, rgb, al * LAND)
    reg = comp(reg, np.array([60, 72, 92.]), DASH * LAND)          # 읍면 점선
    im.paste(Image.fromarray(reg.clip(0, 255).astype(np.uint8)), (MX, MY))
    d = ImageDraw.Draw(im)
    def pill(lat, lon, s, col, dy=0):  # 지역 이름표: 작고 반투명 (2026-12-01 요청)
        x, y = to_xy(lat, lon); fn = f(FB, 24); w = d.textlength(s, font=fn)
        lay = Image.new('RGBA', im.size, (0, 0, 0, 0))
        ImageDraw.Draw(lay).rounded_rectangle((x - w / 2 - 11, y + dy, x + w / 2 + 11, y + dy + 38), 19, fill=col + (150,))
        im.alpha_composite(lay); ImageDraw.Draw(im).text((x - w / 2, y + dy + 2), s, font=fn, fill=INK)
    pill(33.47, 126.50, '济州市', REG[0][2])
    pill(33.36, 126.60, '汉拿山', REG[1][2], -19)
    pill(33.27, 126.56, '西归浦市', REG[2][2], -38)
    d = ImageDraw.Draw(im)
    s = f'{t.month}月{t.day}日 {WD[t.weekday()]}  {t:%H}:00'; fn = f(FB, 38); w = d.textlength(s, font=fn)
    bx, by = 48, LEGY + 54
    lay = Image.new('RGBA', im.size, (0, 0, 0, 0)); ImageDraw.Draw(lay).rounded_rectangle((bx, by, bx + w + 44, by + 62), 31, fill=(31, 41, 56, 215))
    im.alpha_composite(lay); d = ImageDraw.Draw(im); d.text((bx + 22, by + 6), s, font=fn, fill=(255, 255, 255))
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
    cimg = card(day, (pi, len(PAGES)))
    fields = [sample(DATA[k]) for k in keys]
    mp4 = os.path.join(OUT, f'{pi}_제주_비올확률_{day:%m%d}.mp4')
    if os.environ.get('PREVIEW'):
        m = len(keys) // 2; t = TIMES[keys[m]]
        frame(cimg, fields[m], t, m, len(keys)).save(mp4.replace('.mp4', '_미리보기.png')); continue
    tmp = os.path.join(tempfile.gettempdir(), f'shrt_{os.getpid()}_{pi}.mp4')  # OneDrive가 쓰는 중에 건드려 깨지지 않게 임시로 만든 뒤 옮김
    p = subprocess.Popen([ff, '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', '30', '-i', '-',
                          '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', '-preset', 'fast', '-movflags', '+faststart', tmp], stdin=subprocess.PIPE)
    n = 0
    for k, v in enumerate(fields):
        t = TIMES[keys[k]]; fr = frame(cimg, v, t, k, len(keys))
        for _ in range(4): p.stdin.write(fr.tobytes()); n += 1
        if k + 1 < len(fields):
            t2 = TIMES[keys[k + 1]]
            for s in range(1, 9):
                a = ease(s / 9); tt = t if a < 0.5 else t2
                p.stdin.write(frame(cimg, v * (1 - a) + fields[k + 1] * a, tt, k if a < 0.5 else k + 1, len(keys)).tobytes()); n += 1
        else:
            for _ in range(41): p.stdin.write(fr.tobytes()); n += 1
    p.stdin.close(); p.wait()
    shutil.move(tmp, mp4)
    print(f'{pi}/{len(PAGES)}', day, len(keys), '시간', n, 'frames ->', mp4, flush=True)

# 제주라이브 게시글 = 비 영상들 + 맨 뒤 장에 분실물 안내 한 장 (2026-12-01 요청)
# 원본: OneDrive\나들로그\샤오홍슈\분실물\분실물 안내 한 장.png (강정준비준이 이 파일을 바꾸면 다음부터 새 그림이 들어감)
CARD = os.path.join(os.path.expanduser('~'), 'OneDrive', '나들로그', '샤오홍슈', '분실물', '분실물 안내 한 장.png')
if not ONLY and not os.environ.get('PREVIEW') and os.path.exists(CARD):
    for n_ in os.listdir(OUT):
        if n_.endswith('_분실물안내.png'): os.remove(os.path.join(OUT, n_))
    shutil.copyfile(CARD, os.path.join(OUT, f'{len(PAGES) + 1}_분실물안내.png'))
    print('맨 뒤 장:', f'{len(PAGES) + 1}_분실물안내.png', flush=True)

# 합본: 샤오홍슈는 영상과 사진을 한 글에 같이 못 올림 → 비 영상들을 이어 붙이고 맨 끝에 분실물 안내 그림 6초 (2026-12-01 요청)
if not ONLY and not os.environ.get('PREVIEW') and PAGES:
    vids = [os.path.join(OUT, f'{pi}_제주_비올확률_{d:%m%d}.mp4') for pi, d in enumerate(PAGES, 1)]
    has_card = os.path.exists(CARD)
    cmd = [ff, '-y', '-loglevel', 'error']
    for v_ in vids: cmd += ['-i', v_]
    if has_card: cmd += ['-loop', '1', '-framerate', '30', '-t', '6', '-i', CARD]
    n_in = len(vids) + (1 if has_card else 0)
    flt = (f'[{len(vids)}:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},format=yuv420p,setsar=1[c];' if has_card else '')
    flt += ''.join(f'[{i}:v]' for i in range(len(vids))) + ('[c]' if has_card else '') + f'concat=n={n_in}:v=1:a=0[v]'
    for n_ in os.listdir(OUT):
        if n_.endswith('_합본.mp4'): os.remove(os.path.join(OUT, n_))
    final = os.path.join(OUT, f'제주_비올확률_{PAGES[0]:%m%d}-{PAGES[-1]:%m%d}_합본.mp4')
    tmp = os.path.join(tempfile.gettempdir(), f'shrt_{os.getpid()}_all.mp4')
    subprocess.run(cmd + ['-filter_complex', flt, '-map', '[v]', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18',
                          '-preset', 'fast', '-r', '30', '-movflags', '+faststart', tmp], check=True)
    shutil.move(tmp, final)
    print('합본:', final, flush=True)
