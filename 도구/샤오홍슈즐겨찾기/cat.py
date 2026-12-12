import json, sys, glob
C = {
 1: '1_제주 여행공략·코스·교통',
 2: '2_제주 맛집·카페·가게',
 3: '3_제주 명소·풍경·사진',
 4: '4_다른 지역 여행 레퍼런스',
 5: '5_디자인·편집·사진보정 레퍼런스',
 6: '6_패션·코디',
 7: '7_감성 일상·다이어리·인테리어',
 8: '8_기타 (이벤트·공부 등)',
}
M = {}
def s(cat, *idx):
    for i in idx: M[i] = C[cat]
s(1, 5,6,7,11,20,26,28,29,32,33,38,41,44,45,46,47,59,94,114,116,120,149,151,210,173,175,179,208,187,196)
s(2, 2,8,14,53,54,55,56,57,83,84,93,102,106,209,197,34)
s(3, 27,30,60,71,85,86,87,107,122,176,195,194)
s(4, 35,36,37,39,40,42,43,58,74,91,96,97,98,100,101,108,128,188,191,192,207,185,203,199,99)
s(5, 9,10,48,51,75,76,77,78,80,81,82,104,110,111,123,124,127,169,182,183,198,202,205,62)
s(6, 0,1,3,12,13,16,17,18,19,21,22,23,31,49,72,88,89,90,92,103,105,174,178,204)
s(7, 15,24,25,50,52,61,64,79,95,96,97,109,112,113,121,125,131,130,134,140,141,142,147,168,170,171,172,177,184,186,189,190,193,200,201,206,63)
s(8, 4,69,70,73,77,109)
s(7, 74)
s(4, 78,102)
s(5, 203)

def cat_of(d):
    o = d['order']
    if o in M: return M[o]
    t = (d.get('title') or '') + ' '.join(d.get('tags') or []) + (d.get('desc') or '')[:80]
    if '济州' in t or 'Jeju' in t or 'jeju' in t or 'JEJU' in t:
        if any(k in t for k in ['美食','咖啡','餐厅','店','cafe','好吃']): return C[2]
        if any(k in t for k in ['攻略','路线','巴士','交通','行程','汉拿山']): return C[1]
        return C[3]
    if any(k in t for k in ['穿搭','outfit','OOTD','ootd']): return C[6]
    if any(k in t for k in ['排版','海报','设计','p图','调色','摄影','拍照']): return C[5]
    if any(k in t for k in ['旅游','旅行','攻略','citywalk']): return C[4]
    if any(k in t for k in ['手帐','plog','审美','家居','日常']): return C[7]
    return C[8]

if __name__ == '__main__':
    files = sys.argv[1:-1]; out = sys.argv[-1]
    data, seen = [], set()
    for f in files:
        for d in json.load(open(f, encoding='utf-8')):
            if d['id'] in seen: continue
            seen.add(d['id']); data.append(d)
    data.sort(key=lambda d: d['order'])
    for d in data:
        d['cat'] = cat_of(d); d['num'] = d['order'] + 1
        d['auto'] = d['order'] not in M
    json.dump(data, open(out, 'w', encoding='utf-8'), ensure_ascii=False)
    from collections import Counter
    print(len(data), Counter(d['cat'] for d in data))
    print('auto:', [(d['order'], (d.get('title') or '')[:15], d['cat'][:2]) for d in data if d['auto']])
