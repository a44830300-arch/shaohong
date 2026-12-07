# 옛 모양(11/30 첫 영상 「济州岛 降水预报」) 그대로 + 자료는 단기예보(shrt_fetch.py 결과, 강수확률)
# 사용: python make_old_shrt.py 자료폴더 출력.mp4 [시작날짜 YYYY-MM-DD] [간격시간=3]
import io, json, math, os, subprocess, sys, urllib.request
from datetime import datetime, date
import numpy as np
from scipy import ndimage
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import imageio_ffmpeg

SRC = sys.argv[1]; MP4 = sys.argv[2]
START = datetime.strptime(sys.argv[3], '%Y-%m-%d').date() if len(sys.argv) > 3 else date.today()
STEP = int(sys.argv[4]) if len(sys.argv) > 4 else 3
z = np.load(os.path.join(SRC, 'POP.npz')); DATA, LAT, LON = z['data'], z['lat'], z['lon']
META = json.load(open(os.path.join(SRC, 'meta.json'), encoding='utf-8'))
TIMES = [datetime.strptime(t, '%Y-%m-%d %H:%M') for t in META['times_kst']]
ISSUED = datetime.strptime(META['issued_kst'], '%Y-%m-%d %H:%M')
KEYS = [k for k, t in enumerate(TIMES) if t.date() >= START and t.hour % STEP == 0]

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
# 날짜별 요약: 섬 위 상위 10% 확률의 하루 최고 → 단계
dlv = {}
for k, v in zip(KEYS, FIELDS):
    d0 = TIMES[k].date(); val = np.percentile(v[LAND > 0.5], 90)
    dlv[d0] = max(dlv.get(d0, 0), level(val))
DAYS = sorted(dlv)
ST = ['无雨', '小概率', '有雨', '有雨']
first, last = DAYS[0], DAYS[-1]
RANGE = f'{first.month}月{first.day}日 – {last.day}日' if first.month == last.month else f'{first.month}月{first.day}日 – {last.month}月{last.day}日'

def mapimg(v):
    lvv = np.where(v < 20, 0, np.where(v < 40, 1, np.where(v < 70, 2, 3)))
    rgb = np.array(LVC, float)[lvv]
    rgb = np.asarray(Image.fromarray(rgb.astype(np.uint8)).filter(ImageFilter.GaussianBlur(6)), float)
    a = LAND[..., None]
    out = 255 * (1 - a) + rgb * a
    out = out * LINE[..., None]  # 선 겹치기
    return Image.fromarray(out.clip(0, 255).astype(np.uint8))

def frame(i):
    t = TIMES[KEYS[i]]
    im = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(im)
    d.text((MX, 70), '济州岛 降水预报', font=f(FB, 64), fill=INK)
    d.text((MX, 160), f'{RANGE} · 每{STEP}小时一张', font=f(FR, 34), fill=SUB)
    im.paste(mapimg(FIELDS[i]), (MX, MY))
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
    py = MY + MH + 26
    d.rounded_rectangle((MX, py, MX + MW, py + 12), 6, fill=(225, 220, 210))
    d.rounded_rectangle((MX, py, MX + int(MW * (i + 1) / len(KEYS)), py + 12), 6, fill=BLUE)
    nd = len(DAYS); dy = py + 40; bw = (MW - (nd - 1) * 12) / nd
    for j, dd in enumerate(DAYS):
        lv = dlv[dd]; st = ST[lv]; rain = lv >= 2; x0 = MX + j * (bw + 12)
        today = dd == t.date()
        d.rounded_rectangle((x0, dy, x0 + bw, dy + 150), 16, fill=(66, 151, 222) if rain else (255, 255, 255),
                            outline=BLUE if today else (205, 200, 190), width=5 if today else 1)
        c = (255, 255, 255) if rain else INK
        for k, (s, fn) in enumerate([(f'{dd.month}/{dd.day}', f(FB, 34)), (WD[dd.weekday()], f(FR, 26)), (st, f(FB, 26))]):
            w = d.textlength(s, font=fn); d.text((x0 + (bw - w) / 2, dy + 12 + k * 44), s, font=fn, fill=c)
    ly = dy + 190; x = MX
    for col, name in zip(LVC, ['几乎不下', '小概率', '可能下雨', '很可能下雨']):
        d.rounded_rectangle((x, ly, x + 34, ly + 34), 6, fill=col, outline=(180, 180, 180))
        d.text((x + 46, ly - 4), name, font=f(FR, 32), fill=INK)
        x += 46 + d.textlength(name, font=f(FR, 32)) + 44
    d.text((MX, H - 70), f'数据来源：韩国气象厅 短期预报（{ISSUED.month}月{ISSUED.day}日 {ISSUED:%H:%M} 发布）· 预报可能会变化', font=f(FR, 26), fill=SUB)
    return im

frames = [frame(i) for i in range(len(KEYS))]
ff = imageio_ffmpeg.get_ffmpeg_exe()
p = subprocess.Popen([ff, '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', '30', '-i', '-',
                      '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', '-preset', 'fast', '-movflags', '+faststart', MP4], stdin=subprocess.PIPE)
ease = lambda t: t * t * (3 - 2 * t)
for i, fr in enumerate(frames):
    for _ in range(12): p.stdin.write(fr.tobytes())
    if i + 1 < len(frames):
        for k in range(1, 9): p.stdin.write(Image.blend(fr, frames[i + 1], ease(k / 9)).tobytes())
for _ in range(45): p.stdin.write(frames[-1].tobytes())
p.stdin.close(); p.wait()
best = max(range(len(frames)), key=lambda i: float(np.mean(FIELDS[i][LAND > 0.5])))
frames[best].save(MP4.replace('.mp4', '_미리보기.png'))
print(len(frames), '장', TIMES[KEYS[0]], '~', TIMES[KEYS[-1]], {str(k): v for k, v in dlv.items()}, '->', MP4)
