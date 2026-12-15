const CACHE_NAME = 'travel-phrase-v2';
const ASSETS = [
  './index.html',
  './manifest.json',
  'https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@300;400;500;700&family=Noto+Sans+JP:wght@300;400;500&family=Noto+Sans+SC:wght@300;400;500&display=swap'
];

// 설치: 핵심 파일 캐시
self.addEventListener('install', event => {
  event.waitUntil(
    caches.open(CACHE_NAME).then(cache => {
      return cache.addAll(ASSETS);
    })
  );
  self.skipWaiting();
});

// 활성화: 이전 캐시 삭제
self.addEventListener('activate', event => {
  event.waitUntil(
    caches.keys().then(keys =>
      Promise.all(
        keys.filter(k => k !== CACHE_NAME).map(k => caches.delete(k))
      )
    )
  );
  self.clients.claim();
});

// 요청 가로채기: 캐시 우선, 없으면 네트워크
self.addEventListener('fetch', event => {
  // /office/ 하위 경로는 서비스워커 캐시를 타지 않고 항상 네트워크로 (아이폰 구버전 고정 방지)
  let officePath = '';
  try {
    officePath = new URL(event.request.url).pathname;
  } catch (e) {
    officePath = '';
  }
  if (officePath.indexOf('/office/') !== -1 || /\/office$/.test(officePath)) {
    return;
  }
  // /seunggyefit/ 하위 경로도 캐시를 타지 않고 항상 네트워크로 (수정본 즉시 반영)
  if (officePath.indexOf('/seunggyefit/') !== -1 || /\/seunggyefit$/.test(officePath)) {
    return;
  }
  // /chungjeonfit/ 하위 경로도 캐시를 타지 않고 항상 네트워크로 (수정본 즉시 반영)
  if (officePath.indexOf('/chungjeonfit/') !== -1 || /\/chungjeonfit$/.test(officePath)) {
    return;
  }

  // /homerun-derby/ 하위 경로는 캐시를 타지 않고 항상 네트워크로 (게임 수정본 즉시 반영)
  if (officePath.indexOf('/homerun-derby/') !== -1 || /\/homerun-derby$/.test(officePath)) {
    return;
  }

  // /chasai/ 하위 경로도 캐시를 타지 않고 항상 네트워크로 (수정본 즉시 반영)
  if (officePath.indexOf('/chasai/') !== -1 || /\/chasai$/.test(officePath)) {
    return;
  }

  // /dealer-letter/ 하위 경로도 캐시를 타지 않고 항상 네트워크로 (수정본 즉시 반영)
  if (officePath.indexOf('/dealer-letter/') !== -1 || /\/dealer-letter$/.test(officePath)) {
    return;
  }

  // 구글 폰트 등 외부 리소스는 네트워크 우선
  if (event.request.url.includes('fonts.googleapis') ||
      event.request.url.includes('fonts.gstatic')) {
    event.respondWith(
      caches.open(CACHE_NAME).then(cache =>
        fetch(event.request)
          .then(response => {
            cache.put(event.request, response.clone());
            return response;
          })
          .catch(() => caches.match(event.request))
      )
    );
    return;
  }

  // 로컬 파일은 캐시 우선
  event.respondWith(
    caches.match(event.request).then(cached => {
      if (cached) return cached;
      return fetch(event.request).then(response => {
        if (!response || response.status !== 200) return response;
        const clone = response.clone();
        caches.open(CACHE_NAME).then(cache => cache.put(event.request, clone));
        return response;
      });
    })
  );
});
