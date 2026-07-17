const CACHE_NAME = "cevita-site-0.3.25";
const CORE_ASSETS = [
  "/",
  "/manifest.webmanifest",
  "/assets/index-CWFhYXBq.css",
  "/assets/index-DVMZyzGJ.js",
  "/assets/downloads.css",
  "/assets/downloads.js",
  "/assets/cevita-icon.svg",
  "/data/public_demo_tree.json",
  "/data/cevita_reference_tree.png"
];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE_NAME).then((cache) => cache.addAll(CORE_ASSETS)));
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((key) => key !== CACHE_NAME).map((key) => caches.delete(key))))
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  if (event.request.method !== "GET" || new URL(event.request.url).pathname.startsWith("/downloads/0.3.25/")) return;
  event.respondWith(
    fetch(event.request)
      .then((response) => {
        const copy = response.clone();
        caches.open(CACHE_NAME).then((cache) => cache.put(event.request, copy));
        return response;
      })
      .catch(() => caches.match(event.request).then((cached) => cached || caches.match("/")))
  );
});
