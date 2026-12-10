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
NDAYS = int(sys.argv[5]) if len(sys.argv) > 5 else 4  # 시작날짜부터 4일 (2026-12-10 3일→4일)
KEYS = [k for k, t in enumerate(TIMES) if START <= t.date() < START + timedelta(days=NDAYS) and t.hour % STEP == 0]
NGRID = len(TIMES)  # 이 뒤 시간은 단기예보 격자가 없어 중기예보(그날 강수확률 하나)로 섬 전체를 한 색으로 채움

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
# 단기예보가 끝난 뒤 시간(4번째 날 등) = 기상청 중기예보의 그날 강수확률(제주시·서귀포시 중 높은 값)로 섬 전체 한 색
MIDPOP = {}
try:
    _dj = json.load(open(os.path.join(SRC, 'days.json'), encoding='utf-8'))
    for _i, _ds in enumerate(_dj['dates']):
        _v = [int(r[_i][4].rstrip('%')) for r in (_dj['북'], _dj['남']) if _i < len(r) and r[_i][4].rstrip('%').isdigit()]
        if _v: MIDPOP[datetime.strptime(_ds, '%Y-%m-%d').date()] = max(_v)
except Exception as e:
    print('중기 강수확률 없음:', e)
_last = TIMES[-1]
for _n in range(NDAYS):
    _dd = START + timedelta(days=_n)
    if _dd not in MIDPOP: continue
    for _h in range(0, 24, STEP):
        _t = datetime(_dd.year, _dd.month, _dd.day, _h)
        if _t <= _last: continue
        TIMES.append(_t); KEYS.append(len(TIMES) - 1); FIELDS.append(np.full((MH, MW), float(MIDPOP[_dd])))
MIDDAYS = sorted({TIMES[k].date() for k in KEYS if k >= NGRID and TIMES[k].hour == 12})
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
# (2026-12-08 피그마 「제주_강수예보_실시간_1208-1210_피그마 2」 node 318:240 모양) 큰 제목·날짜를 가운데, 맨 아래 출처 줄
TITLE = '济州实时降水量'  # 제주 실시간 강수량 (2026-12-10 바꿈, 전에는 济州明天天气)
SRCLINE = f'数据来源：韩国气象厅 短期预报（{ISSUED.month}月{ISSUED.day}日 {ISSUED:%H:%M} 发布）· 气温为济州市'
if MIDDAYS: SRCLINE = f'数据来源：韩国气象厅（{ISSUED.month}月{ISSUED.day}日 {ISSUED:%H:%M} 发布）· 气温为济州市 · ' + '、'.join(f'{x.month}.{x.day}' for x in MIDDAYS) + '为中期预报'
SRCF = 26
while SRCF > 18 and f(FR, SRCF).getlength(SRCLINE) > MW: SRCF -= 1  # 출처 줄이 길면 글씨를 줄여 한 줄에
STATIC = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(STATIC)
d.text(((W - d.textlength(TITLE, font=f(FB, 80))) / 2, 35), TITLE, font=f(FB, 80), fill=INK)
d.text(((W - d.textlength(RANGE, font=f(FB, 55))) / 2, 156), RANGE, font=f(FB, 55), fill=SUB)
ly = dy + CH + 22; x = MX
for col, name in zip(LVC, ['几乎不下', '小概率', '可能下雨', '很可能下雨']):
    d.rounded_rectangle((x, ly, x + 34, ly + 34), 6, fill=col, outline=(180, 180, 180))
    d.text((x + 46, ly - 4), name, font=f(FR, 32), fill=INK)
    x += 46 + d.textlength(name, font=f(FR, 32)) + 44
d.text((MX, 1372), SRCLINE, font=f(FR, SRCF), fill=SUB)  # 출처 줄 (2026-12-08 피그마 디자인에 다시 들어감)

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
    g.text(((cw - w) / 2, ch - 58), s, font=fn, fill=INK)  # 강수확률 글씨는 모든 칸 같은 자리·같은 색(통일감, 2026-12-07 요청)
    return lay

def wave_paths(dd, phase):  # 피그마 SVG용 물결 (card()와 같은 계산, 카드 안 좌표)
    cw, ch = int(bw), CH; p = dprob[dd]; zone = ch - WTOP - 6; lvl = ch - zone * p / 100; out = []
    for col, amp, lam, off, dyy in [(BACK, 7, 170, 1.7, -5), (FRONT, 9, 220, 0.0, 0)]:
        pts = [(0, ch)] + [(xx, lvl + dyy + amp * math.sin(2 * math.pi * xx / lam + phase * (1.3 if col is BACK else 1) + off) * (0.4 + 0.6 * min(1, p / 15))) for xx in range(0, cw + 1, 2)] + [(cw, ch)]
        if p > 0.5: out.append((col, 'M' + ' L'.join(f'{x:.1f},{y:.1f}' for x, y in pts) + ' Z'))
    return out

def make_svg(tpos, fno, path):
    # 피그마에서 고칠 수 있게 글자는 모두 글자로, 지도(색칠된 섬)만 그림으로 넣는다
    import base64
    from xml.sax.saxutils import escape
    hx = lambda c: '#%02x%02x%02x' % tuple(c)
    def T(x, y, s, fp, size, col, extra=''):
        asc = f(fp, size).getmetrics()[0]; bold = 'bold' if fp == FB else 'normal'
        return (f'<text xml:space="preserve" x="{x:.1f}" y="{y + asc:.1f}" font-family="Microsoft YaHei" font-weight="{bold}" '
                f'font-size="{size}" fill="{hx(col)}"{extra}>{escape(s)}</text>')
    i = min(int(tpos), len(KEYS) - 1); v = FIELDS[i]; t = TIMES[KEYS[i]]
    buf = io.BytesIO(); mapimg(v).save(buf, 'PNG'); b64 = base64.b64encode(buf.getvalue()).decode()
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
         f'<rect id="배경" width="{W}" height="{H}" fill="{hx(BG)}"/>',
         '<g id="제목">', T((W - f(FB, 80).getlength(TITLE)) / 2, 35, TITLE, FB, 80, INK), T((W - f(FB, 55).getlength(RANGE)) / 2, 156, RANGE, FB, 55, SUB), '</g>',
         f'<g id="지도"><image x="{MX}" y="{MY}" width="{MW}" height="{MH}" xlink:href="data:image/png;base64,{b64}"/>',
         f'<rect x="{MX}" y="{MY}" width="{MW}" height="{MH}" fill="none" stroke="{hx((205, 200, 190))}" stroke-width="2"/></g>', '<g id="지명">']
    for lat, lon, s, size in [(33.47, 126.52, '济州市', 34), (33.36, 126.53, '汉拿山', 28), (33.27, 126.56, '西归浦市', 34), (33.44, 126.86, '城山', 28)]:
        x, y = to_xy(lat, lon); w = f(FB, size).getlength(s)
        o.append(T(x - w / 2, y - size / 2, s, FB, size, (255, 255, 255), ' stroke="#ffffff" stroke-width="10" stroke-linejoin="round"'))
        o.append(T(x - w / 2, y - size / 2, s, FB, size, INK))
    o.append('</g>')
    s = f'{t.month}月{t.day}日 {WD[t.weekday()]}  {t:%H}:00'; tw = f(FB, 44).getlength(s); bx, by = MX + 24, MY + 24
    o += ['<g id="시간 배지">', f'<rect x="{bx}" y="{by}" width="{tw + 48:.1f}" height="78" rx="18" fill="{hx(INK)}"/>', T(bx + 24, by + 10, s, FB, 44, (255, 255, 255)), '</g>',
          '<g id="진행 막대">', f'<rect x="{MX}" y="{py}" width="{MW}" height="12" rx="6" fill="{hx((225, 220, 210))}"/>',
          f'<rect x="{MX}" y="{py}" width="{max(12, int(MW * tpos / (len(KEYS) - 1)))}" height="12" rx="6" fill="{hx(BLUE)}"/>', '</g>']
    phase = fno / FPS * 2 * math.pi / 2.2
    for j, dd in enumerate(DAYS):
        cw, ch = int(bw), CH; ox = int(MX + j * (bw + 12)); today = dd == t.date()
        o.append(f'<g id="날짜 칸 {dd.month}.{dd.day}" transform="translate({ox},{dy})">')
        o.append(f'<clipPath id="c{j}"><rect width="{cw}" height="{ch}" rx="16"/></clipPath>')
        o.append(f'<rect width="{cw}" height="{ch}" rx="16" fill="#ffffff"/>')
        o.append(f'<g id="물결" clip-path="url(#c{j})">' + ''.join(f'<path d="{pd}" fill="{hx(col)}"/>' for col, pd in wave_paths(dd, phase + j * 1.1)) + '</g>')
        o.append(f'<rect x="{2.5 if today else 0.5}" y="{2.5 if today else 0.5}" width="{cw - (5 if today else 1)}" height="{ch - (5 if today else 1)}" rx="16" fill="none" stroke="{hx(BLUE if today else (205, 200, 190))}" stroke-width="{5 if today else 1}"/>')
        s1, s2 = f'{dd.month}.{dd.day}', WD[dd.weekday()]; w1, w2 = f(FB, 42).getlength(s1), f(FR, 28).getlength(s2); x0 = (cw - w1 - 12 - w2) / 2
        o += [T(x0, 12, s1, FB, 42, INK), T(x0 + w1 + 12, 24, s2, FR, 28, SUB)]
        if dd in TMP:
            hi, lo = TMP[dd]
            for k, (lab, val, c) in enumerate([('最高', hi, (229, 71, 77)), ('最低', lo, (40, 110, 200))]):
                s = f'{lab} {val}°C'; o.append(T((cw - f(FB, 30).getlength(s)) / 2, 72 + k * 38, s, FB, 30, c))
        s = f'降水 {round(dprob[dd])}%'; o.append(T((cw - f(FB, 34).getlength(s)) / 2, ch - 58, s, FB, 34, INK))
        o.append('</g>')
    o.append('<g id="범례">'); x = MX
    for col, name in zip(LVC, ['几乎不下', '小概率', '可能下雨', '很可能下雨']):
        o.append(f'<rect x="{x:.1f}" y="{ly}" width="34" height="34" rx="6" fill="{hx(col)}" stroke="#b4b4b4"/>'); o.append(T(x + 46, ly - 4, name, FR, 32, INK))
        x += 46 + f(FR, 32).getlength(name) + 44
    o += ['</g>', T(MX, 1372, SRCLINE, FR, SRCF, SUB), '</svg>']
    open(path, 'w', encoding='utf-8').write(chr(10).join(o))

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
total = HOLD0 + (len(KEYS) - 1) * PER + HOLD1
# 썸네일(미리보기·피그마 SVG) = 섬이 파랗게 '일부만' 찬 시간(파란 칸이 섬의 절반쯤), 전부 파란 장면은 쓰지 않음 (2026-12-07 요청)
# 되도록 첫째 날(비가 조금이라도 있는 시간) 중에서 고름, 첫째 날에 비가 없으면 사흘 전체에서 (2026-12-08 요청)
_cov = lambda i: float(np.mean(FIELDS[i][LAND > 0.5] >= 40))
_d1 = [i for i in range(len(KEYS)) if TIMES[KEYS[i]].date() == TIMES[KEYS[0]].date() and _cov(i) > 0]
best = min(_d1 or range(len(KEYS)), key=lambda i: abs(_cov(i) - 0.5))
# 캡션 쓰기용 요약: 시간별 섬 위 강수확률(상위 10%)·파란 칸(40%↑) 비율, 날짜별 최고 확률·기온, 발표시각
json.dump({'issued_kst': META['issued_kst'], 'days': {str(k): {'pop': round(v), 'tmp': TMP.get(k)} for k, v in dprob.items()},
           'hourly': {TIMES[k].strftime('%m-%d %H:00'): {'p90': round(float(np.percentile(v[LAND > 0.5], 90))), 'rain_area': round(float(np.mean(v[LAND > 0.5] >= 40)) * 100)}
                      for k, v in zip(KEYS, FIELDS)}},
          open(MP4.replace('.mp4', '_요약.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
if os.environ.get('THUMB_ONLY'):  # 영상 없이 썸네일·SVG만 다시 만들기
    n = HOLD0 + best * PER; tpos = float(best)
    frame(tpos, n).save(MP4.replace('.mp4', '_미리보기.png')); make_svg(tpos, n, MP4.replace('.mp4', '_피그마.svg'))
    print('썸네일', TIMES[KEYS[best]]); sys.exit()
p = subprocess.Popen([ff, '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                      '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', '-preset', 'fast', '-movflags', '+faststart', MP4], stdin=subprocess.PIPE)
for n in range(total):
    tpos = min(max(0, (n - HOLD0) / PER), len(KEYS) - 1)
    fr = frame(tpos, n)
    p.stdin.write(fr.tobytes())
    if n == HOLD0 + best * PER:
        fr.save(MP4.replace('.mp4', '_미리보기.png')); make_svg(tpos, n, MP4.replace('.mp4', '_피그마.svg'))
p.stdin.close(); p.wait()
print(len(KEYS), '시간', TIMES[KEYS[0]], '~', TIMES[KEYS[-1]], f'{total / FPS:.1f}초', {str(k): round(v) for k, v in dprob.items()}, TMP and {str(k): v for k, v in TMP.items()}, '->', MP4)
