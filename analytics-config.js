// ============================================================================
// إعدادات الرصد وإحصاء الزوار — موسوعة الأصول الحنبلية
// ============================================================================
// 1) عدّاد الزوار الفوري في التذييل:
//    يعمل عبر خدمة Abacus المجانية (abacus.jasoncameron.dev) دون تسجيل مسبق،
//    مع حماية الجلسة عبر sessionStorage، واستثناء بيئة التطوير المحلية،
//    والإخفاء الهادئ التلقائي عند تعذّر الاتصال أو حجبه دون أي أخطاء.
//
// 2) التتبع التفصيلي عبر Google Analytics 4 (GA4):
//    للتفعيل لاحقاً، ضع معرّف القياس الخاص بك بين علامتَي التنصيص أدناه
//    على النحو: const GA_MEASUREMENT_ID = "G-XXXXXXXXXX";
//    ما دام فارغاً "" فلن يُحمَّل سكربت جوجل نهائياً حفاظاً على السرعة والخصوصية.
// ============================================================================

const GA_MEASUREMENT_ID = "";

(function () {
  "use strict";

  const COUNTER_CONFIG = {
    provider: "abacus.jasoncameron.dev",
    baseUrl: "https://abacus.jasoncameron.dev",
    namespace: "hanbali-usul-encyclopedia",
    key: "visits",
    sessionKey: "hanbali_usul_visit_counted_v1",
    timeoutMs: 6000
  };

  const TAB_LABELS = {
    home: "الصفحة الرئيسية",
    analysis: "التحليل المقارن للكتب الثلاثة",
    sharh: "الشرح الموحّد الكامل",
    comparator: "مقارنة الشروح والمصادر",
    roadmap: "خريطة أبواب مختصر التحرير",
    glossary: "المصطلحات الأصولية",
    nizam: "نظام أصول فقه الحنابلة",
    haqiba: "حقيبة النظم الصغير",
    shuruh: "شروح مختصر التحرير التسعة",
    aalam: "الأعلام والمصادر الأصولية الحنبلية",
    suggestions: "عن الموسوعة والتواصل",
    tatawwur: "تطور المسائل الأصولية عند الحنابلة"
  };

  const KNOWN_BOOKS = [
    {
      match: "الشرح_الموحد_لمختصر_التحرير",
      title: "الشرح الموحّد لمختصر التحرير"
    },
    {
      match: "نظام_أصول_فقه_الحنابلة",
      title: "نظام أصول فقه الحنابلة"
    },
    {
      match: "حقيبة_النظم_الصغير",
      title: "حقيبة النظم الصغير من مختصر التحرير"
    }
  ];

  // Expose config cleanly for inspection and maintenance
  window.GA_MEASUREMENT_ID = GA_MEASUREMENT_ID;
  window.ENCYCLOPEDIA_ANALYTICS_CONFIG = {
    GA_MEASUREMENT_ID: GA_MEASUREMENT_ID,
    counter: COUNTER_CONFIG
  };

  function isLocalEnvironment() {
    try {
      const proto = String(window.location.protocol || "").toLowerCase();
      if (proto === "file:") return true;
      const host = String(window.location.hostname || "").toLowerCase();
      if (
        !host ||
        host === "localhost" ||
        host === "127.0.0.1" ||
        host === "::1" ||
        host === "[::1]" ||
        host === "0.0.0.0" ||
        host.endsWith(".local")
      ) {
        return true;
      }
      return false;
    } catch (e) {
      return true;
    }
  }

  function isValidGaId(id) {
    return typeof id === "string" && /^G-[A-Z0-9]{4,}$/i.test(id.trim());
  }

  function sanitizeParams(params) {
    const out = {};
    if (!params || typeof params !== "object") return out;
    Object.keys(params).forEach(function (k) {
      const val = params[k];
      if (val === undefined || val === null || val === "") return;
      if (typeof val === "string") {
        out[k] = val.trim().slice(0, 120);
      } else if (typeof val === "number" && isFinite(val)) {
        out[k] = val;
      } else if (typeof val === "boolean") {
        out[k] = val;
      }
    });
    return out;
  }

  // ==================== 1. GOOGLE ANALYTICS 4 (LAZY & OPT-IN) ====================

  let gaInitialized = false;

  function initGoogleAnalyticsIfConfigured() {
    if (gaInitialized) return;
    const rawId = typeof window.GA_MEASUREMENT_ID === "string"
      ? window.GA_MEASUREMENT_ID.trim()
      : GA_MEASUREMENT_ID.trim();
    if (!isValidGaId(rawId)) return;
    if (isLocalEnvironment()) return;

    gaInitialized = true;
    window.dataLayer = window.dataLayer || [];
    if (typeof window.gtag !== "function") {
      window.gtag = function () {
        window.dataLayer.push(arguments);
      };
    }

    window.gtag("js", new Date());
    window.gtag("config", rawId, {
      anonymize_ip: true,
      send_page_view: true
    });

    try {
      const script = document.createElement("script");
      script.async = true;
      script.src = "https://www.googletagmanager.com/gtag/js?id=" + encodeURIComponent(rawId);
      script.onerror = function () {
        // Quietly ignore if blocked by privacy extensions or offline
      };
      document.head.appendChild(script);
    } catch (e) {
      // Quietly ignore
    }
  }

  /**
   * دالة مساعدة آمنة لإرسال أحداث التفاعل في الموسوعة إلى Google Analytics 4.
   * لا تفعل شيئاً ولا تُصدر أي أخطاء عندما يكون GA_MEASUREMENT_ID فارغاً.
   *
   * الأحداث المعتمدة:
   *  - tab_view: التنقل بين الحقول التسعة
   *  - file_download: تحميل الكتب الأربعة بصيغتَي PDF وWord
   *  - search_query: البحث الشامل أو البحث العميق في الشروح الثمانية
   *  - issue_open: فتح مسألة في الشرح الموحد أو الشروح الثمانية
   */
  function trackEncyclopediaEvent(eventName, params) {
    try {
      if (typeof eventName !== "string" || !eventName.trim()) return false;
      const cleanName = eventName.trim();
      const cleanParams = sanitizeParams(params);

      if (!gaInitialized || typeof window.gtag !== "function") {
        return false;
      }

      window.gtag("event", cleanName, cleanParams);
      return true;
    } catch (e) {
      return false;
    }
  }

  window.trackEncyclopediaEvent = trackEncyclopediaEvent;
  window.ENCYCLOPEDIA_TAB_LABELS = TAB_LABELS;

  // Delegated automatic tracking for book downloads (PDF & Word)
  function attachDownloadTracking() {
    document.addEventListener(
      "click",
      function (e) {
        try {
          const link = e.target && e.target.closest ? e.target.closest("a[href]") : null;
          if (!link) return;
          const rawHref = link.getAttribute("href") || "";
          if (!rawHref || rawHref.startsWith("blob:") || rawHref.startsWith("data:") || rawHref.startsWith("#")) {
            return;
          }
          let decodedHref = rawHref;
          try {
            decodedHref = decodeURIComponent(rawHref);
          } catch (err) {}

          const extMatch = decodedHref.match(/\.(pdf|docx)(?:[?#].*)?$/i);
          if (!extMatch) return;

          const fileFormat = extMatch[1].toLowerCase();
          const cleanPath = decodedHref.split(/[?#]/)[0];
          const fileName = cleanPath.split("/").pop() || cleanPath;
          const bookMatch = KNOWN_BOOKS.find(function (b) {
            return fileName.indexOf(b.match) !== -1;
          });

          const activeTab = (window.state && window.state.activeTab) ? String(window.state.activeTab) : "unknown";
          trackEncyclopediaEvent("file_download", {
            file_name: fileName,
            file_format: fileFormat,
            book_name: bookMatch ? bookMatch.title : (link.getAttribute("title") || fileName),
            source_tab: activeTab
          });
        } catch (err) {
          // Never interrupt user downloads
        }
      },
      { passive: true }
    );
  }

  // ==================== 2. FOOTER VISITOR COUNTER (ABACUS API) ====================

  function formatVisitCount(num) {
    try {
      return Number(num).toLocaleString("en-US");
    } catch (e) {
      return String(num);
    }
  }

  function renderVisitorCountBadge(countValue) {
    const wrap = document.getElementById("visitorCounterWrap");
    const numEl = document.getElementById("visitorCounterValue");
    if (!wrap || !numEl) return false;

    const numeric = Number(countValue);
    if (!isFinite(numeric) || numeric <= 0) {
      wrap.classList.add("hidden");
      return false;
    }

    numEl.textContent = formatVisitCount(Math.floor(numeric));
    wrap.classList.remove("hidden");
    return true;
  }

  function hideVisitorCountBadge() {
    const wrap = document.getElementById("visitorCounterWrap");
    if (wrap) wrap.classList.add("hidden");
  }

  function fetchJsonWithTimeout(url, timeoutMs) {
    const hasAbort = typeof AbortController === "function";
    const controller = hasAbort ? new AbortController() : null;
    let timerId = null;

    if (controller && timeoutMs > 0) {
      timerId = setTimeout(function () {
        try {
          controller.abort();
        } catch (e) {}
      }, timeoutMs);
    }

    return fetch(url, {
      method: "GET",
      mode: "cors",
      credentials: "omit",
      cache: "no-store",
      signal: controller ? controller.signal : undefined
    })
      .then(function (res) {
        if (!res.ok) return null;
        return res.json();
      })
      .catch(function () {
        return null;
      })
      .finally(function () {
        if (timerId !== null) clearTimeout(timerId);
      });
  }

  function runVisitorCounter() {
    if (typeof fetch !== "function") {
      hideVisitorCountBadge();
      return;
    }

    const isLocal = isLocalEnvironment();
    let storageAvailable = false;
    let alreadyCounted = false;

    try {
      const testKey = "__hanbali_ss_probe__";
      window.sessionStorage.setItem(testKey, "1");
      window.sessionStorage.removeItem(testKey);
      storageAvailable = true;
      alreadyCounted = window.sessionStorage.getItem(COUNTER_CONFIG.sessionKey) === "1";
    } catch (e) {
      storageAvailable = false;
      alreadyCounted = true; // Fall back to read-only if storage is blocked
    }

    const ns = encodeURIComponent(COUNTER_CONFIG.namespace);
    const key = encodeURIComponent(COUNTER_CONFIG.key);

    // 1) Never increment on localhost / 127.0.0.1 / file: (use read-only /info/ to avoid 404 console noise before first production hit)
    // 2) Only increment once per browser session via sessionStorage (/hit/), then read-only (/get/) on refresh
    const shouldIncrement = !isLocal && storageAvailable && !alreadyCounted;
    const endpoint = shouldIncrement
      ? COUNTER_CONFIG.baseUrl + "/hit/" + ns + "/" + key
      : isLocal
        ? COUNTER_CONFIG.baseUrl + "/info/" + ns + "/" + key
        : COUNTER_CONFIG.baseUrl + "/get/" + ns + "/" + key;

    fetchJsonWithTimeout(endpoint, COUNTER_CONFIG.timeoutMs).then(function (data) {
      if (!data || typeof data.value !== "number" || data.exists === false || data.value <= 0) {
        hideVisitorCountBadge();
        return;
      }

      if (shouldIncrement && storageAvailable) {
        try {
          window.sessionStorage.setItem(COUNTER_CONFIG.sessionKey, "1");
        } catch (e) {}
      }

      renderVisitorCountBadge(data.value);
    });
  }

  // Expose minimal safe helper for inspection/testing without polluting global scope
  window.__encyclopediaAnalytics = {
    isLocalEnvironment: isLocalEnvironment,
    renderVisitorCountBadge: renderVisitorCountBadge,
    hideVisitorCountBadge: hideVisitorCountBadge
  };

  // ==================== 3. NON-BLOCKING POST-LOAD BOOTSTRAP ====================

  function scheduleAnalyticsBootstrap() {
    attachDownloadTracking();

    const startDeferredWork = function () {
      const execute = function () {
        initGoogleAnalyticsIfConfigured();
        runVisitorCounter();
      };
      if (typeof window.requestIdleCallback === "function") {
        window.requestIdleCallback(execute, { timeout: 3000 });
      } else {
        setTimeout(execute, 700);
      }
    };
    const link = document.createElement('link');
link.rel = 'manifest';
link.href = './manifest.webmanifest';
document.head.appendChild(link);


    if (document.readyState === "complete") {
      startDeferredWork();
    } else {
      window.addEventListener("load", startDeferredWork, { once: true });
    }
  }

  scheduleAnalyticsBootstrap();
})();
