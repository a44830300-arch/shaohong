# -*- coding: utf-8 -*-
"""제주라이브 분실물 속보 카드용: 전날 제주에서 주운 물건(경찰 습득물) 숫자를 센다.

출처: 경찰민원24 「습득물 검색」 (https://minwon24.police.go.kr/cvlcpt/cvlcptAply.do?cvlcptId=MW-201)
  - 습득지역 = 제주특별자치도(LCP000), 습득일자 = 전날 하루
  - 이 페이지가 쓰는 검색 주소(/wisenut/search.do)를 그대로 부른다. 로그인 필요 없음.

쓰는 법:  python 어제_습득물.py            (어제)
          python 어제_습득물.py 2026-12-07 (그날)

결과: OneDrive\\나들로그\\샤오홍슈\\제주라이브\\제주속보\\MMDD (요일) 분실물\\
  - 분실물_숫자.txt : 숫자 정리 + 카드 글(중국어/한국어 뜻)
  - 분실물_숫자.json: 피그마 카드에 넣을 값
주의: 분실자 이름·전화번호 같은 개인정보는 받아도 절대 파일에 적지 않는다.
"""
import json
import sys
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

KST = timezone(timedelta(hours=9))
URL = "https://minwon24.police.go.kr/wisenut/search.do"
OUT_ROOT = Path.home() / "OneDrive" / "나들로그" / "샤오홍슈" / "제주라이브" / "제주속보"
YO = "월화수목금토일"

# 경찰 대분류 → 중국어 / 한국어
CAT = {
    "가방": ("包包", "가방"), "귀금속": ("首饰", "귀금속"), "도서용품": ("书本文具", "책·문구"),
    "서류": ("文件", "서류"), "산업용품": ("工具", "산업용품"), "쇼핑백": ("购物袋", "쇼핑백"),
    "스포츠용품": ("运动用品", "스포츠용품"), "악기": ("乐器", "악기"), "유가증권": ("票券", "유가증권"),
    "의류": ("衣服", "옷"), "자동차": ("汽车用品", "자동차 용품"), "전자기기": ("电子产品", "전자기기"),
    "지갑": ("钱包", "지갑"), "증명서": ("证件", "신분증·면허증·여권"), "컴퓨터": ("电脑", "컴퓨터"),
    "카드": ("银行卡", "카드"), "현금": ("现金", "현금"), "휴대폰": ("手机", "휴대폰"),
    "기타물품": ("其他", "기타"), "유류품": ("遗留物品", "유류품"), "무주물": ("无主物品", "무주물"),
}


def fetch_day(day: datetime):
    ymd = day.strftime("%Y%m%d")
    docs, page = [], 1
    while True:
        body = {
            "query": "", "searchFields": ["_ALL_"], "resultFields": ["_ALL_"],
            "collections": ["FOUND"], "pageStart": page, "pageCount": "100",
            "orderBys": ["DATE/DESC"],
            "subQueries": {
                "MODE": "DETAIL", "SNIPPET_SIZE": "200", "HL_TERM": "",
                "FOUND_FILTER_QUERY": "<PKUP_RGN_SE_CD:match:LCP000>",
                "FOUND_COLLECTION_QUERY": "",
                "START_DATE": ymd + "000000", "END_DATE": ymd + "235959",
            },
        }
        req = urllib.request.Request(
            URL, data=json.dumps(body).encode("utf-8"), method="POST",
            headers={
                "Content-Type": "application/json;charset=utf-8",
                "X-Requested-With": "XMLHttpRequest",
                "Referer": "https://minwon24.police.go.kr/cvlcpt/cvlcptAply.do?cvlcptId=MW-201",
                "User-Agent": "Mozilla/5.0",
            })
        with urllib.request.urlopen(req, timeout=60) as r:
            data = json.loads(r.read().decode("utf-8"))
        found = data["result"]["outputs"]["FOUND"]
        total = found["totalCount"]
        for d in found["documents"]:
            f = d["fields"]
            # 개인정보(분실자명·전화)는 담지 않는다
            docs.append({
                "cat": f.get("PKUP_CMDTY_LCLSF_NM", ""),
                "sub": f.get("PKUP_CMDTY_MCLSF_NM", ""),
                "item": f.get("ITEM_CN", ""),
                "keep": f.get("KPNG_PLC_NM", ""),
                "day": f.get("LOST_CMDTY_PKUP_YMD", ""),
            })
        if len(docs) >= total or not found["documents"]:
            return total, docs
        page += 1


def main():
    now = datetime.now(KST)
    day = datetime.strptime(sys.argv[1], "%Y-%m-%d") if len(sys.argv) > 1 else (now - timedelta(days=1))
    total, docs = fetch_day(day)
    docs = [d for d in docs if d["day"] == day.strftime("%Y-%m-%d")]
    cats = Counter(d["cat"] for d in docs)
    airport = sum(1 for d in docs if "공항" in d["keep"])
    umbrella = sum(1 for d in docs if "우산" in d["item"])
    keeps = Counter(d["keep"] for d in docs).most_common(5)

    top = [(c, n) for c, n in cats.most_common() if c != "기타물품"][:4]
    zh_items = " · ".join(f"{CAT.get(c, (c, c))[0]} {n}件" for c, n in top)
    ko_items = " · ".join(f"{CAT.get(c, (c, c))[1]} {n}건" for c, n in top)
    if total and airport * 2 > total:
        zh_air, ko_air = f"一半以上（{airport}件）是在济州机场捡到的", f"절반 넘게({airport}건) 제주공항에서 주웠어요"
    else:
        zh_air, ko_air = f"其中 {airport}件 是在济州机场捡到的", f"그중 {airport}건은 제주공항에서 주웠어요"

    m, dd = day.month, day.day
    asof = f"{now.month}月{now.day}日 {now:%H:%M}"
    card = {
        "date": f"{m}月{dd}日（昨天）济州拾到的失物",
        "total": f"共 {len(docs)}件",
        "items": zh_items,
        "airport": zh_air,
        "source": f"截至{asof} · 来源：韩国警察厅 拾得物查询",
    }
    ko = {
        "date": f"{m}월 {dd}일 (어제) 제주에서 주운 분실물",
        "total": f"총 {len(docs)}건",
        "items": ko_items,
        "airport": ko_air,
        "source": f"{now.month}월 {now.day}일 {now:%H:%M} 기준 · 출처: 한국 경찰청 습득물 검색",
    }

    folder = OUT_ROOT / f"{now:%m%d} ({YO[now.weekday()]}) 분실물"
    folder.mkdir(parents=True, exist_ok=True)
    lines = [
        f"■ {day:%Y-%m-%d} ({YO[day.weekday()]}) 제주 습득물 — 경찰민원24 습득물 검색 ({now:%m/%d %H:%M} 기준)",
        f"총 {len(docs)}건 (제주국제공항 {airport}건, 우산 {umbrella}건)",
        "",
        "【품목별】",
        *[f"  {c} {n}건" for c, n in cats.most_common()],
        "",
        "【보관 장소 많은 순】",
        *[f"  {k} {n}건" for k, n in keeps],
        "",
        "【카드 글 (중국어)】",
        "济州失物消息", card["date"], card["total"], "主要物品", card["items"], card["airport"],
        "不知道该联系哪里？告诉我你在哪里丢的，我帮你查～", card["source"],
        "",
        "【카드 글 (한국어 뜻)】",
        "제주 분실물 소식", ko["date"], ko["total"], "주요 품목", ko["items"], ko["airport"],
        "어디에 연락할지 모르겠으면 어디서 잃어버렸는지 알려 주세요, 찾아 드릴게요～", ko["source"],
        "",
        "※ 경찰에 들어온 '주운 물건' 숫자예요. 늦게 등록되는 물건이 있어서 오후에 다시 보면 조금 늘 수 있어요.",
    ]
    (folder / "분실물_숫자.txt").write_text("\n".join(lines), encoding="utf-8")
    (folder / "분실물_숫자.json").write_text(json.dumps(
        {"day": day.strftime("%Y-%m-%d"), "total": len(docs), "airport": airport, "umbrella": umbrella,
         "cats": dict(cats), "card_zh": card, "card_ko": ko}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(folder)
    print("\n".join(lines))


if __name__ == "__main__":
    main()
