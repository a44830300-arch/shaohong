# 제주 빈티지샵 지도 (인스타 저장글 7개 종합, 2026-12-09). 위치는 동네 기준 대략.
import re
base=open('../동백지도/동백지도_명소12곳.svg',encoding='utf-8').read()
head=base[:base.index('<g id="핀">')]
defs=base[base.index('<defs>'):]
# 이름, 글 수, 위도, 경도
S=[
("소모소",4,33.2490,126.5640),("금티지",4,33.2580,126.4980),
("캡퍼룸",3,33.4600,126.3700),("시로 SHIRO",3,33.2620,126.6090),
("그로울",3,33.4300,126.3330),("제주창고",3,33.5230,126.8560),
("핸즈투핸즈",3,33.5080,126.5300),("카키테아노",3,33.5480,126.8020),
("묵티",3,33.4600,126.9300),("빈티지락",3,33.5560,126.7960),
("더후드",2,33.5130,126.5230),("배호배호",2,33.5110,126.5310),
("레이커하우스",2,33.5140,126.5210),("투스노스 제주",2,33.5120,126.5180),
("옴니피플 제주USA",2,33.5130,126.5270),("에브리바디 빈티지",2,33.5040,126.5330),
("바테카삐",2,33.4460,126.3480),("구옥",2,33.4420,126.3520),
("아날로그타운",2,33.5100,126.8900),("남쪽제비",2,33.2460,126.5680),
("보미다",2,33.2560,126.5320),
("타틸",1,33.5020,126.5270),("그린패런츠빈티지",1,33.5150,126.5260),
("이트아트",1,33.5160,126.5240),("오렌지 건",1,33.5060,126.5240),
("수박빈티지",1,33.5100,126.5360),("유에서유",1,33.4630,126.3150),
("카페코랫",1,33.4620,126.3240),("빈티지칵티",1,33.4580,126.3300),
("애월웨이브",1,33.4640,126.3200),("오스크",1,33.3920,126.2410),
("로그먼트제주",1,33.3890,126.2300),("제주곶집",1,33.5400,126.8300),
("쿠아이",1,33.5350,126.8500),("만물상",1,33.4800,126.9000),
("잼빈티지",1,33.5430,126.6700),("티아이지아이",1,33.4200,126.8600),
("한라빈티지",1,33.2520,126.5600),("벤더마켓",1,33.2500,126.5700),
("빈티지어게인",1,33.2540,126.5500),("인디고트리",1,33.2470,126.5550),
("쉘터",1,33.2510,126.5760),("키키",1,33.2800,126.7200),
]
COL={4:"#D9480F",3:"#D9480F",2:"#E8A317",1:"#8B5E3C"}
SC={4:0.5,3:0.5,2:0.42,1:0.36}
pins=[];labels=[]
for i,(n,c,la,lo) in enumerate(S,1):
    x=1172.26*lo-147889.1; y=-1506.11*la+50612.24; k=SC[c]
    tx,ty=x-32*k,y-84*k
    pins.append(f'<g id="{i}. {n}" transform="translate({tx:.1f} {ty:.1f}) scale({k})">'
     f'<ellipse cx="32" cy="84" rx="12" ry="3.6" fill="#3A2210" opacity="0.3"/>'
     f'<path d="M32 84 C26 70 6 54 6 30 A26 26 0 1 1 58 30 C58 54 38 70 32 84 Z" fill="{COL[c]}" stroke="#FFFFFF" stroke-width="2"/>'
     f'<circle cx="32" cy="30" r="17" fill="#FFFFFF"/>'
     f'<path d="M24 20 L28 18 Q32 22 36 18 L40 20 L45 26 L41 29 L39 27 L39 42 L25 42 L25 27 L23 29 L19 26 Z" fill="{COL[c]}"/></g>')
    fs=13 if c>=3 else 11
    if (126.515<=lo<=126.538 and 33.5<=la<=33.518) or (126.528<=lo<=126.58 and 33.244<=la<=33.26): continue
    labels.append(f'<text id="이름표 {i}. {n}" x="{x:.1f}" y="{y+12:.1f}" text-anchor="middle" font-family="Pretendard, Noto Sans KR, Malgun Gothic, sans-serif" font-size="{fs}" font-weight="700" fill="#3A2210">{n}</text>')
title='<text id="제목" x="20" y="38" font-family="Pretendard, Noto Sans KR, Malgun Gothic, sans-serif" font-size="24" font-weight="800" fill="#3A2210">제주 빈티지샵 지도 · 43곳</text>'
leg=('<g id="범례" font-family="Pretendard, Noto Sans KR, Malgun Gothic, sans-serif" font-size="12" font-weight="600" fill="#3A2210">'
 '<circle cx="560" cy="30" r="6" fill="#D9480F"/><text x="570" y="34">3~4개 글 추천</text>'
 '<circle cx="680" cy="30" r="6" fill="#E8A317"/><text x="690" y="34">2개 글</text>'
 '<circle cx="760" cy="30" r="6" fill="#8B5E3C"/><text x="770" y="34">1개 글</text></g>')
def P(x,y,k,c,idn):
    tx,ty=x-32*k,y-84*k
    return (f'<g id="{idn}" transform="translate({tx:.1f} {ty:.1f}) scale({k})">'
     f'<ellipse cx="32" cy="84" rx="12" ry="3.6" fill="#3A2210" opacity="0.3"/>'
     f'<path d="M32 84 C26 70 6 54 6 30 A26 26 0 1 1 58 30 C58 54 38 70 32 84 Z" fill="{COL[c]}" stroke="#FFFFFF" stroke-width="2"/>'
     f'<circle cx="32" cy="30" r="17" fill="#FFFFFF"/>'
     f'<path d="M24 20 L28 18 Q32 22 36 18 L40 20 L45 26 L41 29 L39 27 L39 42 L25 42 L25 27 L23 29 L19 26 Z" fill="{COL[c]}"/></g>')
def inset(name,lo0,lo1,la0,la1,bx,by,bw,bh):
    x0=1172.26*lo0-147889.1; x1=1172.26*lo1-147889.1
    y0=-1506.11*la1+50612.24; y1=-1506.11*la0+50612.24
    k=min((bw-40)/(x1-x0),(bh-50)/(y1-y0))
    g=[f'<g id="확대 {name}"><rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="10" fill="#FFF8EE" stroke="#8B5E3C" stroke-width="1.5" stroke-dasharray="5 4"/>',
       f'<text x="{bx+12}" y="{by+22}" font-family="Pretendard, Noto Sans KR, Malgun Gothic, sans-serif" font-size="14" font-weight="800" fill="#8B5E3C">🔍 {name} 확대</text>']
    for i,(n,c,la,lo) in enumerate(S,1):
        if lo0<=lo<=lo1 and la0<=la<=la1:
            x=1172.26*lo-147889.1; y=-1506.11*la+50612.24
            X=bx+20+(x-x0)*k; Y=by+40+(y-y0)*k
            g.append(P(X,Y,0.45,c,f"확대 {n}"))
            g.append(f'<text x="{X:.1f}" y="{Y+13:.1f}" text-anchor="middle" font-family="Pretendard, Noto Sans KR, Malgun Gothic, sans-serif" font-size="12" font-weight="700" fill="#3A2210">{n}</text>')
    g.append('</g>'); return ''.join(g)
ins=inset('제주시 원도심',126.515,126.538,33.500,33.518,250,165,330,155)+inset('서귀포 시내',126.528,126.580,33.244,33.260,250,330,420,150)
out=head+title+leg+ins+'<g id="핀">'+''.join(pins)+'</g>\n<g id="이름표">'+'\n'.join(labels)+'</g>\n'+defs
open('제주_빈티지샵_지도.svg','w',encoding='utf-8').write(out)
print(len(S))
