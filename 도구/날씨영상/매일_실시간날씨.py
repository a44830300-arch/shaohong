# 제주라이브 매일 「济州明天天气」(제주 내일 날씨) 영상 만들기 (2026-12-08 요청)
# 디자인 = 피그마 "분실물" 파일 node 318:240 (make_old_shrt.py가 그 모양으로 그림)
# 내일~4일 뒤(4일, 2026-12-10 3일→4일. 4번째 날은 단기예보 격자가 없어 중기예보 강수확률로 섬 전체 한 색), 기상청 단기예보 1시간 간격 강수확률 + 날짜 칸(최고/최저 기온·물결)
# 결과: OneDrive\나들로그\샤오홍슈\제주라이브\날씨\MMDD (요일)\
#   제주_실시간날씨_MMDD-MMDD.mp4 · _미리보기.png · _피그마.svg · _요약.json(캡션 쓰기용 숫자)
# 사용: python 매일_실시간날씨.py [시작날짜 YYYY-MM-DD]
import os, subprocess, sys
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
HOME = os.path.expanduser('~')
WEATHER = os.path.join(HOME, 'OneDrive', '나들로그', '샤오홍슈', '제주라이브', '날씨')
DATA = os.path.join(HOME, 'AppData', 'Local', '날씨영상자료_실시간')
GITBASH = r'C:\Program Files\Git\bin\bash.exe'
YO = '월화수목금토일'

start = datetime.strptime(sys.argv[1], '%Y-%m-%d') if len(sys.argv) > 1 else datetime.now() + timedelta(days=1)  # 기본 = 내일부터
end = start + timedelta(days=3)
now = datetime.now()
out = os.path.join(WEATHER, f'{now:%m%d} ({YO[now.weekday()]})')
os.makedirs(out, exist_ok=True); os.makedirs(DATA, exist_ok=True)
for n in ('POP.npz', 'meta.json', 'days.json'):
    p = os.path.join(DATA, n)
    if os.path.exists(p): os.remove(p)
# 지도 바탕(기상청 선 지도)은 바뀌지 않으므로 보관본을 씀 — 기상청 지도 서버가 자주 503으로 막힘
bl = os.path.join(DATA, 'base_line.png')
if not os.path.exists(bl):
    import shutil; shutil.copy(os.path.join(HERE, '디자인', '지도_선_바탕.png'), bl)

print('① 기상청 단기예보(시간별 강수확률) 받는 중…', flush=True)
subprocess.run([sys.executable, os.path.join(HERE, 'shrt_fetch.py'), DATA], check=True)

print('② 지역별 기온(4일 날씨표) 받는 중…', flush=True)
sh = os.path.join(HERE, '..', '..', '.claude', 'skills', 'weather-calendar', 'kma_4days.sh')
r = subprocess.run([GITBASH, sh], capture_output=True, text=True, encoding='utf-8', env={**os.environ, 'KMA_DAYS': '5'})
if r.stdout.strip().startswith('{'):
    open(os.path.join(DATA, 'days.json'), 'w', encoding='utf-8').write(r.stdout)
else:
    print('기온 자료를 못 받음(영상은 기온 없이 만듦):', r.stderr[-500:], flush=True)

mp4 = os.path.join(out, f'제주_실시간날씨_{start:%m%d}-{end:%m%d}.mp4')
print('③ 영상 만드는 중…', flush=True)
subprocess.run([sys.executable, os.path.join(HERE, 'make_old_shrt.py'), DATA, mp4, f'{start:%Y-%m-%d}', '1', '4'], check=True)
print('완료:', mp4, flush=True)
