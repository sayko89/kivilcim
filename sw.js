/* Çevrimdışı çalışma: sayfa önce ağdan alınır (güncel sürüm gelsin), ağ yoksa önbellekten açılır.
   Yazı tipleri ve simgeler önbellekten okunur. */
const CACHE = 'kivilcim-1';
const SHELL = ['./', 'manifest.webmanifest', 'assets/icon.svg', 'assets/icon-192.png', 'assets/icon-512.png'];
const FONTS = ['fonts.googleapis.com', 'fonts.gstatic.com'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', e => {
  /* Aynı alan adındaki diğer projelerin önbelleğine dokunma */
  e.waitUntil(caches.keys()
    .then(keys => Promise.all(keys.filter(k => k.startsWith('kivilcim-') && k !== CACHE).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});

const save = async (key, res) => {
  if (res.ok || res.type === 'opaque') (await caches.open(CACHE)).put(key, res.clone());
  return res;
};

self.addEventListener('fetch', e => {
  const { request } = e, url = new URL(request.url);
  if (request.method !== 'GET') return;
  if (request.mode === 'navigate') {
    e.respondWith(fetch(request).then(r => save('./', r)).catch(() => caches.match('./')));
  } else if (FONTS.includes(url.hostname) || SHELL.some(f => f !== './' && url.pathname.endsWith('/' + f))) {
    e.respondWith(caches.match(request).then(hit => hit || fetch(request).then(r => save(request, r))));
  }
});
