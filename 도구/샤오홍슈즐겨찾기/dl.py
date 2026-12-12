import json, os, sys, re, urllib.request, concurrent.futures as cf

src, out = sys.argv[1], sys.argv[2]
data = json.load(open(src, encoding='utf-8'))
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131 Safari/537.36'

def safe(s, n=40):
    s = re.sub(r'[\\/:*?"<>|\r\n\t]', ' ', s or '').strip()
    s = re.sub(r'\s+', ' ', s)
    return (s[:n] or '제목없음').rstrip('. ')

def get(url, path):
    if os.path.exists(path) and os.path.getsize(path) > 1000:
        return True
    url = url.replace('http://', 'https://', 1)
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Referer': 'https://www.rednote.com/'})
    try:
        with urllib.request.urlopen(req, timeout=60) as r, open(path, 'wb') as f:
            f.write(r.read())
        return True
    except Exception as e:
        print('FAIL', path, e)
        return False

jobs = []
for d in data:
    folder = os.path.join(out, d['cat'], f"{d['num']:03d}_{safe(d.get('title') or d.get('listTitle'))}")
    d['folder'] = folder
    os.makedirs(folder, exist_ok=True)
    for i, u in enumerate(d.get('imgs') or [], 1):
        jobs.append((u, os.path.join(folder, f'{i:02d}.jpg')))
    if d.get('video'):
        jobs.append((d['video'], os.path.join(folder, 'video.mp4')))
    with open(os.path.join(folder, '글.txt'), 'w', encoding='utf-8') as f:
        f.write(f"제목: {d.get('title') or d.get('listTitle')}\n작성자: {d.get('author') or d.get('listAuthor')}\n")
        f.write(f"분류: {d['cat']}\n좋아요 {d.get('likes')} · 저장 {d.get('collects')} · IP {d.get('ip')}\n")
        f.write(f"링크: https://www.rednote.com/explore/{d['id']}\n태그: {' '.join('#'+t for t in d.get('tags') or [])}\n\n")
        f.write(d.get('desc') or '')

with cf.ThreadPoolExecutor(8) as ex:
    res = list(ex.map(lambda j: get(*j), jobs))
print('files', len(jobs), 'ok', sum(res))
