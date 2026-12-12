# 할일판 앱 만들기: 작업목록.html(샤오홍슈) + ../할일판2/index.html(스케줄) + 축제날짜.html(축제) + 예약표.html(⏰ 예약) → 할일판앱.html
# (탭 4개, 2026-12-01 축제 탭 · 2026-12-08 예약표 탭 추가 — 예약표는 예약목록.json을 SEED로 넣음)
# 스케줄·축제 페이지는 shadow DOM 안에 넣어 글씨체·색·아이디가 서로 섞이지 않게 한다.
import re, pathlib
D = pathlib.Path(__file__).parent
p1 = (D / "작업목록.html").read_text(encoding="utf-8")
p2 = (D.parent / "할일판2" / "index.html").read_text(encoding="utf-8")

def embed(page):
    css = re.search(r"<style>(.*?)</style>", page, re.S).group(1)
    css = css.replace(':root:not([data-theme="light"])', ":host").replace(':root[data-theme="dark"]', ':host([data-theme="dark"])').replace(":root", ":host")
    css = re.sub(r"(?m)^body \{", ":host {", css)
    css = "*, *::before, *::after { box-sizing: border-box; }\n:host { display: block; min-height: 100vh; }\n[hidden] { display: none !important; }\n" + css
    html = re.search(r"</style>(.*?)<script>", page, re.S).group(1).strip()
    js = re.search(r"<script>(.*?)</script>", page, re.S).group(1)
    js = re.sub(r"(?m)^const ROOT = document;.*\n", "", js, count=1)  # 따로 열 때만 쓰는 줄은 뺌 (앱에서는 그림자 화면 ROOT)
    js = js.replace("document.getElementById(", "ROOT.getElementById(").replace("document.querySelector", "ROOT.querySelector")
    return css, html, js
css2, html2, js2 = embed(p2)
css3, html3, js3 = embed((D / "축제날짜.html").read_text(encoding="utf-8"))
seed_path = D / "예약목록.json"
seed = seed_path.read_text(encoding="utf-8") if seed_path.exists() else "null"
css4, html4, js4 = embed((D / "예약표.html").read_text(encoding="utf-8").replace("/*SEED*/null", "(" + seed.strip() + ")"))
css5, html5, js5 = embed((D / "용돈기입장.html").read_text(encoding="utf-8"))  # 💰 2026-12-12 (돈 자료는 넣지 않음)
fonts = "https://fonts.googleapis.com/css2?family=Gaegu:wght@400;700&family=IBM+Plex+Sans+KR:wght@400;500;600;700&family=IBM+Plex+Mono:wght@500&display=swap"

shell_css = """
/* ── 앱 탭 (2026-11-28: 스케줄표 + 샤오홍슈 작업목록을 한 앱 두 페이지로) ── */
body { padding-bottom: calc(64px + env(safe-area-inset-bottom, 0px)); }
body:not([data-tab="xhs"]) > .wrap, body:not([data-tab="xhs"]) > .toast { display: none !important; }
body:not([data-tab="schedule"]) > #schedule-app, body:not([data-tab="fest"]) > #fest-app, body:not([data-tab="sched"]) > #sched-app, body:not([data-tab="money"]) > #money-app { display: none; }
.apptabs { position: fixed; left: 0; right: 0; bottom: 0; z-index: 50; display: flex; justify-content: center; gap: 6px;
  padding: 6px max(16px, env(safe-area-inset-left, 0px)) calc(6px + env(safe-area-inset-bottom, 0px));
  background: var(--surface); border-top: 1px solid var(--line); }
.apptabs button { flex: 1; max-width: 220px; display: flex; flex-direction: column; align-items: center; gap: 1px;
  padding: 6px 8px; border: 0; border-radius: 10px; background: transparent; color: var(--muted);
  font: 600 13px/1.2 var(--font-body); cursor: pointer; }
.apptabs button span { font-size: 20px; line-height: 1; }
.apptabs button[aria-selected="true"] { background: var(--accent-soft); color: var(--accent); }
.toast { bottom: calc(76px + env(safe-area-inset-bottom, 0px)) !important; }
@media print { .apptabs { display: none; } }
"""
shell_html = """
<div id="schedule-app"></div>
<div id="fest-app"></div>
<div id="sched-app"></div>
<div id="money-app"></div>
<nav class="apptabs" role="tablist" aria-label="페이지">
  <button type="button" role="tab" data-tab="schedule"><span>🗓️</span>스케줄</button>
  <button type="button" role="tab" data-tab="xhs"><span>📮</span>샤오홍슈 작업목록</button>
  <button type="button" role="tab" data-tab="fest"><span>🎪</span>축제 날짜</button>
  <button type="button" role="tab" data-tab="sched"><span>⏰</span>예약표</button>
  <button type="button" role="tab" data-tab="money"><span>💰</span>용돈기입장</button>
</nav>
<script>
/* 스케줄 페이지 (원본 할일판2/index.html) */
(() => {
const HOST = document.getElementById("schedule-app");
const ROOT = HOST.attachShadow({ mode: "open" });
ROOT.innerHTML = %s + %s;
%s
})();
/* 축제 날짜 페이지 (원본 할일판/축제날짜.html, 2026-12-01) */
(() => {
const HOST = document.getElementById("fest-app");
const ROOT = HOST.attachShadow({ mode: "open" });
ROOT.innerHTML = %s + %s;
%s
})();
/* ⏰ 예약표 페이지 (원본 할일판/예약표.html, 2026-12-08) */
(() => {
const HOST = document.getElementById("sched-app");
const ROOT = HOST.attachShadow({ mode: "open" });
ROOT.innerHTML = %s + %s;
%s
})();
/* 💰 용돈기입장 페이지 (원본 할일판/용돈기입장.html, 2026-12-12) */
(() => {
const HOST = document.getElementById("money-app");
const ROOT = HOST.attachShadow({ mode: "open" });
ROOT.innerHTML = %s + %s;
%s
})();
/* 탭 넘기기: 마지막으로 본 탭을 기억 (이 기기에만) */
(() => {
  const tabs = document.querySelectorAll(".apptabs button");
  const show = (t) => {
    document.body.dataset.tab = t;
    tabs.forEach((b) => b.setAttribute("aria-selected", String(b.dataset.tab === t)));
    try { localStorage.setItem("app-tab", t); } catch {}
    document.title = t === "schedule" ? "스케줄표" : t === "fest" ? "축제 날짜" : t === "sched" ? "예약표" : t === "money" ? "용돈기입장" : "샤오홍슈 작업목록";
    window.scrollTo(0, 0);
    if (t === "schedule") requestAnimationFrame(() => window.dispatchEvent(new Event("resize")));
  };
  const TABS = ["schedule", "xhs", "fest", "sched", "money"];  // 💰 용돈기입장 맨 오른쪽 (2026-12-12)  // 🎪 축제 탭 다음에 ⏰ 예약표 (2026-12-08)
  let t = TABS.includes(location.hash.slice(1)) ? location.hash.slice(1) : null;
  if (!t) { try { t = localStorage.getItem("app-tab"); } catch {} }
  show(TABS.includes(t) ? t : "schedule");
  tabs.forEach((b) => b.addEventListener("click", () => show(b.dataset.tab)));
})();
</script>
"""
import json
shell_html = shell_html % (json.dumps("<style>" + css2 + "</style>").replace("<", "\u003c"),
                           json.dumps(html2).replace("<", "\u003c"), js2, json.dumps("<style>" + css3 + "</style>"), json.dumps(html3), js3,
                           json.dumps("<style>" + css4 + "</style>"), json.dumps(html4), js4,
                           json.dumps("<style>" + css5 + "</style>"), json.dumps(html5), js5)
out = p1.replace("<title>샤오홍슈 작업목록</title>", "<title>크리링 노트</title>")
out = re.sub(r'<link rel="stylesheet" href="[^"]+">', f'<link rel="stylesheet" href="{fonts}">', out, count=1)
out = out.replace("</style>", shell_css + "</style>", 1)
i = out.rindex("</body>")
out = out[:i] + shell_html + out[i:]
(D / "할일판앱.html").write_text(out, encoding="utf-8")
print("ok", len(out))
