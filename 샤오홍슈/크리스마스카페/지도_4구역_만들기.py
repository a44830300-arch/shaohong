# 크리스마스 카페 29곳을 제주 4구역(북부·동부·남부·서부) 지도 4장(1080x1350 SVG)으로 만든다.
# 바탕 = 샤오홍슈/기본지도/제주_동서남북_구역지도.svg (북부·서부 경계만 외도·노형 쪽으로 조금 옮김)
# 좌표 환산식 = 동백지도와 같음: x = 1172.26*경도 - 147889.1, y = -1506.11*위도 + 50612.24
import re, json, os, math
HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.join(HERE, '..', '기본지도', '제주_동서남북_구역지도.svg')
s = open(BASE, encoding='utf-8').read()

# --- 북부/서부 경계 손보기 (제주시 외도·이호·도두를 북부로) ---
s = s.replace('L317.9,156.9 L329.0,149.1 L336.9,147.8 L339.0,180.8 L342.9,236.3', 'L318.0,192.0 L338.0,228.0 L342.9,236.3', 1)
s = s.replace('L342.9,236.3 L339.0,180.8 L336.9,147.8 L349.0', 'L342.9,236.3 L338.0,228.0 L318.0,192.0 L297.9,155.8 L317.9,156.9 L329.0,149.1 L336.9,147.8 L349.0', 1)
s = s.replace('M336.9,147.8 L339.0,180.8 L342.9,236.3', 'M297.9,155.8 L318.0,192.0 L338.0,228.0 L342.9,236.3', 1)

defs = re.search(r'<defs>.*?</defs>', s, re.S).group(0)
regions = {}
for rid in ['서부', '북부', '동부', '남부']:
    m = re.search(r'<path id="%s" d="([^"]+)" fill="url\(#(\w+)\)"' % rid, s)
    regions[rid] = (m.group(1), m.group(2))
border = re.search(r'<path id="구역경계선" d="([^"]+)"([^>]*)/>', s)
mapimg = re.search(r'<g id="지도".*?</g>', s, re.S).group(0)
land = re.search(r'<g id="랜드마크">.*?\n</g>\n<g id="이름표"', s, re.S)
landmarks = land.group(0)[:-len('\n<g id="이름표"')] if land else ''

def pts(d):
    return [tuple(map(float, p.split(','))) for p in re.findall(r'[-\d.]+,[-\d.]+', d)]
def inside(p, poly):
    x, y = p; c = False
    for i in range(len(poly)):
        x1, y1 = poly[i]; x2, y2 = poly[i-1]
        if (y1 > y) != (y2 > y) and x < (x2-x1)*(y-y1)/(y2-y1)+x1: c = not c
    return c
def segdist(p, a, b):
    ax, ay = a; bx, by = b; px, py = p
    dx, dy = bx-ax, by-ay
    t = max(0, min(1, ((px-ax)*dx+(py-ay)*dy)/(dx*dx+dy*dy or 1)))
    return math.hypot(px-ax-t*dx, py-ay-t*dy)
def mindist(p, poly):
    return min(segdist(p, poly[i-1], poly[i]) for i in range(len(poly)))
def clamp(p, poly, margin=5):
    # 바탕 지도 해안선이 단순화돼 바다에 떨어지는 핀은 가장 가까운 육지 안쪽으로 살짝 옮긴다
    if inside(p, poly) and mindist(p, poly) >= margin: return p, False
    best = None
    for r in range(1, 60):
        for k in range(36):
            a = k*math.pi/18
            q = (p[0]+r*math.cos(a), p[1]+r*math.sin(a))
            if inside(q, poly) and mindist(q, poly) >= margin:
                best = q; break
        if best: break
    return best or p, True
def lonlat(lon, lat):
    return (1172.26*lon - 147889.1, -1506.11*lat + 50612.24)

DATA = json.load(open(os.path.join(HERE, '크리스마스카페_29곳.json'), encoding='utf-8'))
PAGES = [
    ('북부', '1/4', '북부 · 제주시내 (공항 주변)'),
    ('동부', '2/4', '동부 · 조천·구좌·성산·표선'),
    ('남부', '3/4', '남부 · 서귀포·남원'),
    ('서부', '4/4', '서부 · 애월·한림·안덕'),
]
FONT = "Noto Sans KR"
def esc(t): return t.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')

W, H = 1080, 1350
for rid, num, title in PAGES:
    cafes = [c for c in DATA if c['region'] == rid]
    poly = pts(regions[rid][0])
    xs = [p[0] for p in poly]; ys = [p[1] for p in poly]
    pad = 22
    cx0, cy0, cx1, cy1 = min(xs)-pad, min(ys)-pad, max(xs)+pad, max(ys)+pad
    if rid == '북부':
        # 제주시내에 카페가 몰려 있어 핀이 있는 시내 쪽만 확대
        pp = [clamp(lonlat(c['lon'], c['lat']), poly)[0] for c in cafes]
        cx0, cy0 = min(p[0] for p in pp)-28, min(p[1] for p in pp)-22
        cx1, cy1 = max(p[0] for p in pp)+40, max(p[1] for p in pp)+40
    rows = math.ceil(len(cafes)/2)
    ENTRY = 104 if rows > 4 else 112
    list_h = rows*ENTRY
    top = 175
    box_w, box_h = 1080, H - top - list_h - 75
    # 상자 비율에 맞춰 잘라 낼 범위를 넓힌다 (지도가 상자를 꽉 채우게)
    bw, bh = cx1-cx0, cy1-cy0
    if bw/bh < box_w/box_h:
        nw = bh*box_w/box_h; cx0 -= (nw-bw)/2; cx1 += (nw-bw)/2
    else:
        nh = bw*box_h/box_w; cy0 -= (nh-bh)/2; cy1 += (nh-bh)/2
    sc = box_w/(cx1-cx0)
    mw, mh = box_w, box_h
    ox, oy = 0, top
    def tp(p): return (ox+(p[0]-cx0)*sc, oy+(p[1]-cy0)*sc)

    o = []
    o.append(f'<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none" xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">')
    o.append(f'<rect id="배경" width="{W}" height="{H}" fill="#FFFFFF"/>')
    o.append(f'<g id="제목" font-family="{FONT}">')
    o.append(f'<text x="60" y="92" font-size="44" font-weight="700" fill="#1A1A1A">제주 크리스마스 카페 {num} · {esc(title.split(" · ")[0])}</text>')
    o.append(f'<text x="60" y="138" font-size="24" font-weight="500" fill="#555555">{esc(title.split(" · ")[1])} · {len(cafes)}곳 · 2026-12-09 기준</text>')
    o.append('</g>')
    # 지도 (구역 잘라 확대)
    o.append(f'<svg id="지도" x="{ox:.1f}" y="{oy:.1f}" width="{mw:.1f}" height="{mh:.1f}" viewBox="{cx0:.1f} {cy0:.1f} {cx1-cx0:.1f} {cy1-cy0:.1f}" overflow="hidden">')
    o.append(defs)
    for r2, (d, g) in regions.items():
        fill = f'url(#{g})' if r2 == rid else '#E4E4E4'
        o.append(f'<path id="구역 {r2}" d="{d}" fill="{fill}"/>')
    o.append(f'<path id="구역경계선" d="{border.group(1)}"{border.group(2)}/>')
    o.append(mapimg)
    o.append('</svg>')
    # 핀
    o.append('<g id="핀">')
    moved = []
    for i, c in enumerate(cafes, 1):
        p0 = lonlat(c['lon'], c['lat'])
        p, mv = clamp(p0, poly)
        if mv: moved.append(c['name'])
        x, y = tp(p)
        o.append(f'<g id="{i}. {esc(c["name"])}">')
        o.append(f'<ellipse cx="{x:.1f}" cy="{y+19:.1f}" rx="13" ry="4" fill="#3A2210" opacity="0.3"/>')
        o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="18" fill="#D62828" stroke="#FFFFFF" stroke-width="3"/>')
        o.append(f'<text x="{x:.1f}" y="{y+7:.1f}" text-anchor="middle" font-family="{FONT}" font-size="20" font-weight="700" fill="#FFFFFF">{i}</text>')
        lw = len(c["name"])*22
        if x+24+lw > W-20:
            o.append(f'<text x="{x-24:.1f}" y="{y+8:.1f}" text-anchor="end" font-family="{FONT}" font-size="22" font-weight="700" fill="#1A1A1A">{esc(c["name"])}</text>')
        else:
            o.append(f'<text x="{x+24:.1f}" y="{y+8:.1f}" font-family="{FONT}" font-size="22" font-weight="700" fill="#1A1A1A">{esc(c["name"])}</text>')
        o.append('</g>')
    o.append('</g>')
    # 정보 목록 (2칸)
    ly = H - list_h - 40
    o.append(f'<g id="카페 정보" font-family="{FONT}">')
    for i, c in enumerate(cafes, 1):
        col = (i-1) // rows; row = (i-1) % rows
        x = 60 + col*500; y = ly + row*ENTRY + 26
        star = ' ⭐' if c.get('event') else ''
        o.append(f'<g id="정보 {i}. {esc(c["name"])}">')
        o.append(f'<circle cx="{x+13}" cy="{y-8}" r="13" fill="#D62828"/>')
        o.append(f'<text x="{x+13}" y="{y-2}" text-anchor="middle" font-size="16" font-weight="700" fill="#FFFFFF">{i}</text>')
        o.append(f'<text x="{x+34}" y="{y}" font-size="23" font-weight="700" fill="#1A1A1A">{esc(c["name"])}{star}</text>')
        o.append(f'<text x="{x+34}" y="{y+27}" font-size="17" font-weight="500" fill="#B3261E">{esc(c["point"])}</text>')
        o.append(f'<text x="{x+34}" y="{y+52}" font-size="16" fill="#444444">시간  {esc(c["hours"])}</text>')
        o.append(f'<text x="{x+34}" y="{y+76}" font-size="16" fill="#444444">주소  {esc(c["addr"])}</text>')
        o.append('</g>')
    o.append('</g>')
    o.append(f'<text id="출처" x="60" y="{H-22}" font-family="{FONT}" font-size="14" fill="#999999">⭐ = 장식만이 아니라 행사(팝업·축제·체험)가 있는 곳 · 영업시간·주소: 네이버 검색 2026-12-09 · 핀은 대략 위치</text>')
    o.append('</svg>')
    fn = os.path.join(HERE, f'크리스마스카페_{num.replace("/", "of")}_{rid}.svg')
    open(fn, 'w', encoding='utf-8').write('\n'.join(o))
    print(rid, len(cafes), '곳 →', os.path.basename(fn), '| 해안 안쪽으로 옮긴 핀:', moved)
