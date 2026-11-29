// 앱 설치용 최소 서비스워커: 항상 인터넷에서 새로 받고, 끊겼을 때만 마지막 화면을 보여 줌
// v2 (2026-11-29): 휴대폰·브라우저 저장본(HTTP 캐시)도 건너뛰고 늘 새로 받음 — 업데이트가 앱에 안 보이던 문제
// v3 (2026-11-29): 새 서비스워커가 켜지면 열려 있는 앱 화면을 모두 새로 고침 — 예전 코드로 떠 있던 설치 앱도 바뀌게
const C = "halilpan-v3";
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil((async () => {
  for (const k of await caches.keys()) if (k !== C) await caches.delete(k);
  await self.clients.claim();
  for (const c of await self.clients.matchAll({ type: "window" })) { try { await c.navigate(c.url); } catch {} }
})()));
self.addEventListener("fetch", (e) => {
  const r = e.request;
  if (r.method !== "GET" || new URL(r.url).origin !== location.origin || new URL(r.url).pathname.startsWith("/api/")) return;
  e.respondWith(fetch(r, { cache: "no-store" }).then((res) => {
    if (res.ok) { const copy = res.clone(); caches.open(C).then((c) => c.put(r, copy)); }
    return res;
  }).catch(() => caches.match(r)));
});
