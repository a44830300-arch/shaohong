# 비짓제주 새 축제 → 할일판 🎪 축제 날짜 탭 (2026-12-01 요청, 매주 일·목 자동)
# 비짓제주 "축제·행사" 목록(이번 달 + 다음 달)에서 아직 안 본 축제를 "새 축제 후보"(isNew)로 넣는다.
# 강정준비준이 앱에서 "갈래요"(남기기) / "안 갈래요"(지우기)를 고른다. 한 번 보여 준 축제는 fest/vj-seen에 적어 다시 안 넣는다.
# 이미 있는 축제(강정준비준이 넣은 것)와 같은 축제면 새로 넣지 않고, 비어 있는 홈페이지 링크·지도 위치만 채운다.
#
# 쓰는 법: python 할일판/비짓제주_축제.py <작업폴더>
#   작업폴더/claude_in/fest/list.json, vj-seen.json   ← claude.ai 앱 저장 칸 (ArtifactData get out_dir)
#   작업폴더/kv_in/list.json, vj-seen.json            ← 독립 앱 KV (wrangler kv key get board/fest-list, board/fest-vj-seen)
# 만드는 것:
#   작업폴더/claude_out/list.json, vj-seen.json, p-<id>.json (새 포스터)  → ArtifactData batch (fest/<파일 이름>)
#   작업폴더/kv_bulk.json                                                   → wrangler kv bulk put
#   작업폴더/report.txt                                                     → 새로 넣은 축제 목록 (알림용)
import sys, json, re, io, base64, datetime, pathlib, urllib.request, urllib.parse, time

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130 Safari/537.36"
LIST_API = "https://api.visitjeju.net/api/contents/list?_siteId=jejuavj&locale=kr&device=pc&sorting=likecnt+desc&year={y}&month={m}&festivalcontents=y&contentscd=c5&pageSize=100&page={p}&state=all"
DETAIL = "https://www.visitjeju.net/kr/detail/view?contentsid={id}"
SKIP_WORDS = ("온라인", "지원사업")  # 직접 가 볼 수 없는 것

def get(url, headers=None, binary=False):
    h = {"User-Agent": UA, **(headers or {})}
    for k in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=30) as r:
                b = r.read()
                return b if binary else b.decode("utf-8", "replace")
        except Exception:
            if k == 2: raise
            time.sleep(2)

def vj_list(today):
    out = {}
    y, m = today.year, today.month
    for _ in range(2):  # 이번 달 + 다음 달
        p = 1
        while True:
            d = json.loads(get(LIST_API.format(y=y, m=m, p=p), {"Origin": "https://www.visitjeju.net", "Referer": "https://www.visitjeju.net/kr/festival/list"}))
            for it in d.get("items") or []: out[it["contentsid"]] = it
            if p >= int(d.get("pageCount") or 1): break
            p += 1
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out

def vj_detail(cid):
    """상세 페이지에서 홈페이지 링크·소개글 찾기"""
    try:
        s = get(DETAIL.format(id=cid))
        arr = json.loads(re.search(r'id="__NUXT_DATA__"[^>]*>(.*?)</script>', s, re.S).group(1))
    except Exception:
        return {}
    val = lambda i: arr[i] if isinstance(i, int) and 0 <= i < len(arr) else None
    home, parts = None, []
    for x in arr:
        if isinstance(x, dict) and "homepage" in x and "editordesc" in x:
            home = val(x["homepage"])
            if isinstance(val(x["editordesc"]), str): parts.append(val(x["editordesc"]))
        if isinstance(x, dict) and "body" in x and isinstance(val(x["body"]), str):  # 상세정보 본문
            parts.append(val(x["body"]))
    desc = "\n".join(parts)
    urls = [home.strip()] if isinstance(home, str) and home.strip() else []
    urls += re.findall(r'https?://[^\s"<>\'()（）]+', desc)
    urls = [u.rstrip(".,;)」") for u in urls if not re.search(r"visitjeju\.net|\.(jpg|jpeg|png|gif|webp)(\?|$)", u, re.I)]
    urls = [re.sub(r"[?&]$", "", re.sub(r"(?<=[?&])(fbclid|utm_[a-z]+)=[^&]*&?", "", u.replace("&amp;", "&"))) for u in urls]
    link = urls[0] if urls else ""
    if link and not link.startswith("http"): link = "http://" + link
    text = re.sub(r"<[^>]+>", "\n", desc).replace("&middot;", "·").replace("&nbsp;", " ")
    return {"link": link, "desc": re.sub(r"\n\s*\n+", "\n", text).strip()}

# 위치 좌표가 없을 때 쓰는 동네 가운데 (대략, latApprox 표시)
AREA = {"제주시내": (33.499, 126.531), "애월": (33.443, 126.360), "한림": (33.400, 126.270), "한경": (33.330, 126.200),
        "조천": (33.520, 126.660), "구좌": (33.500, 126.820), "우도": (33.505, 126.952), "추자": (33.955, 126.300),
        "서귀포시내": (33.252, 126.560), "중문": (33.250, 126.415), "안덕": (33.250, 126.330), "대정": (33.230, 126.250),
        "남원": (33.280, 126.700), "표선": (33.330, 126.800), "성산": (33.440, 126.900)}

def poster_data(url):
    from PIL import Image
    im = Image.open(io.BytesIO(get(url, binary=True))).convert("RGB")
    w = min(360, im.width); im = im.resize((w, round(im.height * w / im.width)))
    q = 80
    while True:
        b = io.BytesIO(); im.save(b, "JPEG", quality=q)
        out = "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()
        if len(out) < 90000 or q <= 40: return out
        q -= 10

def ymd(s): return f"{s[:4]}-{s[4:6]}-{s[6:8]}" if s and len(s) >= 8 else ""

def bigrams(s):
    s = re.sub(r"20\d\d|제\s*\d+\s*회|[^0-9a-z가-힣]", "", s.lower())
    return {s[i:i + 2] for i in range(len(s) - 1)}

def same(f, it, fs):
    a, b = bigrams(f.get("name", "")), bigrams(it["title"])
    if not a or not b or len(a & b) / min(len(a), len(b)) < 0.6: return False
    s, e = ymd(fs.get("stday")), ymd(fs.get("fnsday"))
    return not (s and e and (e < f.get("start", "") or s > f.get("end", "9")))

def load(p, key):
    try: d = json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
    except Exception: return None
    if isinstance(d, dict) and "data" in d and isinstance(d["data"], dict) and "exists" in d: d = d["data"]  # KV 기록 모양
    return d.get(key) if isinstance(d, dict) else None

def main(W):
    W = pathlib.Path(W)
    today = datetime.date.today()
    vj = vj_list(today)
    details, posters = {}, {}
    stores = {"claude": (W / "claude_in" / "fest" / "list.json", W / "claude_in" / "fest" / "vj-seen.json"),
              "kv": (W / "kv_in" / "list.json", W / "kv_in" / "vj-seen.json")}
    report = []
    kv_bulk = []
    for name, (lp, sp) in stores.items():
        items = load(lp, "items")
        if items is None:
            report.append(f"[{name}] 저장 칸을 못 읽어서 건너뜀"); continue
        seen = set(load(sp, "ids") or [])
        added, filled = [], []
        for cid, it in vj.items():
            fs = (it.get("festivalcontents") or [{}])[0]
            start, end = ymd(fs.get("stday")), ymd(fs.get("fnsday"))
            if not start or not end or end < today.isoformat(): continue
            lat, lng = it.get("latitude"), it.get("longitude")
            # 이미 있는 축제와 같은 것 → 빈 칸만 채움
            mine = next((f for f in items if f.get("vj") == cid), None) or next((f for f in items if not f.get("vj") and same(f, it, fs)), None)
            if mine is not None:
                ch = False
                if not mine.get("vj"): mine["vj"] = cid; ch = True
                if lat and lng and not mine.get("lat"): mine["lat"], mine["lng"] = lat, lng; ch = True
                if not mine.get("link"):
                    if cid not in details: details[cid] = vj_detail(cid)
                    if details[cid].get("link"): mine["link"] = details[cid]["link"]; ch = True
                if ch: filled.append(mine["name"])
                seen.add(cid); continue
            if cid in seen: continue
            seen.add(cid)
            if any(w in it["title"] for w in SKIP_WORDS): continue
            if cid not in details: details[cid] = vj_detail(cid)
            dt = details[cid]
            fid = "vj" + cid[-6:]
            intro = (it.get("introduction") or "").strip()
            core = intro if intro and intro != it["title"] else (dt.get("desc", "")[:200])
            price = (fs.get("pricetype") or {}).get("label") or ""
            memo = " · ".join(x for x in [price, ("가격 " + str(fs["price"])) if fs.get("price") else "", ("주최 " + str(fs["host"])) if fs.get("host") else "", ("☎ " + str(it["phoneno"])) if it.get("phoneno") else ""] if x)
            t = f"{fs.get('sttime') or ''}~{fs.get('fnstime') or ''}".strip("~")
            f = {"id": fid, "name": it["title"].strip(), "zh": "", "start": start, "end": end, "days": [],
                 "core": core, "place": " ".join(x["label"] for x in [it.get("region1cd") or {}, it.get("region2cd") or {}] if x.get("label")),
                 "addr": (it.get("roadaddress") or it.get("address") or "").replace("제주특별자치도 ", ""), "time": t,
                 "prep": "", "prepBy": "", "memo": memo, "plan": "", "visited": False, "visitedOn": "", "prepDone": False,
                 "link": dt.get("link", ""), "vj": cid, "isNew": True, "addedOn": today.isoformat()}
            if lat and lng: f["lat"], f["lng"] = lat, lng
            elif (it.get("region2cd") or {}).get("label") in AREA:
                f["lat"], f["lng"] = AREA[it["region2cd"]["label"]]; f["latApprox"] = True
            ph = ((it.get("repPhoto") or {}).get("photoid") or {})
            src = ph.get("imgpath") or ph.get("thumbnailpath")
            if src:
                try:
                    if cid not in posters: posters[cid] = poster_data(src)
                    f["poster"] = int(time.time() * 1000)
                except Exception: pass
            items.append(f); added.append(f)
        stamp = int(time.time() * 1000)
        files = {"list": {"items": items}, "vj-seen": {"ids": sorted(seen)}}
        for f in added:
            if f.get("poster"): files["p-" + f["id"]] = {"img": posters[f["vj"]]}
        if name == "claude":
            out = W / "claude_out"; out.mkdir(parents=True, exist_ok=True)
            for k, v in files.items(): (out / f"{k}.json").write_text(json.dumps(v, ensure_ascii=False), encoding="utf-8")
            # ArtifactData batch는 한 번에 1MiB까지 → 포스터를 나눠 올리고, 목록(list·vj-seen)은 맨 마지막 묶음에
            groups, size = [[]], 0
            for k in [k for k in files if k.startswith("p-")]:
                z = (out / f"{k}.json").stat().st_size
                if size + z > 850000 and groups[-1]: groups.append([]); size = 0
                groups[-1].append(k); size += z
            groups[-1] += ["vj-seen", "list"]
            (out / "batches.json").write_text(json.dumps(groups), encoding="utf-8")
        else:
            kv_bulk = [{"key": "board/fest-" + k, "value": json.dumps({"exists": True, "data": v, "v": stamp}, ensure_ascii=False)} for k, v in files.items()]
            (W / "kv_bulk.json").write_text(json.dumps(kv_bulk, ensure_ascii=False), encoding="utf-8")
        report.append(f"[{name}] 새 축제 {len(added)}개, 링크·위치 채움 {len(filled)}개")
        for f in added: report.append(f"  🆕 {f['name']} ({f['start']} ~ {f['end']})")
        for n in filled: report.append(f"  🔗 {n}")
    (W / "report.txt").write_text("\n".join(report), encoding="utf-8")
    print("\n".join(report))

if __name__ == "__main__":
    main(sys.argv[1])
