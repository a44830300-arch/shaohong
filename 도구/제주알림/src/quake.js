// 기상청 국내지진 목록 — 제주 쪽 지진(규모 2.0 이상)이나 전국 규모 4.0 이상이 새로 나오면 알린다.
// 자료: 기상청 날씨누리 지진조회 (로그인·열쇠 필요 없음)

const URL_EQK = "https://www.weather.go.kr/w/earthquake-volcano/search/korea.do";
const BIG = 4.0; // 제주 밖이라도 이 규모부터는 알림

export function parseQuakes(html) {
  const a = html.indexOf('id="excel_body"');
  const body = a < 0 ? -1 : html.indexOf("<tbody", a);
  if (body < 0) throw new Error("지진 표를 못 찾음");
  const table = html.slice(body, html.indexOf("</tbody>", body));
  const list = [];
  for (const m of table.matchAll(/<tr[^>]*>([\s\S]*?)<\/tr>/g)) {
    const td = [...m[1].matchAll(/<td[^>]*>([\s\S]*?)<\/td>/g)].map(x => x[1].replace(/<[^>]+>/g, "").replace(/\s+/g, " ").trim());
    if (td.length < 8 || !/^\d{4}\/\d{2}\/\d{2} /.test(td[1])) continue;
    list.push({ time: td[1], mag: +td[2], depth: td[3], intensity: td[4], place: td[7] });
  }
  return list;
}

// from·to = "2026-12-08" (한국 날짜)
export async function fetchQuakes(from, to) {
  const r = await fetch(`${URL_EQK}?startTm=${from}&endTm=${to}&dpType=m`, { headers: { "User-Agent": "Mozilla/5.0" } });
  if (!r.ok) throw new Error("kma eqk " + r.status);
  return parseQuakes(await r.text()).filter(q => q.place.includes("제주") || q.mag >= BIG);
}

// 일어난 지 몇 시간 됐는지 (목록 시각은 한국 시간)
export function quakeAgeHours(q) {
  return (Date.now() - Date.parse(q.time.replace(/\//g, "-").replace(" ", "T") + "+09:00")) / 3600000;
}
