// 제주라이브 결항 알림 — 10분마다 제주공항 운항 정보를 보고, 결항·지연이 많아지면 휴대폰으로 알린다.
// 자료: 한국공항공사 제주공항 출발/도착 안내, 기상청 특보 (로그인·열쇠 필요 없음)

import { fetchJejuWarnings, warningKey, warningCaption } from "./warning.js";

const API = "https://www.airport.co.kr/jeju/ajaxf/frPryInfoSvc/getPryInfoList.do";
const CANCEL_LEVELS = [20, 40, 80, 150, 250]; // 결항 몇 편부터 알릴지 (평소 하루 5~15편)
const DELAY_LEVELS = [40, 80, 150];            // 지연 몇 편부터 알릴지

// 도시 이름 (공항 코드 → 중국어)
const CITY_ZH = {
  GMP: "首尔金浦", ICN: "仁川", PUS: "釜山", CJJ: "清州", TAE: "大邱", KWJ: "光州", MWX: "务安",
  YNY: "襄阳", USN: "蔚山", RSU: "丽水", KPO: "浦项庆州", HIN: "泗川", KUV: "群山", WJU: "原州",
  PVG: "上海浦东", SHA: "上海虹桥", PEK: "北京首都", PKX: "北京大兴", NKG: "南京", HGH: "杭州",
  NGB: "宁波", WUX: "无锡", SHE: "沈阳", SJW: "石家庄", SZX: "深圳", CAN: "广州", TAO: "青岛",
  DLC: "大连", CGO: "郑州", CTU: "成都", TFU: "成都天府", CKG: "重庆", XIY: "西安", WUH: "武汉",
  CSX: "长沙", TSN: "天津", HRB: "哈尔滨", CGQ: "长春", YNJ: "延吉", HKG: "香港", MFM: "澳门",
  TPE: "台北桃园", KHH: "高雄", RMQ: "台中", FUK: "福冈", KIX: "大阪关西", NRT: "东京成田",
  SIN: "新加坡", BKK: "曼谷",
};
const CHINA_SIDE = new Set(["PVG","SHA","PEK","PKX","NKG","HGH","NGB","WUX","SHE","SJW","SZX","CAN","TAO","DLC","CGO","CTU","TFU","CKG","XIY","WUH","CSX","TSN","HRB","CGQ","YNJ","HKG","MFM","TPE","KHH","RMQ"]);

function kstNow() { return new Date(Date.now() + 9 * 3600 * 1000); }
function ymd(d) { return d.toISOString().slice(0, 10); }

async function fetchList(io, date) {
  const body = new URLSearchParams({
    pInoutGbn: io, pAirport: "CJU", pGbn: "", pActDate: date,
    pSthourMin: "00:00", pEnhourMin: "23:59", pCity: "", pAirline: "", pAirlinenum: "", p0: "",
  });
  const r = await fetch(API, {
    method: "POST", body,
    headers: {
      "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
      "X-Requested-With": "XMLHttpRequest",
      "Referer": "https://www.airport.co.kr/jeju/cms/frCon/index.do?MENU_ID=30",
      "User-Agent": "Mozilla/5.0",
    },
  });
  if (!r.ok) throw new Error("airport " + r.status);
  const j = await r.json();
  return (j.data && j.data.list) || [];
}

// 공동운항(같은 비행기에 편명 여러 개)은 한 편으로 센다
function summarize(list, io) {
  const seen = new Map();
  for (const x of list) {
    const key = x.CDSR_YN === "Y" && x.CDSR_MST_FL_NM ? x.CDSR_MST_FL_NM : x.AIR_FLN;
    if (!seen.has(key)) seen.set(key, x);
  }
  const out = { total: seen.size, cancel: [], delay: [] };
  for (const [key, x] of seen) {
    const rmk = x.RMK_KOR || "";
    const item = { fln: key, time: x.STD, city: x.CITY, cityKo: x.VIA_KOR, line: x.LINE, io, rmk };
    if (rmk.includes("결항")) out.cancel.push(item);
    else if (rmk.includes("지연")) out.delay.push(item);
  }
  return out;
}

async function snapshot(date) {
  const [o, i] = await Promise.all([fetchList("O", date), fetchList("I", date)]);
  const dep = summarize(o, "O"), arr = summarize(i, "I");
  const cancel = [...dep.cancel, ...arr.cancel].sort((a, b) => a.time.localeCompare(b.time));
  const delay = [...dep.delay, ...arr.delay];
  return {
    date, total: dep.total + arr.total,
    cancelDep: dep.cancel.length, cancelArr: arr.cancel.length,
    delayCount: delay.length, cancel,
  };
}

function hhmm(t) { return t ? t.slice(0, 2) + ":" + t.slice(2) : ""; }
function md(date) { const [, m, d] = date.split("-"); return `${+m}月${+d}日`; }
function mdKo(date) { const [, m, d] = date.split("-"); return `${+m}/${+d}`; }

// 중국어 캡션 초안 (첫 문단은 강정준비준이 직접 씀)
function caption(s, label, at) {
  const cancelTotal = s.cancelDep + s.cancelArr;
  const china = s.cancel.filter(c => CHINA_SIDE.has(c.city));
  const chinaZh = china.map(c => `${c.io === "O" ? "济州→" + (CITY_ZH[c.city] || c.city) : (CITY_ZH[c.city] || c.city) + "→济州"} ${c.fln} ${hhmm(c.time)}`);
  const chinaKo = china.map(c => `${c.io === "O" ? "제주→" + c.cityKo : c.cityKo + "→제주"} ${c.fln} ${hhmm(c.time)}`);
  const zh = [
    `✈️济州机场航班动态｜${md(s.date)}`,
    `✍️【첫 문단: 강정준비준 직접 쓰기】`,
    ``,
    `📌截至${at}（韩国时间），济州机场${label === "내일" ? "明天" : "今天"}已有 ${cancelTotal} 个航班取消`,
    `🛫出发取消 ${s.cancelDep} · 🛬到达取消 ${s.cancelArr} · ⏰延误 ${s.delayCount}`,
    ...(chinaZh.length ? [`🌏中国方向航班取消：`, ...chinaZh.map(t => `▪️${t}`)] : []),
    `💡出发前请先确认航空公司的短信和App通知`,
    `💡航班取消后可以到航空公司柜台咨询改签`,
    `不知道该联系哪里？告诉我你的航班号，我帮你查～`,
    `📊信息来源：韩国机场公社 济州机场航班信息`,
    ``,
    `👉主页有济州失物找回指南，在济州遇到问题可以先来看看`,
    `#济州机场 #济州岛 #济州旅行 #航班取消 #济州天气`,
  ].join("\n");
  const ko = [
    `✈️제주공항 항공편 상황｜${mdKo(s.date)}`,
    `✍️【첫 문단: 강정준비준 직접 쓰기】`,
    ``,
    `📌${at}(한국 시간) 기준, 제주공항 ${label === "내일" ? "내일" : "오늘"} 항공편 ${cancelTotal}편이 결항됐어요`,
    `🛫출발 결항 ${s.cancelDep} · 🛬도착 결항 ${s.cancelArr} · ⏰지연 ${s.delayCount}`,
    ...(chinaKo.length ? [`🌏중국 쪽 항공편 결항:`, ...chinaKo.map(t => `▪️${t}`)] : []),
    `💡출발 전에 항공사 문자와 앱 알림을 먼저 확인하세요`,
    `💡결항되면 항공사 카운터에서 다른 편으로 바꾸는 걸 문의할 수 있어요`,
    `어디에 연락할지 모르겠으면 편명을 알려 주세요, 찾아 드릴게요～`,
    `📊출처: 한국공항공사 제주공항 운항 정보`,
    ``,
    `👉프로필에 제주 분실물 찾기 안내가 있어요, 제주에서 문제가 생기면 먼저 둘러보세요`,
    `#제주공항 #제주도 #제주여행 #결항 #제주날씨`,
  ].join("\n");
  return { zh, ko };
}

async function check(env, force = false) {
  const now = kstNow();
  const at = now.toISOString().slice(11, 16);
  const today = ymd(now);
  const tomorrow = ymd(new Date(now.getTime() + 86400000));
  const results = [];
  for (const [date, label] of [[today, "오늘"], [tomorrow, "내일"]]) {
    const s = await snapshot(date);
    const cancelTotal = s.cancelDep + s.cancelArr;
    const stateKey = "sent:" + date;
    const state = JSON.parse((await env.STATE.get(stateKey)) || '{"c":0,"d":0}');
    const cLevel = Math.max(0, ...CANCEL_LEVELS.filter(l => cancelTotal >= l));
    const dLevel = label === "오늘" ? Math.max(0, ...DELAY_LEVELS.filter(l => s.delayCount >= l)) : 0;
    const cap = caption(s, label, at);
    const rec = { ...s, label, at, cancelTotal, caption: cap };
    await env.STATE.put("last:" + label, JSON.stringify(rec), { expirationTtl: 3 * 86400 });
    results.push(rec);
    let reason = "";
    if (cLevel > state.c) reason = `결항 ${cancelTotal}편`;
    else if (dLevel > state.d) reason = `지연 ${s.delayCount}편`;
    if (reason || (force && label === "오늘")) {
      await notify(env, label, rec, reason || "시험 알림");
      await env.STATE.put(stateKey, JSON.stringify({ c: Math.max(state.c, cLevel), d: Math.max(state.d, dLevel) }), { expirationTtl: 3 * 86400 });
    }
  }
  return results;
}

async function notify(env, label, rec, reason) {
  const china = rec.cancel.filter(c => CHINA_SIDE.has(c.city)).length;
  const wl = JSON.parse((await env.STATE.get("last:wrn")) || "null");
  const wtxt = wl && wl.list.length ? `
지금 제주 특보: ${[...new Set(wl.list.map(w => w.type + " " + w.level))].join(", ")}` : "";
  return push(env, `✈️ 제주공항 ${label} ${reason}`,
    `${rec.at} 기준 · 결항 ${rec.cancelTotal}편(출발 ${rec.cancelDep}·도착 ${rec.cancelArr}) · 지연 ${rec.delayCount}편` +
      (china ? ` · 중국 쪽 결항 ${china}편` : "") + wtxt + `
눌러서 중국어 캡션 초안 보기`, ["airplane", "rotating_light"]);
}

// 기상청 특보: 제주 쪽 특보가 새로 나오면 알림
async function checkWarnings(env, force = false) {
  const at = kstNow().toISOString().slice(11, 16);
  const list = await fetchJejuWarnings();
  const cap = warningCaption(list, at);
  await env.STATE.put("last:wrn", JSON.stringify({ at, list, caption: cap }), { expirationTtl: 3 * 86400 });
  const seen = new Set(JSON.parse((await env.STATE.get("wrn:seen")) || "[]"));
  const fresh = list.filter(w => !seen.has(warningKey(w)));
  if (fresh.length || (force && list.length)) {
    const show = fresh.length ? fresh : list;
    const heavy = show.some(w => w.level === "경보");
    await push(env, `⚠️ 제주 ${[...new Set(show.map(w => w.type + " " + w.level + (w.level === "예비" ? "특보" : "")))].join(", ")}${fresh.length ? "" : " (시험)"}`,
      show.map(w => `${w.region} · ${w.level === "예비" ? w.effective + " 예상" : w.issued + " 발표"}`).join("\n") + `
눌러서 중국어 캡션 초안 보기`,
      ["warning", heavy ? "rotating_light" : "cloud"]);
  }
  await env.STATE.put("wrn:seen", JSON.stringify(list.map(warningKey)), { expirationTtl: 7 * 86400 });
  return list;
}

async function push(env, title, message, tags) {
  const r = await fetch("https://ntfy.sh/", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ topic: env.NTFY_TOPIC, title, message, click: env.PAGE_URL, priority: 5, tags }),
  });
  const t = await r.text();
  console.log("ntfy", r.status, t.slice(0, 200));
  return r.status;
}

function esc(t) { return String(t).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c])); }

async function page(env) {
  const blocks = [];
  const wl = JSON.parse((await env.STATE.get("last:wrn")) || "null");
  if (wl) {
    const rows = wl.list.map(w => `<tr><td><b>${esc(w.type)} ${esc(w.level)}</b></td><td>${esc(w.region)}</td><td>${w.level === "예비" ? esc(w.effective) + " 예상" : esc(w.issued) + " 발표"}${w.release ? "<br><small>해제 예고 " + esc(w.release) + "</small>" : ""}</td></tr>`).join("");
    blocks.push(`<section><h2>⚠️ 제주 기상특보 <small>${wl.at} 확인</small></h2>
      ${rows ? `<table>${rows}</table>
      <h3>중국어 캡션 초안 <button onclick="navigator.clipboard.writeText(this.parentNode.nextElementSibling.innerText);this.textContent='복사됨 ✓'">복사</button></h3>
      <pre>${esc(wl.caption.zh)}</pre><h3>한국어 뜻</h3><pre class="ko">${esc(wl.caption.ko)}</pre>` : "<p>지금 제주에 내려진 특보가 없어요.</p>"}</section>`);
  }
  for (const label of ["오늘", "내일"]) {
    const r = JSON.parse((await env.STATE.get("last:" + label)) || "null");
    if (!r) continue;
    const rows = r.cancel.map(c => `<tr><td>${hhmm(c.time)}</td><td>${c.io === "O" ? "출발 →" : "도착 ←"} ${esc(c.cityKo)}${CHINA_SIDE.has(c.city) ? " 🇨🇳" : ""}</td><td>${esc(c.fln)}</td><td>${esc(c.rmk)}</td></tr>`).join("");
    blocks.push(`<section><h2>${label} ${mdKo(r.date)} <small>${r.at} 기준</small></h2>
      <p class="big">결항 <b>${r.cancelTotal}</b>편 <span>(출발 ${r.cancelDep} · 도착 ${r.cancelArr})</span> · 지연 <b>${r.delayCount}</b>편 · 전체 ${r.total}편</p>
      ${rows ? `<details><summary>결항 목록 보기</summary><table>${rows}</table></details>` : ""}
      <h3>중국어 캡션 초안 <button onclick="navigator.clipboard.writeText(this.parentNode.nextElementSibling.innerText);this.textContent='복사됨 ✓'">복사</button></h3>
      <pre>${esc(r.caption.zh)}</pre><h3>한국어 뜻</h3><pre class="ko">${esc(r.caption.ko)}</pre></section>`);
  }
  return new Response(`<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>제주 결항·특보 알림</title><style>
body{font-family:system-ui,sans-serif;margin:0;padding:16px;background:#f4f6f9;color:#222;max-width:720px;margin:auto}
section{background:#fff;border-radius:14px;padding:16px;margin:12px 0;box-shadow:0 1px 4px #0001}
h1{font-size:20px}h2{font-size:18px;margin:0 0 8px}h2 small{color:#888;font-weight:400;font-size:13px}h3{font-size:15px;margin:16px 0 6px}
.big{font-size:16px}.big b{color:#d33;font-size:22px}.big span{color:#666;font-size:14px}
pre{white-space:pre-wrap;background:#f7f7f7;border-radius:10px;padding:12px;font-size:14px;line-height:1.6}pre.ko{color:#555}
table{width:100%;border-collapse:collapse;font-size:14px}td{border-bottom:1px solid #eee;padding:6px 4px}
button{border:0;background:#ff2442;color:#fff;border-radius:8px;padding:4px 12px;font-size:13px;margin-left:6px}
</style></head><body><h1>🚨 제주 결항·특보 알림</h1><p>10분마다 기상청·한국공항공사 자료로 바뀌어요. 제주 특보(예비특보 포함)가 새로 나오거나 결항이 20편을 넘으면 휴대폰으로 알려요.</p>
${blocks.join("") || "<p>아직 확인한 자료가 없어요.</p>"}</body></html>`, { headers: { "Content-Type": "text/html; charset=utf-8" } });
}

export default {
  async scheduled(event, env, ctx) {
    ctx.waitUntil(checkWarnings(env).catch(e => console.log("wrn", e.message)).then(() => check(env)));
  },
  async fetch(req, env) {
    const url = new URL(req.url);
    if (url.pathname === "/check-wrn") {
      const l = await checkWarnings(env, url.searchParams.get("test") === "1");
      return Response.json(l);
    }
    if (url.pathname === "/check") {
      const r = await check(env, url.searchParams.get("test") === "1");
      return Response.json(r.map(x => ({ label: x.label, date: x.date, cancel: x.cancelTotal, delay: x.delayCount })));
    }
    return page(env);
  },
};
