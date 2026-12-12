# 용돈기입장에 이어 적고 합계·남은 돈을 다시 계산한다 (수식 대신 계산한 숫자를 넣음 → 휴대폰 미리보기에서도 보임).
# 사용: python 적기.py 2026-12 폴더 [넣을것.json]
# 넣을것.json = {"start": 시작잔액(처음 한 번), "checked": "2026-12-10 23:00", "rows": [
#   {"at":"2026-12-10 12:30","what":"점심","kind":"식비","in":0,"out":9000,"pay":"체크카드","memo":""}]}
# 환불은 out을 음수로. kind 카드값·계좌이동은 쓴 돈·들어온 돈에서 빠진다. pay 신용카드·현금·카카오페이머니·탐나는전은 통장 잔액에서 안 빠진다.
# 같은 시각·내용·금액·결제 방법이 이미 있으면 건너뛴다. 파일의 줄은 강정준비준이 고친 그대로 읽는다.
import sys, json, pathlib, datetime
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

ym, folder = sys.argv[1], pathlib.Path(sys.argv[2])
new = json.loads(pathlib.Path(sys.argv[3]).read_text(encoding="utf-8")) if len(sys.argv) > 3 else {}
out = folder / f"용돈기입장_{ym}.xlsx"
HEAD = ["날짜", "내용", "종류", "들어온 돈", "나간 돈", "결제 방법", "남은 돈", "메모"]
WIDTH = [17, 26, 12, 13, 13, 12, 14, 30]
FIRST = 9
SKIP = ("카드값", "계좌이동")

def when(v):
    return v if isinstance(v, datetime.datetime) else datetime.datetime.strptime(v, "%Y-%m-%d %H:%M")

start = checked = None; rows = []
if out.exists():
    ws = load_workbook(out).active
    start, checked = ws["B2"].value, ws["B6"].value
    start = start if isinstance(start, (int, float)) else None
    for r in ws.iter_rows(min_row=FIRST, max_col=8, values_only=True):
        if any(v not in (None, "") for v in r):
            rows.append([r[0], r[1], r[2], r[3] or 0, r[4] or 0, r[5], r[7]])
if new.get("start") is not None:
    start = new["start"]
checked = new.get("checked", checked)
key = lambda r: (str(r[0]), r[1], r[3], r[4], r[5])
seen = {key(r) for r in rows}; added = skipped = 0
for n in new.get("rows", []):
    r = [when(n["at"]), n["what"], n["kind"], n.get("in", 0), n.get("out", 0), n["pay"], n.get("memo") or None]
    assert r[0].strftime("%Y-%m") == ym, f"다른 달: {n}"
    if key(r) in seen: skipped += 1; continue
    rows.append(r); added += 1
rows.sort(key=lambda r: r[0] if isinstance(r[0], datetime.datetime) else datetime.datetime.max)

wb = Workbook(); ws = wb.active; ws.title = "용돈기입장"
font = lambda **k: Font(name="맑은 고딕", **k)
ws["A1"] = f"{int(ym[:4])}년 {int(ym[5:])}월 용돈기입장"; ws["A1"].font = font(size=16, bold=True)
bal = start; line = Border(bottom=Side(style="thin", color="DDDDDD"))
for i, r in enumerate(rows, FIRST):
    if bal is not None:
        bal += r[3] - (0 if r[5] in ("신용카드", "현금", "카카오페이머니", "탐나는전") else r[4])
    for c, v in enumerate([r[0], r[1], r[2], r[3] or None, r[4] or None, r[5], bal, r[6]], 1):
        x = ws.cell(i, c, v); x.font = font(); x.border = line
        if c in (4, 5, 7): x.number_format = "#,##0"
    ws.cell(i, 1).number_format = "m/d hh:mm"
income = sum(r[3] for r in rows if r[2] not in SKIP); spent = sum(r[4] for r in rows if r[2] not in SKIP)
for i, (k, v) in enumerate([("시작 잔액", start), ("들어온 돈", income), ("쓴 돈", spent), ("남은 돈 (통장)", bal), ("마지막 확인", checked)], 2):
    ws.cell(i, 1, k).font = font(bold=True)
    x = ws.cell(i, 2, "아직 모름" if v is None and i != 6 else v); x.font = font(bold=True); x.number_format = '#,##0"원"'; x.alignment = Alignment(horizontal="right")
for c, (h, w) in enumerate(zip(HEAD, WIDTH), 1):
    x = ws.cell(FIRST - 1, c, h); x.font = font(bold=True, color="FFFFFF"); x.fill = PatternFill("solid", fgColor="2F6B4F")
    x.alignment = Alignment(horizontal="center"); ws.column_dimensions[x.column_letter].width = w
ws.freeze_panes = f"A{FIRST}"; ws.sheet_view.showGridLines = False
folder.mkdir(parents=True, exist_ok=True); wb.save(out)
print(json.dumps({"파일": str(out), "새로 적음": added, "이미 있음": skipped, "들어온 돈": income, "쓴 돈": spent, "남은 돈": bal}, ensure_ascii=False))
