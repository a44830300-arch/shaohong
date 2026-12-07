import json, os, re, subprocess, sys
from PIL import Image, ImageDraw, ImageFont
import imageio_ffmpeg

SRC = sys.argv[1]; OUTDIR = sys.argv[2]; MP4 = sys.argv[3]
os.makedirs(OUTDIR, exist_ok=True)
for f in os.listdir(OUTDIR):
    os.remove(os.path.join(OUTDIR, f))
meta = json.load(open(os.path.join(SRC, 'meta.json'), encoding='utf-8'))
PT = json.load(open(os.path.join(SRC, 'pts.json')))
# 옛 모양(11/30 첫 영상) 그대로 + 날짜·요약은 summary.py가 만든 config.json에서 읽음
CFG = json.load(open(os.path.join(SRC, 'config.json'), encoding='utf-8'))
ST = ['无雨', '小概率', '有雨', '有雨']
DAYS = [(d[0], d[1], ST[d[3]], d[3]) for d in CFG['days']]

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
    d.text((MX, 70), '济州岛 降水预报', font=f(FB, 64), fill=INK)
    d.text((MX, 160), f"{CFG['range']} · 每3~6小时一张", font=f(FR, 34), fill=SUB)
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
    for j, (dd, ww, st, lv) in enumerate(DAYS):
        x0 = MX + j * (bw + 12); rain = lv >= 2
        d.rounded_rectangle((x0, dy, x0 + bw, dy + 150), 16, fill=(66, 151, 222) if rain else (255, 255, 255), outline=(205, 200, 190))
        c = (255, 255, 255) if rain else INK
        for k, (s, fn) in enumerate([(dd, f(FB, 34)), (ww, f(FR, 26)), (st, f(FB, 26 if len(st) < 4 else 21))]):
            w = d.textlength(s, font=fn); d.text((x0 + (bw - w) / 2, dy + 12 + k * 44), s, font=fn, fill=c)
    # 범례
    ly = dy + 190; x = MX
    for col, name in [((255, 255, 255), '几乎不下'), ((236, 246, 254), '小概率'), ((66, 151, 222), '可能下雨'), ((0, 110, 231), '很可能下雨')]:
        d.rounded_rectangle((x, ly, x + 34, ly + 34), 6, fill=col, outline=(180, 180, 180))
        d.text((x + 46, ly - 4), name, font=f(FR, 32), fill=INK)
        x += 46 + d.textlength(name, font=f(FR, 32)) + 44
    d.text((MX, H - 70), f"数据来源：韩国气象厅 中期预报（{CFG['issued']} 发布）· 预报可能会变化", font=f(FR, 26), fill=SUB)
    return im

frames = []
for i, m in enumerate(meta):
    mp = Image.open(os.path.join(SRC, m['file'])).convert('RGB').crop(CROP).resize((MW, MH), Image.LANCZOS)
    frames.append(base(i, mp))

# 장면 사이 부드럽게 (한 장 0.6초 = 고정 4장 + 섞기 2장, 10fps)
n = 0
def save(im):
    global n; im.save(os.path.join(OUTDIR, f'v{n:04d}.png')); n += 1
for i, fr in enumerate(frames):
    for _ in range(4): save(fr)
    if i + 1 < len(frames):
        for a in (1/3, 2/3): save(Image.blend(fr, frames[i + 1], a))
for _ in range(15): save(frames[-1])

ff = imageio_ffmpeg.get_ffmpeg_exe()
subprocess.run([ff, '-y', '-loglevel', 'error', '-framerate', '10', '-i', os.path.join(OUTDIR, 'v%04d.png'),
                '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', '-r', '30', '-movflags', '+faststart', MP4], check=True)
frames[len(frames) // 2].save(MP4.replace('.mp4', '_미리보기.png'))
print(n, 'frames ->', MP4)



