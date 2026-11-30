# 기상청 단기예보(동네예보 격자) 강수확률을 받아 제주도 부분만 잘라 저장
# 사용: python shrt_fetch.py OUT폴더 [변수=POP]
import json, os, struct, sys, urllib.request
from datetime import datetime, timedelta
import numpy as np
from compression import zstd

OUT = sys.argv[1]; VAR = sys.argv[2] if len(sys.argv) > 2 else 'POP'
os.makedirs(OUT, exist_ok=True)
B = 'https://www.weather.go.kr/minio/kma-weather/service'
UA = {'User-Agent': 'Mozilla/5.0', 'Referer': 'https://www.weather.go.kr/wnuri-map/html/map.html'}

def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read()

def unbitshuffle(buf, ts):
    n = len(buf) // ts
    n8 = n - n % 8
    a = np.frombuffer(buf[:n8 * ts], np.uint8).reshape(ts * 8, n8 // 8)
    bits = np.unpackbits(a, axis=1, bitorder='little').reshape(ts, 8, n8)
    out = np.packbits(bits.transpose(2, 0, 1), axis=-1, bitorder='little').reshape(n8 * ts)
    return out.tobytes() + buf[n8 * ts:]

def blosc_decode(c):
    ver, vlz, flags, ts = c[0], c[1], c[2], c[3]
    nbytes, bsize, cbytes = struct.unpack('<iii', c[4:16])
    if flags & 0x2:  # memcpy
        return c[16:16 + nbytes]
    nblocks = (nbytes + bsize - 1) // bsize
    starts = struct.unpack(f'<{nblocks}i', c[16:16 + 4 * nblocks])
    out = bytearray()
    for bi, st in enumerate(starts):
        bs = min(bsize, nbytes - bi * bsize)
        ns = 1 if (flags & 0x10) else ts  # 0x10 = 나누지 않음, 아니면 typesize개 줄기로 나눔
        ne = bs // ns
        p = st; blk = bytearray()
        for _ in range(ns):
            cs = struct.unpack('<i', c[p:p + 4])[0]; p += 4
            if cs < 0:  # 같은 값 반복
                blk += bytes([(-cs) & 0xff]) * ne; continue
            blk += c[p:p + cs] if cs == ne else zstd.decompress(c[p:p + cs])
            p += cs
        blk = bytes(blk[:bs])
        if flags & 0x4:
            blk = unbitshuffle(blk, ts)
        elif flags & 0x1:
            blk = np.frombuffer(blk[:bs - bs % ts], np.uint8).reshape(ts, -1).T.tobytes() + blk[bs - bs % ts:]
        out += blk
    return bytes(out)

def arr(store, name, idx, shape):
    raw = blosc_decode(get(f'{store}/{name}/{idx}'))
    return np.frombuffer(raw, '<f8').reshape(shape)

lt = json.loads(get(f'{B}/latest_times.json'))
base = lt['kr_shrt']
store = f'{B}/kr-shrt/DFS_SHRT_GRD_GEMD_HR13_{base}'
meta = json.loads(get(f'{store}/.zmetadata'))['metadata']
nt, ny, nx = meta[f'{VAR}/.zarray']['shape']
cy = meta['lat/.zarray']['chunks'][0]
lat = np.vstack([arr(store, 'lat', f'{i}.0', (cy, nx)) for i in range((ny + cy - 1) // cy)])[:ny]
lon = np.vstack([arr(store, 'lon', f'{i}.0', (cy, nx)) for i in range((ny + cy - 1) // cy)])[:ny]
tunit = meta['time/.zattrs']['units']  # 'hours since 2026-11-30 18:00:00' (UTC)
t0 = datetime.strptime(tunit.split('since ')[1], '%Y-%m-%d %H:%M:%S') + timedelta(hours=9)
tv = range(nt)  # time 칸은 lz4 압축이라 풀지 않음: 값은 0,1,2…시간(1시간 간격)으로 확인함
# 제주도 범위
m = (lat > 32.9) & (lat < 33.75) & (lon > 125.9) & (lon < 127.2)
ys, xs = np.where(m); y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
frames = []
for i in range(nt):
    g = arr(store, VAR, f'{i}.0.0', (ny, nx))[y0:y1, x0:x1]
    frames.append(g)
np.savez_compressed(os.path.join(OUT, f'{VAR}.npz'), data=np.array(frames), lat=lat[y0:y1, x0:x1], lon=lon[y0:y1, x0:x1])
times = [(t0 + timedelta(hours=int(h))).strftime('%Y-%m-%d %H:%M') for h in tv]
issued = (datetime.strptime(base, '%Y%m%d%H%M') + timedelta(hours=9)).strftime('%Y-%m-%d %H:%M')
json.dump({'issued_kst': issued, 'times_kst': times, 'var': VAR}, open(os.path.join(OUT, 'meta.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('발표', issued, '| 칸', y1 - y0, 'x', x1 - x0, '| 시간', len(times), times[0], '~', times[-1])
