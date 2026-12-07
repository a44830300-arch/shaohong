# 옛 모양(11/30 첫 영상 「济州岛 降水预报」) 그대로 + 자료는 단기예보(shrt_fetch.py 결과, 강수확률)
# (2026-12-07 수정안) 1시간 간격 · 시간 사이를 이어 그려 부드럽게 · 아래 날짜 칸 = 날짜 + 최고/최저 기온 + 물결(높이 = 그날 강수확률, 물결이 흐름)
#   지도 디자인은 그대로 둔다(강정준비준 요청). 기온 = kma_4days.sh 결과(자료폴더/days.json)의 济州市 값
# 사용: python make_old_shrt.py 자료폴더 출력.mp4 [시작날짜 YYYY-MM-DD] [간격시간=1]
import io, json, math, os, subprocess, sys, urllib.request
from datetime import datetime, date
import numpy as np
from scipy import ndimage
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import imageio_ffmpeg

SRC = sys.argv[1]; MP4 = sys.argv[2]
START = datetime.strptime(sys.argv[3], '%Y-%m-%d').date() if len(sys.argv) > 3 else date.today()
STEP = int(sys.argv[4]) if len(sys.argv) > 4 else 1
z = np.load(os.path.join(SRC, 'POP.npz')); DATA, LAT, LON = z['data'], z['lat'], z['lon']
META = json.load(open(os.path.join(SRC, 'meta.json'), encoding='utf-8'))
TIMES = [datetime.strptime(t, '%Y-%m-%d %H:%M') for t in META['times_kst']]
ISSUED = datetime.strptime(META['issued_kst'], '%Y-%m-%d %H:%M')
from datetime import timedelta
KEYS = [k for k, t in enumerate(TIMES) if START <= t.date() < START + timedelta(days=3) and t.hour % STEP == 0]  # 시작날짜부터 3일

FB = 'C:/Windows/Fonts/msyhbd.ttc'; FR = 'C:/Windows/Fonts/msyh.ttc'
_fc = {}
def f(p, s):
    if (p, s) not in _fc: _fc[(p, s)] = ImageFont.truetype(p, s)
    return _fc[(p, s)]
W, H = 1080, 1440
BG = (247, 244, 238); INK = (30, 41, 59); SUB = (100, 110, 125); BLUE = (0, 110, 231)
WD = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']
LVC = [(255, 255, 255), (236, 246, 254), (66, 151, 222), (0, 110, 231)]  # 옛 영상 색 그대로
def level(p): return 0 if p < 20 else 1 if p < 40 else 2 if p < 70 else 3

# ── 기상청 선 지도 (해안선 + 읍면 점선) ──
Z, TX0, TY0, NTX, NTY = 11, 1741, 820, 6, 4
CROP = (130, 158, 1390, 1024)
U = 'https://www.weather.go.kr/wgis-geos/kma/gwc/service/wmts?layer=kma%3Akorea_dark&style=&tilematrixset=EPSG%3A900913&Service=WMTS&Request=GetTile&Version=1.0.0&Format=image%2Fpng&TileMatrix=EPSG%3A900913%3A{z}&TileCol={x}&TileRow={y}'
p = os.path.join(SRC, 'base_line.png')
if os.path.exists(p):
    base = Image.open(p).convert('RGB')
else:
    im = Image.new('RGBA', (256 * NTX, 256 * NTY))
    for i in range(NTX):
        for j in range(NTY):
            d = urllib.request.urlopen(urllib.request.Request(U.format(z=Z, x=TX0 + i, y=TY0 + j), headers={'User-Agent': 'Mozilla/5.0'}), timeout=60).read()
            im.paste(Image.open(io.BytesIO(d)).convert('RGBA'), (i * 256, j * 256))
    bg = Image.new('RGBA', im.size, (255, 255, 255, 255)); bg.alpha_composite(im)
    base = bg.convert('RGB'); base.save(p)

MW, MH = 960, 660
MX, MY = (W - MW) // 2, 250
SC = MW / (CROP[2] - CROP[0])
ln = np.asarray(base.crop(CROP).convert('L'), float)
sea_lab, _ = ndimage.label(~ndimage.binary_closing(ln < 200, iterations=2))
land = ~(sea_lab == sea_lab[0, 0])
LINE = np.asarray(Image.fromarray(ln.astype(np.uint8)).resize((MW, MH), Image.LANCZOS), float) / 255
LAND = np.asarray(Image.fromarray((land * 255).astype(np.uint8)).resize((MW, MH), Image.LANCZOS), float) / 255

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

FIELDS = [sample(DATA[k]) for k in KEYS]
# 날짜별 강수확률: 섬 위 상위 10% 확률의 그날 최고값(%) → 물결 높이
dprob = {}
for k, v in zip(KEYS, FIELDS):
    d0 = TIMES[k].date(); dprob[d0] = max(dprob.get(d0, 0), float(np.percentile(v[LAND > 0.5], 90)))
DAYS = sorted(dprob)
first, last = DAYS[0], DAYS[-1]
RANGE = f'{first.month}月{first.day}日 – {last.day}日' if first.month == last.month else f'{first.month}月{first.day}日 – {last.month}月{last.day}日'
# 최고/최저 기온 (济州市)
TMP = {}
dp = os.path.join(SRC, 'days.json')
if not os.path.exists(dp):
    sh = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '.claude', 'skills', 'weather-calendar', 'kma_4days.sh')
    open(dp, 'w', encoding='utf-8').write(subprocess.run(['bash', sh], capture_output=True, text=True, encoding='utf-8').stdout)
try:
    dj = json.load(open(dp, encoding='utf-8'))
    for ds, row in zip(dj['dates'], dj['북']):
        TMP[datetime.strptime(ds, '%Y-%m-%d').date()] = (row[3], row[2])
except Exception as e:
    print('기온 자료 없음:', e)

def mapimg(v):
    lvv = np.where(v < 20, 0, np.where(v < 40, 1, np.where(v < 70, 2, 3)))
    rgb = np.array(LVC, float)[lvv]
    rgb = np.asarray(Image.fromarray(rgb.astype(np.uint8)).filter(ImageFilter.GaussianBlur(6)), float)
    a = LAND[..., None]
    out = 255 * (1 - a) + rgb * a
    out = out * LINE[..., None]  # 선 겹치기
    return Image.fromarray(out.clip(0, 255).astype(np.uint8))

# ── 고정 부분 (제목·범례·출처) ──
py = MY + MH + 26
nd = len(DAYS); dy = py + 40; bw = (MW - (nd - 1) * 12) / nd; CH = 300
WTOP = 150  # 카드 안 물결 칸 시작(카드 위에서부터)
STATIC = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(STATIC)
d.text((MX, 70), '济州岛各地区 逐时降水概率', font=f(FB, 64), fill=INK)
d.text((MX, 160), f'{RANGE} · 每小时变化', font=f(FR, 34), fill=SUB)
ly = dy + CH + 22; x = MX
for col, name in zip(LVC, ['几乎不下', '小概率', '可能下雨', '很可能下雨']):
    d.rounded_rectangle((x, ly, x + 34, ly + 34), 6, fill=col, outline=(180, 180, 180))
    d.text((x + 46, ly - 4), name, font=f(FR, 32), fill=INK)
    x += 46 + d.textlength(name, font=f(FR, 32)) + 44
d.text((MX, H - 70), f'数据来源：韩国气象厅 短期预报（{ISSUED.month}月{ISSUED.day}日 {ISSUED:%H:%M} 发布）· 气温为济州市', font=f(FR, 26), fill=SUB)

SS = 2  # 물결은 2배로 그려 줄여서 매끄럽게
BACK = (172, 211, 245); FRONT = (66, 151, 222)
def card(dd, today, phase, rise):
    cw, ch = int(bw), CH
    lay = Image.new('RGBA', (cw * SS, ch * SS), (0, 0, 0, 0)); g = ImageDraw.Draw(lay)
    g.rounded_rectangle((0, 0, cw * SS - 1, ch * SS - 1), 16 * SS, fill=(255, 255, 255, 255))
    p = dprob[dd] * rise; zone = ch - WTOP - 6
    lvl = ch - zone * p / 100  # 물 높이 (카드 위에서부터 y)
    for col, amp, lam, off, dyy in [(BACK, 7, 170, 1.7, -5), (FRONT, 9, 220, 0.0, 0)]:
        pts = [(0, ch * SS)]
        for xx in range(0, cw + 1, 2):
            yy = lvl + dyy + amp * math.sin(2 * math.pi * xx / lam + phase * (1.3 if col is BACK else 1) + off) * (0.4 + 0.6 * min(1, p / 15))
            pts.append((xx * SS, yy * SS))
        pts.append((cw * SS, ch * SS))
        if p > 0.5: g.polygon(pts, fill=col + (255,))
    m = Image.new('L', lay.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, cw * SS - 1, ch * SS - 1), 16 * SS, fill=255)
    lay.putalpha(Image.fromarray(np.minimum(np.asarray(lay)[..., 3], np.asarray(m))))
    lay = lay.resize((cw, ch), Image.LANCZOS); g = ImageDraw.Draw(lay)
    g.rounded_rectangle((0, 0, cw - 1, ch - 1), 16, outline=BLUE if today else (205, 200, 190), width=5 if today else 1)
    s1, s2 = f'{dd.month}.{dd.day}', WD[dd.weekday()]
    a1, a2 = f(FB, 42), f(FR, 28); w1, w2 = g.textlength(s1, font=a1), g.textlength(s2, font=a2)
    x0 = (cw - w1 - 12 - w2) / 2
    g.text((x0, 12), s1, font=a1, fill=INK); g.text((x0 + w1 + 12, 24), s2, font=a2, fill=SUB)
    if dd in TMP:
        hi, lo = TMP[dd]
        for k, (lab, val, c) in enumerate([('最高', hi, (229, 71, 77)), ('最低', lo, (40, 110, 200))]):
            s = f'{lab} {val}°C'; fn = f(FB, 30); w = g.textlength(s, font=fn)
            g.text(((cw - w) / 2, 72 + k * 38), s, font=fn, fill=c)
    s = f'降水 {round(dprob[dd] * rise)}%'; fn = f(FB, 34); w = g.textlength(s, font=fn)
    on = (ch - lvl) > 72  # 물이 충분히 차면 물 안(흰 글씨), 아니면 물결 위(검은 글씨)
    ty = ch - 58 if on else lvl - 66
    g.text(((cw - w) / 2, ty), s, font=fn, fill=(255, 255, 255) if on else INK,
           stroke_width=2 if on else 0, stroke_fill=(40, 110, 200))
    return lay

def frame(tpos, fno):
    i = min(int(tpos), len(KEYS) - 1); a = tpos - i
    v = FIELDS[i] if i + 1 >= len(KEYS) else FIELDS[i] * (1 - a) + FIELDS[i + 1] * a
    t = TIMES[KEYS[min(round(tpos), len(KEYS) - 1)]]
    im = STATIC.copy(); d = ImageDraw.Draw(im)
    im.paste(mapimg(v), (MX, MY))
    d.rectangle((MX, MY, MX + MW, MY + MH), outline=(205, 200, 190), width=2)
    def tag(lat, lon, s, size):
        x, y = to_xy(lat, lon); fn = f(FB, size); w = d.textlength(s, font=fn)
        d.text((x - w / 2, y - size / 2), s, font=fn, fill=INK, stroke_width=5, stroke_fill=(255, 255, 255))
    tag(33.47, 126.52, '济州市', 34)
    tag(33.36, 126.53, '汉拿山', 28)
    tag(33.27, 126.56, '西归浦市', 34)
    tag(33.44, 126.86, '城山', 28)
    s = f'{t.month}月{t.day}日 {WD[t.weekday()]}  {t:%H}:00'
    fn = f(FB, 44); tw = d.textlength(s, font=fn); bx, by = MX + 24, MY + 24
    d.rounded_rectangle((bx, by, bx + tw + 48, by + 78), 18, fill=INK)
    d.text((bx + 24, by + 10), s, font=fn, fill=(255, 255, 255))
    d.rounded_rectangle((MX, py, MX + MW, py + 12), 6, fill=(225, 220, 210))
    d.rounded_rectangle((MX, py, MX + max(12, int(MW * tpos / (len(KEYS) - 1))), py + 12), 6, fill=BLUE)
    phase = fno / FPS * 2 * math.pi / 2.2          # 물결: 2.2초에 한 번 출렁
    rise = 1 - (1 - min(1, fno / (FPS * 1.2))) ** 3  # 처음 1.2초 동안 물이 차오름
    for j, dd in enumerate(DAYS):
        c = card(dd, dd == t.date(), phase + j * 1.1, rise)
        im.paste(c, (int(MX + j * (bw + 12)), dy), c)
    return im

FPS, PER = 30, 8   # 1시간 = 8장(약 0.27초), 시간 사이도 이어 그려 멈춤 없이 흐름
HOLD0, HOLD1 = 36, 60
ff = imageio_ffmpeg.get_ffmpeg_exe()
p = subprocess.Popen([ff, '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                      '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', '-preset', 'fast', '-movflags', '+faststart', MP4], stdin=subprocess.PIPE)
total = HOLD0 + (len(KEYS) - 1) * PER + HOLD1
best = max(range(len(KEYS)), key=lambda i: float(np.mean(FIELDS[i][LAND > 0.5])))
for n in range(total):
    tpos = min(max(0, (n - HOLD0) / PER), len(KEYS) - 1)
    fr = frame(tpos, n)
    p.stdin.write(fr.tobytes())
    if n == HOLD0 + best * PER: fr.save(MP4.replace('.mp4', '_미리보기.png'))
p.stdin.close(); p.wait()
print(len(KEYS), '시간', TIMES[KEYS[0]], '~', TIMES[KEYS[-1]], f'{total / FPS:.1f}초', {str(k): round(v) for k, v in dprob.items()}, TMP and {str(k): v for k, v in TMP.items()}, '->', MP4)
