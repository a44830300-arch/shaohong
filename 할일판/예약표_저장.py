# ⏰ 예약표 저장 (2026-12-08 요청: "예약이 너무 많아서 무슨 요일에 어떤 게 있는지 모르겠어 → 요일별 표, 늘어나면 자동으로 추가")
#
# 크리링이 예약 목록(list_scheduled_tasks)을 볼 때마다 이 프로그램이 저절로 돌아서(.claude/settings.json 의 hook)
#   ① 할일판/예약목록.json 에 저장하고  ② 독립 앱 저장 칸(KV board/sched-list)에 올린다.
#   claude.ai 크리링 노트 저장 칸(sched/list)은 크리링이 db_write 로 넣는다(이 프로그램이 알려 줌).
# 예약을 새로 만들거나·고치거나·지우면(create/update/delete) → "목록을 한 번 다시 불러 예약표를 갱신하라"고 크리링에게 알려 준다.
#
# 손으로 돌릴 때: python 할일판/예약표_저장.py 목록.json   (list_scheduled_tasks 결과를 저장한 파일)
import json, sys, pathlib, subprocess, datetime, re

D = pathlib.Path(__file__).resolve().parent
OUT = D / "예약목록.json"
KV_NS = "eb8a4b260a5548c58ca91090f02183d7"
KEEP = ("taskId", "title", "description", "cronExpression", "fireAt", "enabled", "nextRunAt", "lastRunAt")
# 크리링 예약이 아닌데 24시간 도는 감시 (Cloudflare) — 표 맨 아래 "항상" 칸에 보여 줌
EXTRA = [
    {"id": "jeju-alert", "title": "지진·기상특보 알림 + 결항·지연 자료 모으기", "every": "10분마다 (24시간)",
     "desc": "Cloudflare jeju-alert — 휴대폰 알림은 지진·태풍·호우·대설·해일만, 결항·지연은 자료만 모음. https://jeju-alert.todo-board-e5ay.workers.dev"},
]


def say(msg):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": msg}}, ensure_ascii=False))


def find_list(x):
    """도구 결과 안에서 예약 목록(taskId가 든 배열)을 찾아냄 — 결과 모양이 문자열·내용 블록 어느 쪽이어도."""
    if isinstance(x, str):
        s = x.strip()
        if s[:1] in "[{":
            try:
                return find_list(json.loads(s))
            except Exception:
                i = s.find("[")
                if i >= 0:
                    try:
                        return find_list(json.loads(s[i:]))
                    except Exception:
                        return None
        return None
    if isinstance(x, list):
        if x and all(isinstance(t, dict) and "taskId" in t for t in x):
            return x
        for t in x:
            r = find_list(t)
            if r is not None:
                return r
    if isinstance(x, dict):
        for k in ("text", "content", "result", "output", "structuredContent", "tasks"):
            if k in x:
                r = find_list(x[k])
                if r is not None:
                    return r
    return None


def save(tasks):
    items = [{k: t.get(k) for k in KEEP if t.get(k) is not None} for t in tasks]
    data = {"saved": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "items": items, "extra": EXTRA}
    old = None
    if OUT.exists():
        try:
            old = json.loads(OUT.read_text(encoding="utf-8"))
        except Exception:
            pass
    strip = lambda d: [{k: v for k, v in i.items() if k not in ("nextRunAt", "lastRunAt")} for i in (d or {}).get("items", [])]
    changed = old is None or strip(old) != strip(data)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    # 독립 앱 저장 칸에 올림 (앱의 /api/db 와 같은 모양)
    kv_ok = False
    try:
        tmp = D / ".예약표_kv.json"
        tmp.write_text(json.dumps({"exists": True, "data": data, "v": int(datetime.datetime.now().timestamp() * 1000)}, ensure_ascii=False), encoding="utf-8")
        r = subprocess.run(f'npx wrangler kv key put "board/sched-list" --path "{tmp}" --namespace-id={KV_NS} --remote',
                           cwd=D.parent / "할일판독립", shell=True, capture_output=True, timeout=90)
        kv_ok = r.returncode == 0
        tmp.unlink(missing_ok=True)
    except Exception:
        pass
    return data, changed, kv_ok


def main():
    if len(sys.argv) > 1:  # 손으로 돌릴 때
        tasks = find_list(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
        if tasks is None:
            sys.exit("예약 목록을 못 찾음")
        _, changed, kv_ok = save(tasks)
        print("저장:", OUT, "| 바뀜" if changed else "| 그대로", "| 독립 앱 KV", "OK" if kv_ok else "실패")
        return
    try:
        ev = json.loads(sys.stdin.buffer.read().decode("utf-8") or "{}")
    except Exception:
        return
    name = ev.get("tool_name", "")
    if re.search(r"(create|update|delete)_scheduled_task$", name):
        say("⏰ 예약이 바뀌었어요 → 예약표 갱신: mcp__scheduled-tasks__list_scheduled_tasks 를 한 번 불러 주세요"
            " (부르면 할일판/예약목록.json·독립 앱 저장 칸은 저절로 갱신됨). 그 다음 claude.ai 크리링 노트 저장 칸도 갱신하라는 안내를 따르세요.")
        return
    if name.endswith("list_scheduled_tasks"):
        tasks = find_list(ev.get("tool_response"))
        if tasks is None:
            return
        _, changed, kv_ok = save(tasks)
        if changed:
            say("⏰ 예약 목록이 예약표에 새로 반영됐어요(할일판/예약목록.json" + (", 독립 앱 저장 칸 OK" if kv_ok else ", 독립 앱 저장 칸은 실패 — 손으로 다시") + ")."
                " claude.ai 크리링 노트(3mV2YEYqVPTioscAG2QtRq)에도 넣어 주세요: mcp__claude-artifacts__db_write 로 collection \"sched\", doc \"list\" 에"
                f" {OUT} 내용(saved·items·extra)을 그대로. 그리고 예약목록.json 을 GitHub 본 공책(main)에 올려 주세요.")


if __name__ == "__main__":
    main()
