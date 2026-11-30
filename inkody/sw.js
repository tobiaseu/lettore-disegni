/* Inkody: l'app si apre anche senza rete (il collegamento al computer però la richiede) */
var V = 'inkody-v1', FILES = ['./', './index.html', './manifest.webmanifest', './icon-192.png', './icon-512.png', './apple-touch-icon.png', '../vendor/peerjs.min.js', '../vendor/jsQR.js'];
self.addEventListener('install', function (e) { e.waitUntil(caches.open(V).then(function (c) { return c.addAll(FILES); }).then(function () { return self.skipWaiting(); })); });
self.addEventListener('activate', function (e) { e.waitUntil(caches.keys().then(function (ks) { return Promise.all(ks.filter(function (k) { return k != V; }).map(function (k) { return caches.delete(k); })); }).then(function () { return self.clients.claim(); })); });
/* rete prima (così gli aggiornamenti arrivano subito), cache se offline */
self.addEventListener('fetch', function (e) {
  if (e.request.method != 'GET' || new URL(e.request.url).origin != location.origin) return;
  e.respondWith(fetch(e.request).then(function (r) { var cp = r.clone(); caches.open(V).then(function (c) { c.put(e.request, cp); }); return r; }).catch(function () { return caches.match(e.request, { ignoreSearch: true }); }));
});
