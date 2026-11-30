# cap.py가 찍은 지도 색을 읽어 날짜별 "비 올 확률"을 말(뉘앙스)로 바꿔 config.json을 만든다.
# 사용: python summary.py <cap 폴더>
import json, os, re, sys
from collections import Counter
from PIL import Image

SRC = sys.argv[1]
meta = json.load(open(os.path.join(SRC, 'meta.json'), encoding='utf-8'))
pts = json.load(open(os.path.join(SRC, 'pts.json')))
issued = json.load(open(os.path.join(SRC, 'issued.json'), encoding='utf-8')).get('issued', '')

# 기상청 강수가능성 범례 색 (비)
LEVEL = {(255, 255, 255): 0, (236, 246, 254): 1, (66, 151, 222): 2, (0, 110, 231): 3}
# 0 거의 없음(20%↓) · 1 조금(20~40%) · 2 보통(40~70%) · 3 높음(70%↑)
WORD = ['几乎不下雨', '可能飘点雨', '有可能下雨', '很可能下雨']
WD = {'월': '周一', '화': '周二', '수': '周三', '목': '周四', '금': '周五', '토': '周六', '일': '周日'}

def near(c):
    return min(LEVEL, key=lambda k: sum((a - b) ** 2 for a, b in zip(k, c)))

days = {}
for m in meta:
    t = re.match(r'\d+\.(\d+)\.(\d+)\((.)\)', m['time'])
    key = (int(t[1]), int(t[2]), t[3])
    im = Image.open(os.path.join(SRC, m['file'])).convert('RGB')
    for a, b in pts.values():
        c = Counter(near(im.getpixel((int(a) + dx, int(b) + dy))) for dx in range(-30, 31, 6) for dy in range(-30, 31, 6))
        lv = LEVEL[c.most_common(1)[0][0]]
        days[key] = max(days.get(key, 0), lv)

keys = sorted(days)
out = []
for mo, d, w in keys:
    lv = days[(mo, d, w)]
    out.append([f'{mo}/{d}', WD[w], WORD[lv], lv])
first, last = keys[0], keys[-1]
rng = f'{first[0]}月{first[1]}日 – {last[0]}月{last[1]}日' if first[0] != last[0] else f'{first[0]}月{first[1]}日 – {last[1]}日'
cfg = {'title': '济州岛 下雨概率', 'range': rng, 'issued': issued, 'days': out}
json.dump(cfg, open(os.path.join(SRC, 'config.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(json.dumps(cfg, ensure_ascii=False))
