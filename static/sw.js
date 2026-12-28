const CACHE_NAME = "minitik-static-v2";

const STATIC_ASSETS = [
  "/offline",
  "/static/icons/minitik.svg",
  "/static/icons/minitik-192.png",
  "/static/icons/minitik-512.png",
  "/static/icons/minitik-maskable-512.png",
  "/static/style.css"
];

self.addEventListener("install", event => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then(cache => cache.addAll(STATIC_ASSETS))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", event => {
  event.waitUntil(
    caches.keys().then(keys =>
      Promise.all(
        keys
          .filter(key =>
            key.startsWith("minitik-static-") && key !== CACHE_NAME
          )
          .map(key => caches.delete(key))
      )
    ).then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", event => {
  const request = event.request;
  const url = new URL(request.url);

  if (request.method !== "GET") return;
  if (url.origin !== self.location.origin) return;

  // Never intercept API calls or private account operations.
  if (
    url.pathname.startsWith("/api/") ||
    url.pathname.startsWith("/upload") ||
    url.pathname.startsWith("/login") ||
    url.pathname.startsWith("/logout") ||
    url.pathname.startsWith("/signup") ||
    url.pathname.startsWith("/messages") ||
    url.pathname.startsWith("/notifications") ||
    url.pathname.startsWith("/admin") ||
    url.pathname.startsWith("/settings")
  ) return;

  // Public static resources only.
  if (url.pathname.startsWith("/static/")) {
    event.respondWith(
      caches.match(request).then(cached => {
        if (cached) return cached;

        return fetch(request).then(response => {
          if (response.ok && response.type === "basic") {
            const copy = response.clone();
            caches.open(CACHE_NAME).then(cache => cache.put(request, copy));
          }
          return response;
        });
      })
    );
    return;
  }

  // Always request HTML from the server; show offline page if unreachable.
  if (request.mode === "navigate") {
    event.respondWith(
      fetch(request).catch(() =>
        caches.match("/offline").then(page =>
          page || new Response("You are offline.", {
            status: 503,
            headers: {"Content-Type": "text/plain"}
          })
        )
      )
    );
  }
});
