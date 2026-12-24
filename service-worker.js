/* ===== TopGoviya PWA Service Worker ===== */
/* Version: 2.7 | topgoviya.lk | Built in Gampola 🇱🇰 */
/* Updated: 24 Aug 2026 — v13: added economics.html + dei_data.json network-first */
/* Updated: 27 Sep 2026 — v14: all HTML pages network-first (daily /price/ pages never go stale) */
/* Updated: 26 Oct 2026 — v18: ALL .json data files network-first (dambulla_dec.json, dambulla_early.json …) */
/* Updated: 03 Oct 2026 — v15: spice pages, spice guide, data sources + /price/ hub added to offline cache */
/* Updated: 07 Oct 2026 — v16: pages + data always re-checked with the server (no 10-minute browser copy); /market/ pages added */
/* Updated: 16 Oct 2026 — v17: Krushi Pola (Google Apps Script) requests and all POST requests bypass the service worker */

/* Updated: 27 Nov 2026 — v19: shared menu file /menu.js (network-first, so menu changes show at once) */

const CACHE_NAME = 'topgoviya-v20';
const DATA_CACHE = 'topgoviya-data-v20';

/* ── Static files to cache for offline use ── */
const STATIC_ASSETS = [
  '/',
  '/index.html',
  '/wholesale.html',
  '/weather.html',
  '/breakeven.html',
  '/reports.html',
  '/economics.html',
  '/insights.html',
  '/blog.html',
  '/about.html',
  '/privacy.html',
  '/farmers-guide-topgoviya.html',
  '/bulletin.html',
  '/netherlands-sri-lanka-agriculture.html',
  '/loan-calculator.html',
  '/spices.html',
  '/spice-report.html',
  '/spice-price-guide.html',
  '/data-sources.html',
  '/price/',
  '/market/',
  '/market/dambulla.html',
  '/market/peliyagoda.html',
  '/menu.js',
  '/manifest.json',
  '/icon-72x72.png',
  '/icon-96x96.png',
  '/icon-128x128.png',
  '/icon-192x192.png',
  '/icon-512x512.png',
  /* Google Fonts — cache for offline */
  'https://fonts.googleapis.com/css2?family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,500;0,6..72,600;1,6..72,400&family=Hanken+Grotesk:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&family=Noto+Sans+Sinhala:wght@400;500;600&family=Noto+Sans+Tamil:wght@400;500;600&display=swap'
];

/* ── Install — cache all static assets ── */
self.addEventListener('install', event => {
  console.log('[TopGoviya SW v2.8] Installing...');
  event.waitUntil(
    caches.open(CACHE_NAME).then(cache => {
      console.log('[TopGoviya SW] Caching all pages + assets');
      return cache.addAll(STATIC_ASSETS).catch(err => {
        console.warn('[TopGoviya SW] Some assets failed to cache:', err);
      });
    })
  );
  self.skipWaiting();
});

/* ── Activate — remove old caches ── */
self.addEventListener('activate', event => {
  console.log('[TopGoviya SW v2.8] Activating...');
  event.waitUntil(
    caches.keys().then(keys =>
      Promise.all(
        keys.filter(k => k !== CACHE_NAME && k !== DATA_CACHE)
            .map(k => {
              console.log('[TopGoviya SW] Removing old cache:', k);
              return caches.delete(k);
            })
      )
    )
  );
  self.clients.claim();
});

/* Ask the server for the newest copy (skips the browser's 10-minute saved copy).
   The server answers "not changed" quickly when nothing is new, so this stays fast. */
function freshFetch(request) {
  return fetch(request.url, { cache: 'no-cache', credentials: 'same-origin' });
}

/* ── Fetch strategy ── */
self.addEventListener('fetch', event => {
  const url = new URL(event.request.url);

  /* Form submissions (POST etc.) — never touch, the browser sends them directly */
  if (event.request.method !== 'GET') return;

  /* Krushi Pola listings (Google Apps Script) — always live from Google, never cached */
  if (url.hostname.endsWith('script.google.com') || url.hostname.endsWith('script.googleusercontent.com')) return;

  /* data.json & harti_data.json — always network first (fresh prices!) */
  if (url.pathname.endsWith('.json') ||
      url.pathname.includes('data.json') || url.href.includes('data.json') ||
      url.pathname.includes('harti_data.json') || url.href.includes('harti_data.json') ||
      url.pathname.includes('bulletin_data.json') || url.href.includes('bulletin_data.json') ||
      url.pathname.includes('dei_data.json') || url.href.includes('dei_data.json')) {
    event.respondWith(
      freshFetch(event.request)
        .then(response => {
          const clone = response.clone();
          caches.open(DATA_CACHE).then(cache => cache.put(event.request, clone));
          return response;
        })
        .catch(() => caches.match(event.request))
    );
    return;
  }

  /* HARTI PDF data — network only, no cache */
  if (url.hostname.includes('harti.gov.lk')) {
    event.respondWith(
      fetch(event.request).catch(() =>
        new Response('{}', { headers: { 'Content-Type': 'application/json' } })
      )
    );
    return;
  }

  /* Open-Meteo weather API — network only */
  if (url.hostname.includes('open-meteo.com')) {
    event.respondWith(
      fetch(event.request).catch(() =>
        new Response('{}', { headers: { 'Content-Type': 'application/json' } })
      )
    );
    return;
  }

  /* OSRM routing API — network only */
  if (url.hostname.includes('router.project-osrm.org')) {
    event.respondWith(
      fetch(event.request).catch(() =>
        new Response('{}', { headers: { 'Content-Type': 'application/json' } })
      )
    );
    return;
  }

  /* Shared top menu file — network first, so a menu change shows on every page at once */
  if (url.origin === self.location.origin && (url.pathname === '/menu.js' || url.pathname === '/events.js')) {
    event.respondWith(
      freshFetch(event.request)
        .then(response => {
          if (response.ok) {
            const clone = response.clone();
            caches.open(CACHE_NAME).then(cache => cache.put(event.request, clone));
          }
          return response;
        })
        .catch(() => caches.match(event.request))
    );
    return;
  }

  /* HTML pages (index, /price/ pages, all others) — network first, cache fallback.
     Prices change every day, so visitors must always get the fresh page when online. */
  if ((event.request.mode === 'navigate' || event.request.destination === 'document') &&
      url.origin === self.location.origin) {
    event.respondWith(
      freshFetch(event.request)
        .then(response => {
          if (response.ok) {
            const clone = response.clone();
            caches.open(CACHE_NAME).then(cache => cache.put(event.request, clone));
          }
          return response;
        })
        .catch(() => caches.match(event.request).then(c => c || caches.match('/index.html')))
    );
    return;
  }

  /* Everything else (icons, fonts, images) — cache first, network fallback */
  event.respondWith(
    caches.match(event.request).then(cached => {
      if (cached) return cached;
      return fetch(event.request).then(response => {
        if (response.ok && event.request.method === 'GET') {
          const clone = response.clone();
          caches.open(CACHE_NAME).then(cache => cache.put(event.request, clone));
        }
        return response;
      }).catch(() => {
        /* Offline fallback — show main page */
        if (event.request.destination === 'document') {
          return caches.match('/index.html');
        }
      });
    })
  );
});

/* ── Push notifications — price alerts ── */
self.addEventListener('push', event => {
  const data = event.data ? event.data.json() : {};
  const title = data.title || 'TopGoviya.lk';
  const options = {
    body: data.body || 'නව මිල දැනුම්දීමක් | New price alert!',
    icon: '/icon-192x192.png',
    badge: '/icon-96x96.png',
    tag: 'topgoviya-price-alert',
    vibrate: [200, 100, 200],
    data: { url: data.url || '/' }
  };
  event.waitUntil(self.registration.showNotification(title, options));
});

/* ── Notification click — open app ── */
self.addEventListener('notificationclick', event => {
  event.notification.close();
  event.waitUntil(
    clients.openWindow(event.notification.data.url || '/')
  );
});

console.log('[TopGoviya SW v2.8] Service Worker loaded ✅ | topgoviya.lk');
