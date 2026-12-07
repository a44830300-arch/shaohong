// 기상청 특보 — 제주 쪽 특보(예비특보 포함)가 새로 나오면 알린다.
// 자료: 기상청 날씨누리 특보 현황 표 (로그인·열쇠 필요 없음)

const URL_WRN = "https://www.weather.go.kr/w/wnuri-fct2021/weather/warning.do";

const TYPE = {
  강풍: { zh: "大风", tipZh: ["航班可能延误或取消，出发前请先确认航空公司通知", "往返牛岛、马罗岛、加波岛等的船可能停航", "户外注意高空坠物，海边不要靠太近"], tipKo: ["항공편이 지연·결항될 수 있어요, 출발 전에 항공사 안내를 먼저 확인하세요", "우도·마라도·가파도 등을 오가는 배가 멈출 수 있어요", "밖에서는 떨어지는 물건을 조심하고 바닷가에 너무 가까이 가지 마세요"] },
  대설: { zh: "大雪", tipZh: ["汉拿山登山路可能管制", "1100公路、516公路等山区道路可能限行，自驾请慢行", "航班可能延误或取消，出发前请先确认航空公司通知"], tipKo: ["한라산 등산로가 통제될 수 있어요", "1100도로·516도로 같은 산간 도로가 통제될 수 있어요, 운전은 천천히", "항공편이 지연·결항될 수 있어요, 출발 전에 항공사 안내를 먼저 확인하세요"] },
  호우: { zh: "暴雨", tipZh: ["不要靠近溪谷、海边和低洼地", "汉拿山登山路可能管制", "自驾请慢行，注意路面积水"], tipKo: ["계곡·바닷가·낮은 곳에 가까이 가지 마세요", "한라산 등산로가 통제될 수 있어요", "운전은 천천히, 물 고인 길을 조심하세요"] },
  풍랑: { zh: "海浪", tipZh: ["往返牛岛、马罗岛、加波岛等的船可能停航", "坐船前请先确认码头通知", "海边拍照不要靠太近"], tipKo: ["우도·마라도·가파도 등을 오가는 배가 멈출 수 있어요", "배 타기 전에 선착장 안내를 먼저 확인하세요", "바닷가에서 사진 찍을 때 너무 가까이 가지 마세요"] },
  한파: { zh: "寒潮", tipZh: ["请多穿衣服注意保暖", "山区道路可能结冰，自驾请慢行"], tipKo: ["옷을 두껍게 입고 따뜻하게 하세요", "산간 도로가 얼 수 있어요, 운전은 천천히"] },
  폭염: { zh: "高温", tipZh: ["中午尽量减少户外活动", "多喝水，注意防晒"], tipKo: ["한낮에는 바깥 활동을 줄이세요", "물을 많이 마시고 햇볕을 피하세요"] },
  태풍: { zh: "台风", tipZh: ["航班和船都可能停运，请先确认航空公司和码头通知", "尽量待在室内，不要去海边"], tipKo: ["비행기와 배가 모두 멈출 수 있어요, 항공사·선착장 안내를 먼저 확인하세요", "되도록 실내에 있고 바닷가에 가지 마세요"] },
  건조: { zh: "干燥", tipZh: ["户外注意用火安全"], tipKo: ["밖에서 불 조심하세요"] },
  황사: { zh: "沙尘", tipZh: ["外出请戴口罩"], tipKo: ["나갈 때 마스크를 쓰세요"] },
  폭풍해일: { zh: "风暴潮", tipZh: ["不要去海边和港口"], tipKo: ["바닷가와 항구에 가지 마세요"] },
};
const LEVEL_ZH = { 주의보: "预警", 경보: "警报（更严重）", 예비: "预计将发布预警" };

// 지역 이름 → 중국어
const REGION_ZH = [
  ["제주도산지", "汉拿山山地"], ["제주도북부중산간", "济州北部中山间"], ["제주도남부중산간", "济州南部中山间"],
  ["제주도북부", "济州北部(济州市)"], ["제주도남부", "济州南部(西归浦市)"], ["제주도동부", "济州东部"], ["제주도서부", "济州西部"],
  ["추자도", "楸子岛"], ["제주도남부앞바다", "济州南部近海"], ["제주도북부앞바다", "济州北部近海"], ["제주도동부앞바다", "济州东部近海"],
  ["제주도서부앞바다", "济州西部近海"], ["제주도앞바다", "济州近海"],
];
function regionZh(r) {
  const out = [];
  for (const [ko, zh] of REGION_ZH) if (r.includes(ko) && !out.some(o => o.includes(zh))) out.push(zh);
  return out.length ? out.join("、") : "济州";
}

function clean(s) { return s.replace(/<[^>]+>/g, "").replace(/\s+/g, " ").trim(); }

export async function fetchJejuWarnings() {
  const r = await fetch(URL_WRN, { headers: { "User-Agent": "Mozilla/5.0" } });
  if (!r.ok) throw new Error("kma " + r.status);
  const html = await r.text();
  const a = html.indexOf('id="current-warnings"');
  const b = html.indexOf("</table>", a);
  const table = a > 0 ? html.slice(a, b) : "";
  const list = [];
  for (const m of table.matchAll(/<tr[^>]*data-type[^>]*>([\s\S]*?)<\/tr>/g)) {
    const tds = [...m[1].matchAll(/<td[^>]*>([\s\S]*?)<\/td>/g)].map(x => clean(x[1]));
    if (tds.length < 5) continue;
    const [type, level, region, issued, effective, release] = tds;
    if (!region.includes("제주") && !region.includes("추자")) continue;
    // 먼바다(먼 바다)만 해당되는 풍랑은 관광객과 상관이 적어서 뺀다
    const land = !/바다/.test(region);
    const nearSea = /앞바다/.test(region);
    if (!land && !nearSea) continue;
    list.push({ type, level, region, issued, effective, release: release || "", land });
  }
  return list;
}

export function warningKey(w) { return [w.type, w.level, w.region, w.issued].join("|"); }

// "2026-12-07 오후(12~18시)" → "12月7日下午(12~18点)"
const PART_ZH = { 새벽: "凌晨", 아침: "早上", 오전: "上午", 낮: "白天", 오후: "下午", 저녁: "傍晚", 밤: "夜间" };
function whenZh(s) {
  const m = s.match(/\d{4}-(\d{2})-(\d{2})\s*(.*)/);
  if (!m) return s;
  let rest = m[3].replace(/시/g, "点");
  for (const [k, v] of Object.entries(PART_ZH)) rest = rest.replace(k, v);
  return `${+m[1]}月${+m[2]}日${rest}`;
}
function whenKo(s) {
  const m = s.match(/\d{4}-(\d{2})-(\d{2})\s*(.*)/);
  return m ? `${+m[1]}/${+m[2]} ${m[3]}` : s;
}

export function warningCaption(list, at) {
  const lines = list.map(w => {
    const t = TYPE[w.type] || { zh: w.type };
    return {
      zh: `▪️${regionZh(w.region)}：${t.zh}${LEVEL_ZH[w.level] || w.level}` + (w.level === "예비" ? `（预计${whenZh(w.effective)}）` : ""),
      ko: `▪️${w.region}: ${w.type} ${w.level}` + (w.level === "예비" ? ` (${whenKo(w.effective)} 예상)` : ""),
    };
  });
  // 발표 시각 = 기상청이 가장 최근에 낸 시각
  const latest = list.map(w => w.issued).sort().pop() || "";
  const atZh = latest ? whenZh(latest) : at;
  const atKo = latest ? whenKo(latest) : at;
  const types = [...new Set(list.map(w => w.type))];
  const tipZh = [...new Set(types.flatMap(t => (TYPE[t] || {}).tipZh || []))].slice(0, 4);
  const tipKo = [...new Set(types.flatMap(t => (TYPE[t] || {}).tipKo || []))].slice(0, 4);
  const titleZh = types.map(t => (TYPE[t] || { zh: t }).zh).join("·");
  const zh = [
    `⚠️济州天气预警｜${titleZh}`,
    `济州现在发布了${titleZh}预警，正在济州或准备来济州的朋友，今天出门、坐飞机、坐船前先看看这条～`,
    ``,
    `📌韩国气象厅${atZh}（韩国时间）发布：`,
    ...lines.map(l => l.zh),
    ...tipZh.map(t => `💡${t}`),
    `不知道该联系哪里？告诉我你的情况，我帮你查～`,
    `📊信息来源：韩国气象厅`,
    ``,
    `👉主页有济州失物找回指南，在济州遇到问题可以先来看看`,
    `#济州岛 #济州天气 #济州旅行 #济州机场 #济州自由行`,
  ].join("\n");
  const ko = [
    `⚠️제주 날씨 특보｜${types.join("·")}`,
    `제주에 지금 ${types.join("·")} 특보가 나왔어요. 제주에 있거나 제주에 올 분들은 오늘 나가거나 비행기·배 타기 전에 이 글을 먼저 보세요～`,
    ``,
    `📌한국 기상청 ${atKo}(한국 시간) 발표:`,
    ...lines.map(l => l.ko),
    ...tipKo.map(t => `💡${t}`),
    `어디에 연락할지 모르겠으면 상황을 알려 주세요, 찾아 드릴게요～`,
    `📊출처: 한국 기상청`,
    ``,
    `👉프로필에 제주 분실물 찾기 안내가 있어요, 제주에서 문제가 생기면 먼저 둘러보세요`,
    `#제주도 #제주날씨 #제주여행 #제주공항 #제주자유여행`,
  ].join("\n");
  return { zh, ko };
}
