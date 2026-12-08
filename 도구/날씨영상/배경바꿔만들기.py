# 바탕화면 「날씨영상 만들기」 버튼이 실행하는 파일 (2026-12-01)
# 강정준비준이 배경 폴더에 사진을 넣고 버튼을 누르면, 크리링 없이 오늘 날짜 비 영상 4개를 새 배경으로 다시 만든다.
#   배경 폴더: OneDrive\나들로그\샤오홍슈\제주라이브\날씨\배경  (가장 최근에 넣은 사진을 씀)
#   결과:      OneDrive\나들로그\샤오홍슈\제주라이브\날씨\MMDD (요일)\1_제주_비올확률_MMDD.mp4 …
import os, subprocess, sys, traceback
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
HOME = os.path.expanduser('~')
WEATHER = os.path.join(HOME, 'OneDrive', '나들로그', '샤오홍슈', '제주라이브', '날씨')
DATA = os.path.join(HOME, 'AppData', 'Local', '날씨영상자료')
GITBASH = r'C:\Program Files\Git\bin\bash.exe'
YO = '월화수목금토일'

def say(s): print(s, flush=True)

def done(msg, code=0):
    say(msg)
    if not os.environ.get('PREVIEW'): input('\n(엔터를 누르면 창이 닫혀요)')
    sys.exit(code)

say('제주라이브 비 영상 만들기 — 배경 = 배경 폴더에 가장 최근에 넣은 사진')
subprocess.run(['git', '-C', os.path.join(HERE, '..', '..'), 'pull', '-q'])  # 크리링이 고친 최신 도구 받기

os.makedirs(DATA, exist_ok=True)
LOCK = os.path.join(DATA, '만드는중.lock')  # 버튼을 두 번 눌러 영상이 서로 덮어써 깨지지 않게
if os.path.exists(LOCK) and datetime.now().timestamp() - os.path.getmtime(LOCK) < 40 * 60:
    done('이미 영상을 만드는 중이에요. 먼저 열린 까만 창이 끝날 때까지 기다려 주세요.', 1)
open(LOCK, 'w').close()
import atexit; atexit.register(lambda: os.path.exists(LOCK) and os.remove(LOCK))
now = datetime.now()
out = os.path.join(WEATHER, f'{now:%m%d} ({YO[now.weekday()]})')
os.makedirs(out, exist_ok=True)

say('① 기상청 단기예보(시간별 비 올 확률) 받는 중…')
subprocess.run([sys.executable, os.path.join(HERE, 'shrt_fetch.py'), DATA], check=True)

say('② 4일 날씨표(기온·아이콘·강수확률) 받는 중…')
sh = os.path.join(HERE, '..', '..', '.claude', 'skills', 'weather-calendar', 'kma_4days.sh')
r = subprocess.run([GITBASH, sh], capture_output=True, text=True, encoding='utf-8')
if not r.stdout.strip().startswith('{'):
    say(r.stderr); done('날씨표 자료를 못 받았어요. 크리링에게 이 창을 캡처해서 보내 주세요.', 1)
open(os.path.join(DATA, 'days.json'), 'w', encoding='utf-8').write(r.stdout)

# 배경 고르기: 배경 폴더에 가장 최근에 넣은 사진. 한 번 쓴 사진은 영상이 다 만들어지면 휴지통으로 (2026-12-01 요청)
BG_DIR = os.path.join(WEATHER, '배경')
ims = [os.path.join(BG_DIR, n) for n in os.listdir(BG_DIR)] if os.path.isdir(BG_DIR) else []
ims = [p for p in ims if p.lower().endswith(('.png', '.jpg', '.jpeg', '.webp'))]
bg = max(ims, key=lambda p: max(os.path.getctime(p), os.path.getmtime(p))) if ims else os.path.join(HERE, '디자인', '배경_하늘.png')
say('배경 사진: ' + os.path.basename(bg) + ('' if ims else ' (배경 폴더가 비어서 기본 하늘 사진)'))

say('③ 영상 만드는 중… (10분쯤 걸려요. 창을 닫지 마세요)')
subprocess.run([sys.executable, os.path.join(HERE, 'shrt_make.py'), DATA, out], check=True, env=dict(os.environ, BG=bg))

if ims and not os.environ.get('PREVIEW'):  # 쓴 사진은 휴지통으로
    subprocess.run(['powershell', '-NoProfile', '-Command',
                    "Add-Type -AssemblyName Microsoft.VisualBasic; [Microsoft.VisualBasic.FileIO.FileSystem]::DeleteFile($env:USED_BG,'OnlyErrorDialogs','SendToRecycleBin')"],
                   env=dict(os.environ, USED_BG=bg))
    say('쓴 배경 사진은 휴지통으로 옮겼어요: ' + os.path.basename(bg))

if not os.environ.get('PREVIEW'): os.startfile(out)
done('\n✅ 다 됐어요! 영상 저장 위치: ' + out)
