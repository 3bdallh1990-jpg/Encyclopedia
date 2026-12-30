const CACHE_NAME = 'encyclopedia-v57';
const ASSETS = [
  '/Encyclopedia/',
  '/Encyclopedia/index.html',
  '/Encyclopedia/manifest.webmanifest',
  '/Encyclopedia/favicon.ico',
  '/Encyclopedia/apple-touch-icon.png',
  '/Encyclopedia/assets/logo-emblem.webp',
  '/Encyclopedia/assets/logo-full.webp'
];

self.addEventListener('install', (e) => {
  e.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(ASSETS)).catch(() => {})
  );
  self.skipWaiting();
});

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys().then((keys) => Promise.all(
      keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k))
    ))
  );
  self.clients.claim();
});

self.addEventListener('fetch', (e) => {
  if (e.request.method !== 'GET') return;
  const url = e.request.url || '';
  // Network-Only for large printed book PDFs and high-res covers so browser cache is never bloated
  if (url.includes('/tatawwur_pdf/') || url.includes('/assets/covers/') || url.includes('/sharh_muwahhad_pdf/') || url.includes('/terms_pdf/')) {
    e.respondWith(fetch(e.request));
    return;
  }
  const isDynamicData =
    url.includes('/data/issue-groups-map.js') ||
    url.includes('/data/issue_groups_map.json') ||
    url.includes('/data/section-subnav-ui.js') ||
    url.includes('/data/mutairi_810/') ||
    url.includes('/data/mutairi-810-sharh-ui.js') ||
    url.includes('/data/shuruh_810/') ||
    url.includes('/data/shuruh-mukhtasar-ui.js') ||
    url.includes('/data/tatawwur_810/') ||
    url.includes('/data/tatawwur-ui.js') ||
    url.includes('/data/mushajjarat-ui.js') ||
    url.includes('/data/haqiba-nazm-ui.js') ||
    url.includes('/data/haqiba-nazm-data.js') ||
    url.includes('/data/nizam-usul-data.js') ||
    url.includes('/data/tahbir-aalam-masadir-data.js') ||
    url.includes('/data/tahbir-aalam-masadir-ui.js') ||
    url.includes('/data/intro-video-ui.js') ||
    url.includes('/data/pdfjs-modal-viewer.js') ||
    url.includes('/data/terms_sources.js') ||
    url.includes('/data/terms_jami_summary.js');
  if (e.request.mode === 'navigate' || e.request.destination === 'document' || isDynamicData) {
    e.respondWith(
      fetch(e.request, { cache: 'no-cache' })
        .then((res) => {
          if (res && res.ok) {
            const copy = res.clone();
            caches.open(CACHE_NAME).then((c) => c.put(e.request, copy)).catch(() => {});
          }
          return res;
        })
        .catch(() => caches.match(e.request))
    );
    return;
  }
  e.respondWith(
    caches.match(e.request).then((cached) => cached || fetch(e.request))
  );
});
