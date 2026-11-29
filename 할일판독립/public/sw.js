// 앱 설치용 최소 서비스워커: 항상 인터넷에서 새로 받고, 끊겼을 때만 마지막 화면을 보여 줌
// v2 (2026-11-29): 휴대폰·브라우저 저장본(HTTP 캐시)도 건너뛰고 늘 새로 받음 — 업데이트가 앱에 안 보이던 문제
const C = "halilpan-v2";
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", (e) => {
  const r = e.request;
  if (r.method !== "GET" || new URL(r.url).origin !== location.origin || new URL(r.url).pathname.startsWith("/api/")) return;
  e.respondWith(fetch(r, { cache: "no-store" }).then((res) => {
    if (res.ok) { const copy = res.clone(); caches.open(C).then((c) => c.put(r, copy)); }
    return res;
  }).catch(() => caches.match(r)));
});
