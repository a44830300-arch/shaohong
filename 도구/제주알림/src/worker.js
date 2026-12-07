// 제주라이브 결항 알림 — 10분마다 제주공항 운항 정보를 보고, 결항·지연이 많아지면 휴대폰으로 알린다.
// 자료: 한국공항공사 제주공항 출발/도착 안내, 기상청 특보 (로그인·열쇠 필요 없음)

import { Buffer } from "node:buffer";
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
  SIN: "新加坡", BKK: "曼谷", YTY: "扬州泰州", XMN: "厦门", FOC: "福州", KMG: "昆明", HFE: "合肥", TNA: "济南", YNT: "烟台", WEH: "威海", TYN: "太原", KHN: "南昌", CZX: "常州", NTG: "南通", HAK: "海口", SYX: "三亚", WNZ: "温州", JJN: "泉州", LHW: "兰州", DYG: "张家界", KWE: "贵阳", NNG: "南宁", KWL: "桂林",
};
// 중국 노선 = 중국 본토·홍콩·마카오·대만 공항 (전국 공항 모두 이 목록으로 가림)
const CHINA = new Set(("PEK PKX PVG SHA CAN SZX CTU TFU CKG KMG XIY HGH NKG WUH CSX TAO DLC SHE HRB CGQ YNJ TSN CGO TNA YNT WEH " +
  "XMN FOC JJN WNZ NGB WUX CZX NTG YTY YNZ HFE KHN TYN SJW HET URC LHW INC XNN KWE NNG KWL HAK SYX DYG LYI JNG RIZ HSN MDG " +
  "DQA JMU DDG LYG HDG JIL BAV ZUH SWA LJG DLU JHG XUZ WEF TXN JDZ YIW LUZ KOW HYN JUZ ZHA BHY LZH YIH ENH XFN SHS DAT BPE " +
  "TVS SQD HUZ JGS YCU LLF CIH NDG HLD KHG AKU HMI KRL NAY ZQZ " +
  "HKG MFM TPE TSA KHH RMQ TNN HUN KNH MZG").split(" "));
function isChina(c) { return c.line === "I" && CHINA.has(c.city); }
// 전국 공항 (제주 말고 국제선이 있는 공항)
const AP_KO = { CJU: "제주", ICN: "인천", GMP: "김포", PUS: "김해", TAE: "대구", CJJ: "청주", MWX: "무안", YNY: "양양" };
const AP_ZH = { CJU: "济州", ICN: "仁川", GMP: "首尔金浦", PUS: "釜山金海", TAE: "大邱", CJJ: "清州", MWX: "务安", YNY: "襄阳" };
const OTHER_KAC = ["GMP", "PUS", "TAE", "CJJ", "MWX", "YNY"];
function cityZh(c) { return CITY_ZH[c.city] || c.cityZh || c.cityEn || c.cityKo; }

function kstNow() { return new Date(Date.now() + 9 * 3600 * 1000); }
function ymd(d) { return d.toISOString().slice(0, 10); }

async function fetchList(io, date, ap = "CJU", raw = false) {
  const body = new URLSearchParams({
    pInoutGbn: io, pAirport: ap, pGbn: "", pActDate: date,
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
  if (raw) return r.arrayBuffer();
  const j = await r.json();
  return (j.data && j.data.list) || [];
}

// 큰 자료를 통째로 읽지 않고, 결항·지연 글자가 있는 편만 골라 읽는다 (무료 Cloudflare 계산 시간 한도 때문)
function pickObjects(ab, patterns) {
  const B = Buffer.from(ab), out = [];
  for (const p of patterns) {
    const pat = Buffer.from(p);
    let i = 0;
    while ((i = B.indexOf(pat, i)) !== -1) {
      const s = B.lastIndexOf("{", i), e = B.indexOf("}", i);
      if (s < 0 || e < 0) break;
      try { out.push(JSON.parse(B.toString("utf8", s, e + 1))); } catch (err) {}
      i = e + 1;
    }
  }
  return out;
}

// 한국공항공사 공항(김포·김해·대구·청주·무안·양양)의 중국 노선 결항·지연
async function kacChina(ap, date) {
  const seen = new Map();
  for (const io of ["O", "I"]) {
    const ab = await fetchList(io, date, ap, true);
    for (const x of pickObjects(ab, ["결항", "지연"])) {
      const key = x.CDSR_YN === "Y" && x.CDSR_MST_FL_NM ? x.CDSR_MST_FL_NM : x.AIR_FLN;
      const c = { ap, io, fln: key, time: x.STD, city: x.CITY, cityKo: x.VIA_KOR, cityEn: x.VIA_ENG, line: x.LINE, rmk: x.RMK_KOR || "" };
      if (!/결항|지연/.test(c.rmk)) continue; // 사전결항·결항·지연 모두
      if (isChina(c) && !seen.has(io + key)) seen.set(io + key, c);
    }
  }
  return [...seen.values()];
}

// 인천공항 중국 노선 결항·지연 (인천국제공항공사 홈페이지 출발·도착 시간표)
async function icnChina(date) {
  const d = date.replace(/-/g, "");
  const out = [];
  for (const [io, path] of [["O", "dep/ap_ko/getDepPasSchList"], ["I", "arr/ap_ko/getArrPasSchList"]]) {
    const body = new URLSearchParams({ siteId: "ap_ko", langSe: "ko", curDate: d, daySel: d, fromTime: "0000", toTime: "2359",
      startTime: "0000", endTime: "2359", airport: "", airline: "", airplane: "", termId: "" });
    const r = await fetch("https://www.airport.kr/" + path + ".do", {
      method: "POST", body,
      headers: { "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8", "X-Requested-With": "XMLHttpRequest",
        "Referer": "https://www.airport.kr/ap_ko/869/subview.do", "User-Agent": "Mozilla/5.0" },
    });
    if (!r.ok) throw new Error("icn " + r.status);
    const seen = new Set();
    for (const x of pickObjects(await r.arrayBuffer(), ["결항", "지연"])) {
      if (x.codeshare === "Slave" || !/결항|지연/.test(x.stattxt || "") || seen.has(x.fnumber)) continue; // 공동운항은 한 편으로
      seen.add(x.fnumber);
      const c = { ap: "ICN", io, fln: x.fnumber, time: (x.stime || "").replace(":", ""), city: x.p1code, cityKo: x.airportName1Ko,
        cityZh: (x.airportName1Ch || "").replace(/\/\s*/g, ""), cityEn: x.airportName1En, line: x.typeOfFlight, rmk: x.stattxt || "" };
      if (isChina(c)) out.push(c);
    }
  }
  return out;
}

// 제주 말고 전국 공항 중국 노선 (한 공항이 안 열려도 나머지는 보여 줌)
async function nationwideChina(date) {
  const errors = [];
  const parts = await Promise.all([icnChina(date), ...OTHER_KAC.map(ap => kacChina(ap, date))]
    .map((p, k) => p.catch(e => { errors.push((k ? OTHER_KAC[k - 1] : "ICN") + " " + e.message); return []; })));
  const list = parts.flat().sort((a, b) => a.time.localeCompare(b.time));
  return { list, errors };
}

function route(c, lang = "ko") {
  const ap = lang === "zh" ? AP_ZH[c.ap || "CJU"] : AP_KO[c.ap || "CJU"];
  const city = lang === "zh" ? cityZh(c) : c.cityKo;
  return c.io === "O" ? `${ap}→${city}` : `${city}→${ap}`;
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
    const item = { fln: key, time: x.STD, city: x.CITY, cityKo: x.VIA_KOR, cityEn: x.VIA_ENG, line: x.LINE, io, rmk };
    if (rmk.includes("결항")) out.cancel.push(item);
    else if (rmk.includes("지연")) out.delay.push(item);
  }
  return out;
}

async function snapshot(date) {
  const [o, i] = await Promise.all([fetchList("O", date), fetchList("I", date)]);
  const dep = summarize(o, "O"), arr = summarize(i, "I");
  const cancel = [...dep.cancel, ...arr.cancel].sort((a, b) => a.time.localeCompare(b.time));
  const delay = [...dep.delay, ...arr.delay].sort((a, b) => a.time.localeCompare(b.time));
  return {
    date, total: dep.total + arr.total,
    cancelDep: dep.cancel.length, cancelArr: arr.cancel.length,
    delayCount: delay.length, cancel, chinaDelay: delay.filter(isChina),
  };
}

function hhmm(t) { return t ? t.slice(0, 2) + ":" + t.slice(2) : ""; }
function md(date) { const [, m, d] = date.split("-"); return `${+m}月${+d}日`; }
function mdKo(date) { const [, m, d] = date.split("-"); return `${+m}/${+d}`; }

// 중국어 캡션 초안 (제주라이브용이라 첫 문단도 크리링이 씀, 첫 문단 직접 쓰기는 나들로그만)
function caption(s, label, at) {
  const cancelTotal = s.cancelDep + s.cancelArr;
  const china = s.cancel.filter(isChina);
  const chinaZh = china.map(c => `${c.io === "O" ? "济州→" + cityZh(c) : cityZh(c) + "→济州"} ${c.fln} ${hhmm(c.time)}`);
  const chinaKo = china.map(c => `${c.io === "O" ? "제주→" + c.cityKo : c.cityKo + "→제주"} ${c.fln} ${hhmm(c.time)}`);
  const zh = [
    `✈️济州机场航班动态｜${md(s.date)}`,
    `${label === "내일" ? "明天" : "今天"}济州机场的航班情况整理好了${china.length ? "，中国航线有 " + china.length + " 班取消" : ""}，要坐飞机的朋友出发前先看一眼～`,
    ``,
    `📌截至${at}（韩国时间），济州机场${label === "내일" ? "明天" : "今天"}已有 ${cancelTotal} 个航班取消`,
    `🛫出发取消 ${s.cancelDep} · 🛬到达取消 ${s.cancelArr} · ⏰延误 ${s.delayCount}`,
    ...(chinaZh.length ? [`🌏中国方向航班取消：`, ...chinaZh.map(t => `▪️${t}`)] : []),
    ...(s.chinaDelay.length ? [`⏰中国方向航班延误：`, ...s.chinaDelay.map(c => `▪️${c.io === "O" ? "济州→" + cityZh(c) : cityZh(c) + "→济州"} ${c.fln} ${hhmm(c.time)}`)] : []),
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
    `${label === "내일" ? "내일" : "오늘"} 제주공항 항공편 상황을 정리했어요${china.length ? ", 중국 노선 " + china.length + "편이 결항됐어요" : ""}. 비행기 타실 분들은 출발 전에 한번 보세요～`,
    ``,
    `📌${at}(한국 시간) 기준, 제주공항 ${label === "내일" ? "내일" : "오늘"} 항공편 ${cancelTotal}편이 결항됐어요`,
    `🛫출발 결항 ${s.cancelDep} · 🛬도착 결항 ${s.cancelArr} · ⏰지연 ${s.delayCount}`,
    ...(chinaKo.length ? [`🌏중국 쪽 항공편 결항:`, ...chinaKo.map(t => `▪️${t}`)] : []),
    ...(s.chinaDelay.length ? [`⏰중국 쪽 항공편 지연:`, ...s.chinaDelay.map(c => `▪️${c.io === "O" ? "제주→" + c.cityKo : c.cityKo + "→제주"} ${c.fln} ${hhmm(c.time)}`)] : []),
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
    const nat = await nationwideChina(date);
    const rec = { ...s, label, at, cancelTotal, caption: cap, nat: nat.list, natErr: nat.errors };
    await env.STATE.put("last:" + label, JSON.stringify(rec), { expirationTtl: 3 * 86400 });
    results.push(rec);
    let reason = "";
    if (cLevel > state.c) reason = `결항 ${cancelTotal}편`;
    else if (dLevel > state.d) reason = `지연 ${s.delayCount}편`;
    // 중국 노선 결항·지연: 0편이 아니면, 새로 결항·지연된 편이 생길 때마다 알림 (지연→결항으로 바뀌어도 알림)
    const chinaNow = [...s.cancel.filter(isChina), ...s.chinaDelay, ...nat.list].sort((x, y) => x.time.localeCompare(y.time));
    const ckey = c => (c.ap && c.ap !== "CJU" ? c.ap + "|" : "") + c.fln + "|" + (c.rmk.includes("결항") ? "C" : "D");
    const chinaKey = "china:" + date;
    const chinaSeen = new Set(JSON.parse((await env.STATE.get(chinaKey)) || "[]"));
    const chinaNew = chinaNow.filter(c => !chinaSeen.has(ckey(c)));
    if (chinaNew.length || (force && label === "오늘" && chinaNow.length)) {
      await notifyChina(env, label, rec, chinaNow, chinaNew, ckey);
      await env.STATE.put(chinaKey, JSON.stringify([...new Set([...chinaSeen, ...chinaNow.map(ckey)])]), { expirationTtl: 3 * 86400 });
    }
    if (reason || (force && label === "오늘")) {
      await notify(env, label, rec, reason || "시험 알림");
      await env.STATE.put(stateKey, JSON.stringify({ c: Math.max(state.c, cLevel), d: Math.max(state.d, dLevel) }), { expirationTtl: 3 * 86400 });
    }
  }
  return results;
}

async function notifyChina(env, label, rec, all, fresh, ckey) {
  const nC = all.filter(c => c.rmk.includes("결항")).length, nD = all.length - nC;
  const nJ = all.filter(c => !c.ap || c.ap === "CJU").length;
  const freshKeys = new Set(fresh.map(ckey));
  const line = c => `${freshKeys.has(ckey(c)) ? "🆕 " : ""}${hhmm(c.time)} ${route(c)} ${c.fln} ${c.rmk}`;
  // 새로 생긴 편을 먼저, 휴대폰 알림이 너무 길어지지 않게 25줄까지
  const sorted = [...all.filter(c => freshKeys.has(ckey(c))), ...all.filter(c => !freshKeys.has(ckey(c)))];
  const lines = sorted.slice(0, 25).map(line);
  if (sorted.length > 25) lines.push(`… 외 ${sorted.length - 25}편 (페이지에서 전부 보기)`);
  return push(env, `🇨🇳 ${label}(${mdKo(rec.date)}) 전국 중국 노선 결항 ${nC}편·지연 ${nD}편 (제주 ${nJ}편)` + (fresh.length ? ` · 새로 ${fresh.length}편` : " (시험)"),
    [`${rec.at} 기준 · 인천·김포·김해·제주·대구·청주·무안·양양`, ...lines, "눌러서 중국어 캡션 초안 보기"].join("\n"),
    ["cn", "airplane"]);
}

async function notify(env, label, rec, reason) {
  const china = rec.cancel.filter(isChina).length;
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

// 하루 한 번 올리는 「오늘 종합」 캡션: 특보 + 중국 노선 결항·지연을 한 글에 모은다 (우박처럼 갑자기 생긴 일만 따로 올림)
function dailyCaption(wl, days, at) {
  const pick = (txt, from) => {
    const L = txt.split("\n"); const i = L.findIndex(l => l.startsWith(from));
    return i < 0 ? [] : L.slice(i, L.findIndex((l, k) => k > i && !l.startsWith("▪️"))).filter(Boolean);
  };
  const tips = (txt) => txt.split("\n").filter(l => l.startsWith("💡"));
  const wZh = wl && wl.list.length ? pick(wl.caption.zh, "📌") : [];
  const wKo = wl && wl.list.length ? pick(wl.caption.ko, "📌") : [];
  const fZh = [], fKo = [];
  for (const r of days) {
    const ch = [...r.cancel.filter(isChina), ...(r.chinaDelay || [])];
    const dZh = r.label === "내일" ? "明天" : "今天", dKo = r.label;
    fZh.push(`✈️济州机场${dZh}(${md(r.date)})：取消 ${r.cancelTotal} · 延误 ${r.delayCount}` + (ch.length ? "" : "（中国航线正常）"));
    fKo.push(`✈️제주공항 ${dKo}(${mdKo(r.date)}): 결항 ${r.cancelTotal} · 지연 ${r.delayCount}` + (ch.length ? "" : " (중국 노선 정상)"));
    for (const c of ch) {
      const st = c.rmk.includes("결항") ? ["取消", "결항"] : ["延误", "지연"];
      fZh.push(`▪️${c.io === "O" ? "济州→" + cityZh(c) : cityZh(c) + "→济州"} ${c.fln} ${hhmm(c.time)} ${st[0]}`);
      fKo.push(`▪️${c.io === "O" ? "제주→" + c.cityKo : c.cityKo + "→제주"} ${c.fln} ${hhmm(c.time)} ${st[1]}`);
    }
  }
  // 제주 말고 다른 한국 공항의 중국 노선: 결항은 한 편씩, 지연은 공항별 숫자만 (캡션이 너무 길어지지 않게)
  for (const r of days) {
    const nat = r.nat || [];
    const can = nat.filter(c => c.rmk.includes("결항")), del = nat.filter(c => !c.rmk.includes("결항"));
    const dZh = r.label === "내일" ? "明天" : "今天";
    if (!nat.length) {
      if (r.label === "오늘") { fZh.push(`🇰🇷韩国其他机场 中国航线${dZh}正常`); fKo.push(`🇰🇷다른 한국 공항 중국 노선 ${r.label} 정상`); }
      continue;
    }
    fZh.push(`🇰🇷韩国其他机场 中国航线${dZh}(${md(r.date)})：取消 ${can.length} · 延误 ${del.length}`);
    fKo.push(`🇰🇷다른 한국 공항 중국 노선 ${r.label}(${mdKo(r.date)}): 결항 ${can.length} · 지연 ${del.length}`);
    for (const c of can) { fZh.push(`▪️${route(c, "zh")} ${c.fln} ${hhmm(c.time)} 取消`); fKo.push(`▪️${route(c)} ${c.fln} ${hhmm(c.time)} 결항`); }
    if (del.length) {
      const by = {}; for (const c of del) by[c.ap] = (by[c.ap] || 0) + 1;
      fZh.push(`⏰延误：` + Object.entries(by).map(([a, n]) => `${AP_ZH[a]} ${n}班`).join(" · "));
      fKo.push(`⏰지연: ` + Object.entries(by).map(([a, n]) => `${AP_KO[a]} ${n}편`).join(" · "));
    }
  }
  const tZh = [...new Set([...(wl && wl.list.length ? tips(wl.caption.zh) : []), "💡出发前请先确认航空公司的短信和App通知"])].slice(0, 4);
  const tKo = [...new Set([...(wl && wl.list.length ? tips(wl.caption.ko) : []), "💡출발 전에 항공사 문자와 앱 알림을 먼저 확인하세요"])].slice(0, 4);
  const today = days[0] ? days[0].date : "";
  const zh = [`📰济州今日消息｜${today ? md(today) : ""}`, `今天济州的天气预警和航班情况都整理在这里了，正在济州或要来、要离开济州的朋友，出门前先看一眼～`, ``,
    ...(wZh.length ? wZh : [`⚠️截至${at}，济州没有天气预警`]), ``, ...fZh, ``, ...tZh,
    `不知道该联系哪里？告诉我你的情况或航班号，我帮你查～`, `📊信息来源：韩国气象厅、韩国机场公社、仁川国际机场公社`, ``,
    `👉主页有济州失物找回指南，在济州遇到问题可以先来看看`, `#济州岛 #济州天气 #济州机场 #济州旅行 #济州自由行`].join("\n");
  const ko = [`📰제주 오늘 소식｜${today ? mdKo(today) : ""}`, `오늘 제주 기상특보와 항공편 상황을 여기에 다 모았어요. 제주에 있거나 오고 가실 분들은 나가기 전에 한번 보세요～`, ``,
    ...(wKo.length ? wKo : [`⚠️${at} 기준 제주 기상특보 없음`]), ``, ...fKo, ``, ...tKo,
    `어디에 연락할지 모르겠으면 상황이나 편명을 알려 주세요, 찾아 드릴게요～`, `📊출처: 한국 기상청, 한국공항공사, 인천국제공항공사`, ``,
    `👉프로필에 제주 분실물 찾기 안내가 있어요, 제주에서 문제가 생기면 먼저 둘러보세요`, `#제주도 #제주날씨 #제주공항 #제주여행 #제주자유여행`].join("\n");
  return { zh, ko };
}

async function page(env) {
  const blocks = [];
  const wl = JSON.parse((await env.STATE.get("last:wrn")) || "null");
  const days = [];
  for (const label of ["오늘", "내일"]) { const r = JSON.parse((await env.STATE.get("last:" + label)) || "null"); if (r) days.push(r); }
  if (days.length) {
    const d = dailyCaption(wl, days, days[0].at);
    blocks.push(`<section style="border:2px solid #ff2442"><h2>📰 오늘 종합 <small>하루 한 번 올리는 글 · ${days[0].at} 기준</small></h2>
      <h3>중국어 캡션 초안 <button onclick="navigator.clipboard.writeText(this.parentNode.nextElementSibling.innerText);this.textContent='복사됨 ✓'">복사</button></h3>
      <pre>${esc(d.zh)}</pre><h3>한국어 뜻</h3><pre class="ko">${esc(d.ko)}</pre></section>`);
  }
  if (wl) {
    const rows = wl.list.map(w => `<tr><td><b>${esc(w.type)} ${esc(w.level)}</b></td><td>${esc(w.region)}</td><td>${w.level === "예비" ? esc(w.effective) + " 예상" : esc(w.issued) + " 발표"}${w.release ? "<br><small>해제 예고 " + esc(w.release) + "</small>" : ""}</td></tr>`).join("");
    blocks.push(`<section><h2>⚠️ 제주 기상특보 <small>${wl.at} 확인</small></h2>
      ${rows ? `<table>${rows}</table>
      <h3>중국어 캡션 초안 <button onclick="navigator.clipboard.writeText(this.parentNode.nextElementSibling.innerText);this.textContent='복사됨 ✓'">복사</button></h3>
      <pre>${esc(wl.caption.zh)}</pre><h3>한국어 뜻</h3><pre class="ko">${esc(wl.caption.ko)}</pre>` : "<p>지금 제주에 내려진 특보가 없어요.</p>"}</section>`);
  }
  for (const r of days) {
    const nat = r.nat || [];
    const jeju = [...r.cancel.filter(isChina), ...(r.chinaDelay || [])].map(c => ({ ...c, ap: "CJU" }));
    const all = [...jeju, ...nat];
    const byAp = {};
    for (const c of all) (byAp[c.ap] = byAp[c.ap] || []).push(c);
    const order = ["ICN", "GMP", "PUS", "CJU", "TAE", "CJJ", "MWX", "YNY"].filter(a => byAp[a]);
    const nC = all.filter(c => c.rmk.includes("결항")).length;
    const tables = order.map(a => `<h3>${AP_KO[a]} <small>${byAp[a].length}편</small></h3><table>` +
      byAp[a].sort((x, y) => x.time.localeCompare(y.time)).map(c => `<tr><td>${hhmm(c.time)}</td><td>${c.io === "O" ? "출발 →" : "도착 ←"} ${esc(c.cityKo)} <small>${esc(cityZh(c))}</small></td><td>${esc(c.fln)}</td><td${c.rmk.includes("결항") ? ' style="color:#d33;font-weight:700"' : ""}>${esc(c.rmk)}</td></tr>`).join("") + `</table>`).join("");
    blocks.push(`<section><h2>🇨🇳 전국 중국 노선 ${r.label} ${mdKo(r.date)} <small>${r.at} 기준 · 인천·김포·김해·제주·대구·청주·무안·양양</small></h2>
      <p class="big">결항 <b>${nC}</b>편 · 지연 <b>${all.length - nC}</b>편 <span>(중국 본토·홍콩·마카오·대만, 중국에서 오는 편 + 중국으로 가는 편)</span></p>
      ${tables || "<p>결항·지연된 중국 노선이 없어요.</p>"}
      ${r.natErr && r.natErr.length ? `<p><small>⚠️ 이번에 못 읽은 공항: ${esc(r.natErr.join(", "))} (다음 10분에 다시 봐요)</small></p>` : ""}</section>`);
  }
  for (const label of ["오늘", "내일"]) {
    const r = JSON.parse((await env.STATE.get("last:" + label)) || "null");
    if (!r) continue;
    const rows = [...r.cancel, ...(r.chinaDelay || [])].map(c => `<tr><td>${hhmm(c.time)}</td><td>${c.io === "O" ? "출발 →" : "도착 ←"} ${esc(c.cityKo)}${isChina(c) ? " 🇨🇳" : ""}</td><td>${esc(c.fln)}</td><td>${esc(c.rmk)}</td></tr>`).join("");
    blocks.push(`<section><h2>✈️ 제주공항 ${label} ${mdKo(r.date)} <small>${r.at} 기준</small></h2>
      <p class="big">결항 <b>${r.cancelTotal}</b>편 <span>(출발 ${r.cancelDep} · 도착 ${r.cancelArr})</span> · 지연 <b>${r.delayCount}</b>편 · 전체 ${r.total}편</p>
      ${rows ? `<details><summary>결항·중국 노선 지연 목록 보기</summary><table>${rows}</table></details>` : ""}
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
</style></head><body><h1>🚨 제주 결항·특보 알림</h1><p>10분마다 기상청·한국공항공사 자료로 바뀌어요. 제주 특보(예비특보 포함)가 새로 나오거나, 전국 공항(인천·김포·김해·제주·대구·청주·무안·양양)의 중국 노선(홍콩·마카오·대만 포함, 오는 편·가는 편 모두)이 1편이라도 새로 결항·지연되거나, 전체 결항이 20편을 넘으면 휴대폰으로 알려요. 맨 위 「오늘 종합」이 하루 한 번 올리는 글이에요(첫 문단까지 다 써 둠).</p>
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
