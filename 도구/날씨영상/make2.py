import json, os, re, subprocess, sys
from PIL import Image, ImageDraw, ImageFont
import imageio_ffmpeg

SRC = sys.argv[1]; OUTDIR = sys.argv[2]; MP4 = sys.argv[3]
os.makedirs(OUTDIR, exist_ok=True)
for f in os.listdir(OUTDIR):
    os.remove(os.path.join(OUTDIR, f))
meta = json.load(open(os.path.join(SRC, 'meta.json'), encoding='utf-8'))
PT = json.load(open(os.path.join(SRC, 'pts.json')))
# 매일 바뀌는 내용은 SRC/config.json에서 읽음 (없으면 11/29 예시값)
CFG_PATH = os.path.join(SRC, 'config.json')
CFG = json.load(open(CFG_PATH, encoding='utf-8')) if os.path.exists(CFG_PATH) else {}
DAYS = [tuple(x) for x in CFG.get('days', [('12/4','周五','无雨'),('12/5','周六','有雨'),('12/6','周日','有雨'),('12/7','周一','有雨'),('12/8','周二','凌晨雨后晴'),('12/9','周三','无雨')])]
TITLE = CFG.get('title', '济州岛 降水预报')
RANGE = CFG.get('range', '12月4日 – 12月10日')
ISSUED = CFG.get('issued', '11月29日 18:00')
RAINY = lambda st: st not in ('无雨', '晴')

FB = 'C:/Windows/Fonts/msyhbd.ttc'; FR = 'C:/Windows/Fonts/msyh.ttc'
f = lambda p, s: ImageFont.truetype(p, s)
W, H = 1080, 1440
BG = (247, 244, 238); INK = (30, 41, 59); SUB = (100, 110, 125); BLUE = (0, 110, 231)
WD = {'월': '周一', '화': '周二', '수': '周三', '목': '周四', '금': '周五', '토': '周六', '일': '周日'}

CROP = (380, 250, 1660, 1130)
SC = 0.75
MW, MH = int(1280 * SC), int(880 * SC)
MX, MY = (W - MW) // 2, 250

def label(t):
    m = re.match(r'(\d+)\.(\d+)\.(\d+)\((.)\) (\d+:\d+)', t)
    return f'{int(m[2])}月{int(m[3])}日', WD[m[4]], m[5]

def base(i, mp):
    im = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(im)
    d.text((MX, 70), TITLE, font=f(FB, 64), fill=INK)
    d.text((MX, 160), f'{RANGE} · 每3~6小时一张', font=f(FR, 34), fill=SUB)
    im.paste(mp, (MX, MY))
    d.rectangle((MX, MY, MX + MW, MY + MH), outline=(205, 200, 190), width=2)
    # 지명 (중국어)
    def tag(x, y, s, size=34):
        x = MX + int((x - CROP[0]) * SC); y = MY + int((y - CROP[1]) * SC)
        fn = f(FB, size); w = d.textlength(s, font=fn)
        d.text((x - w / 2, y), s, font=fn, fill=INK, stroke_width=5, stroke_fill=(255, 255, 255))
    tag(PT['jeju'][0], PT['jeju'][1] + 25, '济州市', 34)
    tag(PT['seogwipo'][0], PT['seogwipo'][1] - 70, '西归浦市', 34)
    tag(PT['halla'][0], PT['halla'][1] - 30, '汉拿山', 28)
    tag(PT['seongsan'][0] - 70, PT['seongsan'][1] + 10, '城山', 28)
    # 날짜 배지
    day, wd, hm = label(meta[i]['time'])
    bx, by = MX + 24, MY + 24
    s = f'{day} {wd}  {hm}'
    fn = f(FB, 44); tw = d.textlength(s, font=fn)
    d.rounded_rectangle((bx, by, bx + tw + 48, by + 78), 18, fill=INK)
    d.text((bx + 24, by + 10), s, font=fn, fill=(255, 255, 255))
    # 진행 막대
    py = MY + MH + 26
    d.rounded_rectangle((MX, py, MX + MW, py + 12), 6, fill=(225, 220, 210))
    d.rounded_rectangle((MX, py, MX + int(MW * (i + 1) / len(meta)), py + 12), 6, fill=BLUE)
    # 날짜별 요약
    nd = len(DAYS); dy = py + 40; bw = (MW - (nd - 1) * 12) / nd
    for j, day in enumerate(DAYS):
        dd, ww, st = day[:3]
        lv = day[3] if len(day) > 3 else (2 if RAINY(st) else 0)
        x0 = MX + j * (bw + 12)
        fill = [(255, 255, 255), (236, 246, 254), (66, 151, 222), (0, 110, 231)][lv]
        d.rounded_rectangle((x0, dy, x0 + bw, dy + 150), 16, fill=fill, outline=(205, 200, 190))
        c = (255, 255, 255) if lv >= 2 else INK
        sz = 26 if len(st) < 4 else (22 if len(st) < 6 else 19)
        while d.textlength(st, font=f(FB, sz)) > bw - 10 and sz > 14: sz -= 1
        for k, (s, fn) in enumerate([(dd, f(FB, 34)), (ww, f(FR, 26)), (st, f(FB, sz))]):
            w = d.textlength(s, font=fn); d.text((x0 + (bw - w) / 2, dy + 12 + k * 44), s, font=fn, fill=c)
    # 범례
    ly = dy + 190; x = MX
    for col, name in [((255, 255, 255), '几乎不下 ≤20%'), ((236, 246, 254), '飘点雨 20-40%'), ((66, 151, 222), '有可能 40-70%'), ((0, 110, 231), '很可能 ≥70%')]:
        d.rounded_rectangle((x, ly, x + 30, ly + 30), 6, fill=col, outline=(180, 180, 180))
        d.text((x + 38, ly - 3), name, font=f(FR, 24), fill=INK)
        x += 38 + d.textlength(name, font=f(FR, 24)) + 26
    d.text((MX, H - 70), f'数据来源：韩国气象厅 中期预报（{ISSUED} 发布）· 预报可能会变化', font=f(FR, 26), fill=SUB)
    return im

frames = []
for i, m in enumerate(meta):
    mp = Image.open(os.path.join(SRC, m['file'])).convert('RGB').crop(CROP).resize((MW, MH), Image.LANCZOS)
    frames.append(base(i, mp))

# 장면 사이 부드럽게 (30fps, 한 장 0.4초 = 고정 4장 + 천천히 섞기 8장, 끝 1.5초 멈춤)
ff = imageio_ffmpeg.get_ffmpeg_exe()
p = subprocess.Popen([ff, '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', '30', '-i', '-',
                      '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', '-preset', 'fast', '-movflags', '+faststart', MP4], stdin=subprocess.PIPE)
n = 0
def save(im):
    global n; p.stdin.write(im.tobytes()); n += 1
ease = lambda t: t * t * (3 - 2 * t)
for i, fr in enumerate(frames):
    for _ in range(4): save(fr)
    if i + 1 < len(frames):
        for k in range(1, 9): save(Image.blend(fr, frames[i + 1], ease(k / 9)))
for _ in range(45): save(frames[-1])
p.stdin.close(); p.wait()
frames[len(frames) // 2].save(MP4.replace('.mp4', '_미리보기.png'))
print(n, 'frames ->', MP4)



