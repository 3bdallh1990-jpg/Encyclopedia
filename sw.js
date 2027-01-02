const CACHE_NAME = 'encyclopedia-v20270102.1412';
const ASSETS = [
  './',
  './index.html',
  './assets/styles.min.css',
  './assets/home-gateway.css',
  './suggestions-config.js',
  './analytics-config.js',
  './data/intro-video-ui.js',
  './manifest.webmanifest',
  './favicon.ico',
  './apple-touch-icon.png',
  './assets/logo-emblem.webp',
  './assets/logo-full.webp'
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
  let pathname = '';
  try {
    pathname = new URL(url).pathname;
  } catch (_) {}
  // Network-Only for large printed book PDFs, streaming MP4 video (Range 206), and high-res covers so browser cache is never bloated
  if (
    url.includes('/tatawwur_pdf/') ||
    url.includes('/assets/covers/') ||
    url.includes('/assets/intro-video/') ||
    url.includes('/sharh_muwahhad_pdf/') ||
    url.includes('/terms_pdf/') ||
    url.includes('/exports/') ||
    pathname.endsWith('.pdf') ||
    pathname.endsWith('.mp4')
  ) {
    e.respondWith(fetch(e.request));
    return;
  }

  // Lazy-loaded section data, manifests, UI modules, and compact search index: Network-First with cache fallback
  const isLazyDataOrModule =
    url.includes('/data/global-search-index.js') ||
    url.includes('/data/usul-terms-data.js') ||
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
    url.includes('/data/terms_sources/') ||
    url.includes('/data/terms_jami_summary.js') ||
    url.includes('/data/terms_ajam/') ||
    url.includes('/data/qawaid_ibn_lahham/web_chunks/');

  const isVersionedStylesheet =
    url.includes('/assets/styles.min.css') ||
    pathname.endsWith('.css');

  if (e.request.mode === 'navigate' || e.request.destination === 'document' || isLazyDataOrModule || isVersionedStylesheet) {
    e.respondWith(
      fetch(e.request, { cache: 'no-cache' })
        .then((res) => {
          if (res && res.ok) {
            const copy = res.clone();
            caches.open(CACHE_NAME).then((c) => c.put(e.request, copy)).catch(() => {});
          }
          return res;
        })
        .catch(() => caches.match(e.request, { ignoreSearch: true }))
    );
    return;
  }

  // Static versioned assets (icons, logos): Cache-First respecting ?v= version query strings
  e.respondWith(
    caches.match(e.request).then((cached) => {
      if (cached) return cached;
      return fetch(e.request).then((res) => {
        if (res && res.ok && res.type === 'basic') {
          const copy = res.clone();
          caches.open(CACHE_NAME).then((c) => c.put(e.request, copy)).catch(() => {});
        }
        return res;
      });
    })
  );
});
