// ミニロト予想マシン service worker
// - ページ本体（HTML・manifest・アイコン）: キャッシュ優先
// - data/*.json: ネットワーク優先。失敗したらキャッシュ（x-sw-cache: 1 を付けて返す）
// - Google Fonts: キャッシュ優先（オフラインでも同じ見た目にするため）
// ページ本体を変えたら VERSION を上げる。古いキャッシュは activate で消える。
const VERSION = 'v7';
const SHELL = `miniloto-shell-${VERSION}`;
const DATA = 'miniloto-data'; // ページ更新後も最後に取得した結果を維持
const FONTS = `miniloto-fonts-${VERSION}`;
const SHELL_FILES = [
  './',
  'index.html',
  'manifest.webmanifest',
  'icons/icon-192.png',
  'icons/icon-512.png',
  'icons/apple-touch-icon.png',
];

self.addEventListener('install', e => {
  // 初回のページ取得はまだ SW が制御していないため、ここでデータも準備する。
  e.waitUntil(Promise.all([
    caches.open(SHELL).then(c => c.addAll(SHELL_FILES)),
    prepareData(),
  ]).then(() => self.skipWaiting()));
});

async function prepareData() {
  const cache = await caches.open(DATA);
  for (const path of ['data/draws.json', 'data/meta.json']) {
    if (await cache.match(path)) continue;
    // 旧バージョンのキャッシュは activate 前に引き継ぐ。
    const old = await caches.match(path);
    if (old) {
      await cache.put(path, old);
      continue;
    }
    try {
      const response = await fetch(path, { cache: 'no-cache' });
      if (!response.ok) throw new Error(path);
      const json = await response.clone().json();
      if (path === 'data/draws.json' && (!Array.isArray(json) || !json.length)) throw new Error(path);
      await cache.put(path, response);
    } catch (err) {
      if (path === 'data/draws.json') throw err;
    }
  }
}

self.addEventListener('activate', e => {
  const keep = new Set([SHELL, DATA, FONTS]);
  e.waitUntil(
    caches.keys()
      .then(keys => Promise.all(keys.filter(k => k.startsWith('miniloto-') && !keep.has(k)).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

async function networkFirst(req) {
  const cache = await caches.open(DATA);
  const key = new URL(req.url);
  key.search = '';
  try {
    const res = await fetch(req, { cache: 'no-cache' });
    if (!res.ok) throw new Error('HTTP ' + res.status);
    // 容量不足でも取得できたデータは使える。
    await cache.put(key.href, res.clone()).catch(() => {});
    return res;
  } catch (err) {
    const hit = await cache.match(key.href);
    if (!hit) throw err;
    const h = new Headers(hit.headers);
    h.set('x-sw-cache', '1');
    return new Response(await hit.blob(), { status: 200, statusText: 'OK', headers: h });
  }
}

async function cacheFirst(req, name) {
  const cache = await caches.open(name);
  const hit = await cache.match(req, { ignoreSearch: name === SHELL });
  if (hit) return hit;
  const res = await fetch(req);
  if (res.ok || res.type === 'opaque') await cache.put(req, res.clone());
  return res;
}

self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin === location.origin) {
    if (/\/data\/[^/]+\.json$/.test(url.pathname)) return e.respondWith(networkFirst(req));
    if (req.mode === 'navigate') {
      // ナビゲーションもキャッシュ優先（ホーム画面から開いたときすぐ出るように）
      return e.respondWith(caches.open(SHELL).then(c => c.match('index.html')).then(hit => hit || fetch(req)));
    }
    return e.respondWith(cacheFirst(req, SHELL));
  }
  if (url.hostname === 'fonts.googleapis.com' || url.hostname === 'fonts.gstatic.com') {
    return e.respondWith(cacheFirst(req, FONTS));
  }
});
