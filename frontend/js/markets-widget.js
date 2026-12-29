/* Bütçe Takip — Sağ altta 3 sembollü (Döviz & Altın | Kripto | BIST & Hisseler),
   sürüklenebilir, boyutlandırılabilir ve canlı aramalı Piyasalar penceresi */

const MarketsWidget = (() => {
  const DEFAULT_ANCHOR = { right: 16, bottom: 16 };
  const el = {};

  let prefs = {
    activeTab: "fx_gold", // fx_gold | crypto | bist
    mode: "mini", // mini | normal | expanded
    width: 470,
    height: 500,
    anchor: null, // { right, bottom } — pencerenin sağ-alt köşesinin ekrana uzaklığı
  };

  let snapshot = null;
  let refreshTimer = null;
  let onRatesCallback = null;
  let suppressNextClick = false;

  const search = { timer: null, abort: null, seq: 0, results: [], active: -1, query: "" };

  const TAB_CONFIG = {
    fx_gold: {
      category: "forex",
      placeholder: "Para birimi ara: dolar, norveç, riyal, yen, AZN...",
      emptyHint: "Para biriminin adını veya kodunu yazın (ör. kron, manat, dinar).",
      chips: ["NOK", "SEK", "AZN", "CNY", "QAR", "KWD", "RUB"],
    },
    crypto: {
      category: "crypto",
      placeholder: "Coin ara: bitcoin, solana, pepe, SUI...",
      emptyHint: "Coin adını veya sembolünü yazın (ör. polkadot, shiba, LTC).",
      chips: ["SUI", "PEPE", "SHIB", "DOT", "TRX", "LTC", "ARB", "NEAR"],
    },
    bist: {
      category: "stock",
      placeholder: "Şirket ara: aselsan, türk hava, migros, ASTOR...",
      emptyHint: "Şirket adını veya BIST kodunu yazın (ör. pegasus, enerji, SASA).",
      chips: ["ASTOR", "SASA", "PGSUS", "MIATK", "TABGD", "ALTNY", "ENKAI", "MGROS"],
    },
  };

  const $ = (id) => document.getElementById(id);
  const esc = (v) => API.escapeHtml(v);

  function showMsg(text, kind = "ok") {
    const container = $("toast-container");
    if (!container) return;
    const node = document.createElement("div");
    node.className = `toast toast--${kind}`;
    node.textContent = text;
    container.appendChild(node);
    setTimeout(() => {
      node.style.opacity = "0";
      node.style.transition = "opacity 200ms ease";
      setTimeout(() => node.remove(), 220);
    }, 3000);
  }

  // --- Başlatma ---

  function init(initialPrefs, onRatesUpdated) {
    el.root = $("markets-widget");
    el.dock = $("mw-dock");
    el.miniDot = $("mw-mini-dot");
    el.dockFxVal = $("mw-dock-fx-val");
    el.dockBtcVal = $("mw-dock-btc-val");
    el.dockBistVal = $("mw-dock-bist-val");
    el.panel = $("mw-panel");
    el.head = $("mw-head");
    el.subbar = $("mw-subbar");
    el.panelDot = $("mw-panel-dot");
    el.updatedMeta = $("mw-updated-meta");
    el.btnHalkarz = $("mw-btn-halkarz");
    el.searchForm = $("mw-add-form");
    el.searchInput = $("mw-add-input");
    el.searchClear = $("mw-search-clear");
    el.searchSpinner = $("mw-search-spinner");
    el.searchResults = $("mw-search-results");
    el.quickChips = $("mw-quick-chips");
    el.body = $("mw-body");
    el.resizeCorner = $("mw-resize-corner");
    el.resizeTop = $("mw-resize-top");
    el.resizeLeft = $("mw-resize-left");

    onRatesCallback = onRatesUpdated || null;
    applyPrefs(initialPrefs);

    bindEvents();
    applyMode();
    applyActiveTabUI();
    fetchMarkets(false);

    if (refreshTimer) clearInterval(refreshTimer);
    refreshTimer = setInterval(() => fetchMarkets(false), 60000);
  }

  function normAnchor(a) {
    if (a && Number.isFinite(Number(a.right)) && Number.isFinite(Number(a.bottom))) {
      return { right: Number(a.right), bottom: Number(a.bottom) };
    }
    return null;
  }

  function applyPrefs(p) {
    if (!p) return;
    prefs.activeTab = ["fx_gold", "crypto", "bist"].includes(p.activeTab) ? p.activeTab : prefs.activeTab;
    prefs.mode = ["mini", "normal", "expanded"].includes(p.mode) ? p.mode : prefs.mode;
    prefs.width = Number(p.width || prefs.width);
    prefs.height = Number(p.height || prefs.height);
    prefs.anchor = normAnchor(p.anchor);
  }

  // --- Olaylar ---

  function bindEvents() {
    // Sürükleme sonrası oluşan tıklamayı yut (yanlışlıkla sekme açılmasın)
    el.root.addEventListener(
      "click",
      (e) => {
        if (suppressNextClick) {
          suppressNextClick = false;
          e.stopPropagation();
          e.preventDefault();
        }
      },
      true
    );

    document.querySelectorAll("[data-mw-open]").forEach((btn) => {
      btn.addEventListener("click", () => {
        prefs.activeTab = btn.dataset.mwOpen;
        prefs.mode = "normal";
        applyMode();
        applyActiveTabUI();
        renderData();
        persistPrefs();
      });
    });

    document.querySelectorAll("[data-mw-tab]").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (prefs.activeTab === btn.dataset.mwTab) return;
        prefs.activeTab = btn.dataset.mwTab;
        applyActiveTabUI();
        renderData();
        persistPrefs();
      });
    });

    $("mw-btn-minimize").addEventListener("click", () => setMode("mini"));
    $("mw-btn-expand").addEventListener("click", () => setMode(prefs.mode === "expanded" ? "normal" : "expanded"));
    $("mw-btn-refresh").addEventListener("click", () => fetchMarkets(true));
    el.btnHalkarz.addEventListener("click", () => openUrl("https://halkarz.com/"));

    bindSearchEvents();

    makeDraggable(el.dock);
    makeDraggable(el.head);
    makeDraggable(el.subbar);

    el.root.querySelectorAll(".mw-drag-grip").forEach((grip) => {
      grip.addEventListener("dblclick", () => {
        prefs.anchor = null;
        applyPosition();
        persistPrefs();
      });
    });

    setupResizeHandle(el.resizeCorner, true, true);
    setupResizeHandle(el.resizeTop, false, true);
    setupResizeHandle(el.resizeLeft, true, false);

    window.addEventListener("resize", () => applyPosition());
  }

  // --- Konum & Sürükleme ---

  function clampAnchor(right, bottom, w, h) {
    const maxR = Math.max(8, window.innerWidth - w - 8);
    const maxB = Math.max(8, window.innerHeight - h - 8);
    return {
      right: Math.round(Math.min(Math.max(8, right), maxR)),
      bottom: Math.round(Math.min(Math.max(8, bottom), maxB)),
    };
  }

  function applyPosition() {
    if (!el.root) return;
    const a = prefs.anchor || DEFAULT_ANCHOR;
    const rect = el.root.getBoundingClientRect();
    const c = clampAnchor(a.right, a.bottom, rect.width, rect.height);
    el.root.style.right = `${c.right}px`;
    el.root.style.bottom = `${c.bottom}px`;
  }

  function makeDraggable(zone) {
    if (!zone) return;
    zone.addEventListener("pointerdown", (ev) => {
      if (ev.button !== 0) return;
      const onGrip = Boolean(ev.target.closest(".mw-drag-grip"));
      // Panel başlığında düğmeler/sekmeler kendi işini yapsın; alt çubukta düğmeden de sürüklenebilir
      if (!onGrip && zone !== el.dock && ev.target.closest("button, input, a, select, textarea, label")) return;

      const rect = el.root.getBoundingClientRect();
      const startX = ev.clientX;
      const startY = ev.clientY;
      const startRight = window.innerWidth - rect.right;
      const startBottom = window.innerHeight - rect.bottom;
      let dragging = false;

      const onMove = (m) => {
        const dx = m.clientX - startX;
        const dy = m.clientY - startY;
        if (!dragging) {
          if (Math.abs(dx) < 4 && Math.abs(dy) < 4) return;
          dragging = true;
          el.root.classList.add("is-dragging");
          hideResults();
        }
        m.preventDefault();
        const c = clampAnchor(startRight - dx, startBottom - dy, rect.width, rect.height);
        el.root.style.right = `${c.right}px`;
        el.root.style.bottom = `${c.bottom}px`;
      };

      const onUp = () => {
        window.removeEventListener("pointermove", onMove);
        window.removeEventListener("pointerup", onUp);
        window.removeEventListener("pointercancel", onUp);
        if (!dragging) return;
        el.root.classList.remove("is-dragging");
        prefs.anchor = {
          right: parseFloat(el.root.style.right) || DEFAULT_ANCHOR.right,
          bottom: parseFloat(el.root.style.bottom) || DEFAULT_ANCHOR.bottom,
        };
        suppressNextClick = true;
        setTimeout(() => {
          suppressNextClick = false;
        }, 80);
        persistPrefs();
      };

      window.addEventListener("pointermove", onMove);
      window.addEventListener("pointerup", onUp);
      window.addEventListener("pointercancel", onUp);
    });
  }

  function setupResizeHandle(handleEl, resizeX, resizeY) {
    if (!handleEl) return;
    handleEl.addEventListener("pointerdown", (ev) => {
      if (prefs.mode !== "normal") return;
      ev.preventDefault();
      ev.stopPropagation();
      handleEl.setPointerCapture(ev.pointerId);

      const rect = el.root.getBoundingClientRect();
      const startX = ev.clientX;
      const startY = ev.clientY;
      // Sağ-alt köşe sabit kalır; sol/üst kenar ekran dışına taşmasın
      const maxW = Math.min(920, rect.right - 8);
      const maxH = Math.min(780, rect.bottom - 8);

      const onMove = (moveEv) => {
        const dx = startX - moveEv.clientX;
        const dy = startY - moveEv.clientY;
        if (resizeX) {
          prefs.width = Math.max(340, Math.min(maxW, Math.round(rect.width + dx)));
          el.root.style.width = `${prefs.width}px`;
        }
        if (resizeY) {
          prefs.height = Math.max(280, Math.min(maxH, Math.round(rect.height + dy)));
          el.root.style.height = `${prefs.height}px`;
        }
      };

      const onUp = () => {
        handleEl.removeEventListener("pointermove", onMove);
        handleEl.removeEventListener("pointerup", onUp);
        handleEl.removeEventListener("pointercancel", onUp);
        persistPrefs();
      };

      handleEl.addEventListener("pointermove", onMove);
      handleEl.addEventListener("pointerup", onUp);
      handleEl.addEventListener("pointercancel", onUp);
    });
  }

  function setMode(mode) {
    prefs.mode = mode;
    applyMode();
    persistPrefs();
  }

  function applyMode() {
    el.root.classList.remove("is-mini", "is-normal", "is-expanded");
    el.root.classList.add(`is-${prefs.mode}`);

    if (prefs.mode === "mini") {
      el.dock.hidden = false;
      el.panel.hidden = true;
      el.root.style.width = "";
      el.root.style.height = "";
      hideResults();
    } else if (prefs.mode === "normal") {
      el.dock.hidden = true;
      el.panel.hidden = false;
      el.root.style.width = `${prefs.width}px`;
      el.root.style.height = `${prefs.height}px`;
    } else {
      el.dock.hidden = true;
      el.panel.hidden = false;
      el.root.style.width = "";
      el.root.style.height = "";
    }
    applyPosition();
  }

  function applyActiveTabUI() {
    document.querySelectorAll("[data-mw-tab]").forEach((btn) => {
      const active = btn.dataset.mwTab === prefs.activeTab;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-selected", active ? "true" : "false");
    });

    const cfg = TAB_CONFIG[prefs.activeTab] || TAB_CONFIG.fx_gold;
    el.searchInput.placeholder = cfg.placeholder;
    el.btnHalkarz.hidden = prefs.activeTab !== "bist";
    resetSearch();
    renderChips();
  }

  function renderChips() {
    const cfg = TAB_CONFIG[prefs.activeTab] || TAB_CONFIG.fx_gold;
    const pending = cfg.chips.filter((code) => !isAdded(cfg.category, code));
    el.quickChips.hidden = pending.length === 0;
    el.quickChips.innerHTML = pending
      .map((code) => `<button type="button" class="mw-chip" data-quick-add="${esc(code)}">+ ${esc(code)}</button>`)
      .join("");
    el.quickChips.querySelectorAll("[data-quick-add]").forEach((chip) => {
      chip.addEventListener("click", () => addCustomSymbol(chip.dataset.quickAdd));
    });
  }

  // --- Canlı Arama ---

  function bindSearchEvents() {
    el.searchInput.addEventListener("input", scheduleSearch);

    el.searchInput.addEventListener("focus", () => {
      if (el.searchInput.value.trim() && (search.results.length || search.query)) showResults();
    });

    el.searchInput.addEventListener("keydown", (e) => {
      const open = !el.searchResults.hidden;
      if (e.key === "ArrowDown") {
        e.preventDefault();
        if (!open && search.results.length) showResults();
        moveActive(1);
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        moveActive(-1);
      } else if (e.key === "Escape") {
        e.stopPropagation();
        if (open) hideResults();
        else resetSearch();
      }
    });

    el.searchForm.addEventListener("submit", (e) => {
      e.preventDefault();
      const q = el.searchInput.value.trim();
      if (!q) return;
      if (!el.searchResults.hidden && search.results.length && search.query === q) {
        selectResult(search.active >= 0 ? search.active : 0);
      } else {
        clearTimeout(search.timer);
        runSearch(q);
      }
    });

    el.searchClear.addEventListener("click", () => {
      resetSearch();
      el.searchInput.focus();
    });

    document.addEventListener("pointerdown", (e) => {
      if (el.searchForm && !el.searchForm.contains(e.target)) hideResults();
    });
  }

  function scheduleSearch() {
    const q = el.searchInput.value.trim();
    el.searchClear.hidden = !q;
    clearTimeout(search.timer);
    if (!q) {
      if (search.abort) search.abort.abort();
      search.results = [];
      search.query = "";
      el.searchSpinner.hidden = true;
      hideResults();
      return;
    }
    if (el.searchResults.hidden || !search.results.length) {
      el.searchResults.innerHTML = `<div class="mw-result-empty">Aranıyor...</div>`;
      showResults();
    }
    search.timer = setTimeout(() => runSearch(q), 250);
  }

  async function runSearch(q) {
    const cfg = TAB_CONFIG[prefs.activeTab] || TAB_CONFIG.fx_gold;
    if (search.abort) search.abort.abort();
    const controller = new AbortController();
    search.abort = controller;
    const seq = ++search.seq;
    el.searchSpinner.hidden = false;

    try {
      const res = await API.searchMarkets(cfg.category, q, controller.signal);
      if (seq !== search.seq) return;
      search.results = Array.isArray(res.results) ? res.results : [];
      search.query = q;
      search.active = search.results.length ? 0 : -1;
      renderResults();
    } catch (err) {
      if (err && err.name === "AbortError") return;
      if (seq !== search.seq) return;
      search.results = [];
      search.query = q;
      renderResults(err && err.message ? err.message : "Arama yapılamadı.");
    } finally {
      if (seq === search.seq) el.searchSpinner.hidden = true;
    }
  }

  function renderResults(errorMessage) {
    const cfg = TAB_CONFIG[prefs.activeTab] || TAB_CONFIG.fx_gold;
    let html;

    if (errorMessage) {
      html = `<div class="mw-result-empty"><strong>Arama yapılamadı</strong><span>${esc(errorMessage)}</span></div>`;
    } else if (!search.results.length) {
      html = `
        <div class="mw-result-empty">
          <strong>"${esc(search.query)}" için sonuç bulunamadı</strong>
          <span>${esc(cfg.emptyHint)}</span>
        </div>`;
    } else {
      html = search.results
        .map((r, i) => {
          const added = isAdded(cfg.category, r.code);
          const priceTxt =
            r.price !== null && r.price !== undefined && Number(r.price) > 0
              ? `${r.unit || ""}${API.formatNumber(r.price, r.decimals ?? 2)}`
              : "";
          const sub = [r.subtitle, priceTxt].filter(Boolean).join(" • ");
          return `
            <button type="button" class="mw-result ${i === search.active ? "is-active" : ""} ${added ? "is-added" : ""}"
              role="option" id="mw-opt-${i}" aria-selected="${i === search.active ? "true" : "false"}" data-idx="${i}">
              <span class="mw-result__badge">${esc(r.code)}</span>
              <span class="mw-result__info">
                <span class="mw-result__name">${esc(r.name)}</span>
                <span class="mw-result__sub">${esc(sub)}</span>
              </span>
              <span class="mw-result__action">${added ? "✓ Listede" : "+ Ekle"}</span>
            </button>`;
        })
        .join("");
    }

    el.searchResults.innerHTML = html;
    el.searchResults.classList.remove("is-busy");
    showResults();

    el.searchResults.querySelectorAll(".mw-result").forEach((node) => {
      // Odak arama kutusunda kalsın
      node.addEventListener("mousedown", (e) => e.preventDefault());
      node.addEventListener("mouseenter", () => setActive(Number(node.dataset.idx)));
      node.addEventListener("click", () => selectResult(Number(node.dataset.idx)));
    });
  }

  function setActive(idx) {
    search.active = idx;
    el.searchResults.querySelectorAll(".mw-result").forEach((node) => {
      const on = Number(node.dataset.idx) === idx;
      node.classList.toggle("is-active", on);
      node.setAttribute("aria-selected", on ? "true" : "false");
    });
    el.searchInput.setAttribute("aria-activedescendant", idx >= 0 ? `mw-opt-${idx}` : "");
  }

  function moveActive(delta) {
    const n = search.results.length;
    if (!n) return;
    const next = (search.active + delta + n) % n;
    setActive(next);
    const node = $(`mw-opt-${next}`);
    if (node) node.scrollIntoView({ block: "nearest" });
  }

  async function selectResult(idx) {
    const r = search.results[idx];
    if (!r) return;
    const cfg = TAB_CONFIG[prefs.activeTab] || TAB_CONFIG.fx_gold;
    if (isAdded(cfg.category, r.code)) {
      showMsg(`${r.code} zaten listenizde.`, "warn");
      return;
    }
    await addCustomSymbol(r.code);
  }

  function showResults() {
    el.searchResults.hidden = false;
    el.searchInput.setAttribute("aria-expanded", "true");
  }

  function hideResults() {
    if (!el.searchResults) return;
    el.searchResults.hidden = true;
    el.searchInput.setAttribute("aria-expanded", "false");
  }

  function resetSearch() {
    clearTimeout(search.timer);
    if (search.abort) search.abort.abort();
    search.results = [];
    search.query = "";
    search.active = -1;
    if (el.searchInput) el.searchInput.value = "";
    if (el.searchClear) el.searchClear.hidden = true;
    if (el.searchSpinner) el.searchSpinner.hidden = true;
    hideResults();
  }

  function isAdded(category, code) {
    if (!snapshot) return false;
    const list =
      category === "forex" ? snapshot.fx : category === "crypto" ? snapshot.crypto : snapshot.bistStocks;
    const target = String(code || "").toUpperCase();
    return (list || []).some((x) => String(x.code || "").toUpperCase() === target);
  }

  // --- Ekleme / Kaldırma ---

  async function addCustomSymbol(code) {
    const cfg = TAB_CONFIG[prefs.activeTab];
    if (!cfg) return;
    el.searchResults.classList.add("is-busy");
    try {
      const res = await API.addCustomMarket(cfg.category, code);
      if (res.markets) snapshot = res.markets;
      resetSearch();
      renderData();
      showMsg(`${res.added?.code || code} listenize eklendi.`);
    } catch (err) {
      showMsg(err.message, "err");
    } finally {
      el.searchResults.classList.remove("is-busy");
    }
  }

  async function removeCustomSymbol(category, code) {
    try {
      const res = await API.removeCustomMarket(category, code);
      if (res.markets) snapshot = res.markets;
      renderData();
      showMsg(`${code} listeden kaldırıldı.`);
    } catch (err) {
      showMsg(err.message, "err");
    }
  }

  async function openUrl(url) {
    if (!url) return;
    try {
      await API.openExternalUrl(url);
    } catch (_) {
      window.open(url, "_blank", "noopener");
    }
  }

  async function persistPrefs() {
    try {
      await API.saveMarketPreferences({
        activeTab: prefs.activeTab,
        mode: prefs.mode,
        width: prefs.width,
        height: prefs.height,
        anchor: prefs.anchor,
      });
    } catch (_) {
      // Sessizce geç
    }
  }

  // --- Veri ---

  async function fetchMarkets(forceRefresh = false) {
    try {
      if (forceRefresh) el.updatedMeta.textContent = "Yenileniyor...";
      const res = await API.getMarkets(forceRefresh);
      snapshot = res.markets;
      renderData();
      if (onRatesCallback && snapshot) onRatesCallback(snapshot);
    } catch (_) {
      el.updatedMeta.textContent = "Piyasa verisi alınamadı";
    }
  }

  function changeHtml(val) {
    const chg = Number(val || 0);
    const cls = chg > 0 ? "mw-chg--up" : chg < 0 ? "mw-chg--down" : "mw-chg--flat";
    const sign = chg > 0 ? "+" : "";
    return `<span class="mw-chg ${cls}">${sign}${API.formatNumber(chg, 2)}%</span>`;
  }

  function renderData() {
    if (!snapshot) return;

    const isLive = Boolean(snapshot.isLive);
    el.miniDot.classList.toggle("is-live", isLive);
    el.panelDot.classList.toggle("is-live", isLive);
    el.updatedMeta.textContent = `${snapshot.sourceLabel} • ${snapshot.updatedAt}`;

    const qb = snapshot.quickBar || {};
    if (qb.usdTry) el.dockFxVal.textContent = `₺${API.formatNumber(qb.usdTry.price, 2)}`;
    if (qb.btc) el.dockBtcVal.textContent = `$${API.formatNumber(qb.btc.priceUsd, 0)}`;
    if (qb.bist100) el.dockBistVal.textContent = API.formatNumber(qb.bist100.price, 0);

    if (prefs.activeTab === "fx_gold") renderFxGoldTab();
    else if (prefs.activeTab === "crypto") renderCryptoTab();
    else renderBistTab();

    renderChips();
    if (!el.searchResults.hidden && search.results.length) renderResults();
    if (prefs.mode === "mini") applyPosition();
  }

  function removeBtnHtml(category, code, title) {
    return `<button type="button" class="mw-remove-btn" data-rm-cat="${category}" data-rm-code="${esc(code)}" title="${title}">&times;</button>`;
  }

  function renderFxGoldTab() {
    const goldList = snapshot.gold || [];
    const fxList = snapshot.fx || [];

    const goldCards = goldList
      .map((item) => `
        <div class="mw-item">
          <div class="mw-item__top">
            <span class="mw-item__label">${esc(item.label)}</span>
            ${changeHtml(item.changePercent)}
          </div>
          <div class="mw-item__price">${esc(`${item.unit}${API.formatNumber(item.price, item.decimals ?? 2)}`)}</div>
          <div class="mw-item__foot">
            <span class="mw-item__sub">${esc(item.subtitle)}</span>
            <span class="text-muted">${item.isLive ? "Canlı" : "Ref."}</span>
          </div>
        </div>`)
      .join("");

    const fxCards = fxList
      .map((item) => `
        <div class="mw-item">
          <div class="mw-item__top">
            <span class="mw-item__label">${esc(item.label)}</span>
            <div style="display:flex;align-items:center;gap:4px;">
              ${changeHtml(item.changePercent)}
              ${item.isCustom ? removeBtnHtml("forex", item.code, "Kuru kaldır") : ""}
            </div>
          </div>
          <div class="mw-item__price">₺${API.formatNumber(item.price, item.decimals ?? 4)}</div>
          <div class="mw-item__foot">
            <span class="mw-item__sub">${esc(item.name)}</span>
            <span class="text-muted">${item.isLive ? "Canlı" : "Ref."}</span>
          </div>
        </div>`)
      .join("");

    el.body.innerHTML = `
      <div>
        <h3 class="mw-sec-title"><span>Altın &amp; Gümüş Fiyatları</span><span>${goldList.length} kalem</span></h3>
        <div class="mw-grid">${goldCards}</div>
      </div>
      <div>
        <h3 class="mw-sec-title"><span>TL Döviz Kurları</span><span>${fxList.length} kur</span></h3>
        <div class="mw-grid">${fxCards}</div>
      </div>`;
    bindDynamicBodyActions();
  }

  function renderCryptoTab() {
    const list = snapshot.crypto || [];
    const cards = list
      .map((c) => `
        <div class="mw-item mw-item--clickable" data-open-url="${esc(c.investUrl)}">
          <div class="mw-item__top">
            <span class="mw-item__label">${esc(c.code)} <span class="mw-item__sub">(${esc(c.name)})</span></span>
            <div style="display:flex;align-items:center;gap:4px;">
              ${changeHtml(c.changePercent)}
              ${c.isCustom ? removeBtnHtml("crypto", c.code, "Coini kaldır") : ""}
            </div>
          </div>
          <div class="mw-item__price">$${API.formatNumber(c.priceUsd, c.decimals ?? 2)}</div>
          <div class="mw-item__price-sub">≈ ₺${API.formatNumber(c.priceTry, c.priceTry >= 10000 ? 0 : 2)}</div>
          <div class="mw-item__links">
            <button type="button" class="mw-link-btn mw-link-btn--primary" data-open-url="${esc(c.investUrl)}">Al / Sat ↗</button>
            <button type="button" class="mw-link-btn" data-open-url="${esc(c.chartUrl)}">Grafik ↗</button>
          </div>
        </div>`)
      .join("");

    el.body.innerHTML = `
      <div>
        <h3 class="mw-sec-title"><span>Popüler &amp; Takip Edilen Coinler</span><span>${list.length} coin</span></h3>
        <div class="mw-grid">${cards}</div>
      </div>`;
    bindDynamicBodyActions();
  }

  function renderBistTab() {
    const indices = snapshot.bistIndices || [];
    const stocks = snapshot.bistStocks || [];

    const idxCards = indices
      .map((idx) => `
        <div class="mw-item mw-item--clickable" data-open-url="${esc(idx.chartUrl)}">
          <div class="mw-item__top">
            <span class="mw-item__label">${esc(idx.label)}</span>
            ${changeHtml(idx.changePercent)}
          </div>
          <div class="mw-item__price">${API.formatNumber(idx.price, 2)}</div>
          <div class="mw-item__foot">
            <span class="mw-item__sub">${esc(idx.subtitle)}</span>
            <span class="text-muted">Grafik ↗</span>
          </div>
        </div>`)
      .join("");

    const stockCards = stocks
      .map((s) => `
        <div class="mw-item mw-item--clickable" data-open-url="${esc(s.investUrl)}">
          <div class="mw-item__top">
            <span class="mw-item__label">${esc(s.code)}</span>
            <div style="display:flex;align-items:center;gap:4px;">
              ${changeHtml(s.changePercent)}
              ${s.isCustom ? removeBtnHtml("stock", s.code, "Hisseyi kaldır") : ""}
            </div>
          </div>
          <div class="mw-item__sub" title="${esc(s.name)}">${esc(s.name)} • ${esc(s.sector)}</div>
          <div class="mw-item__price">₺${API.formatNumber(s.price, 2)}</div>
          <div class="mw-item__links">
            <button type="button" class="mw-link-btn mw-link-btn--primary" data-open-url="${esc(s.investUrl)}">Yatırım Yap ↗</button>
            <button type="button" class="mw-link-btn" data-open-url="${esc(s.chartUrl)}">Grafik ↗</button>
            <button type="button" class="mw-link-btn" data-open-url="${esc(s.kapUrl)}">KAP ↗</button>
          </div>
        </div>`)
      .join("");

    el.body.innerHTML = `
      <div>
        <h3 class="mw-sec-title"><span>Borsa İstanbul Endeksleri</span><span>${indices.length} endeks</span></h3>
        <div class="mw-grid">${idxCards}</div>
      </div>
      <div>
        <h3 class="mw-sec-title"><span>Popüler &amp; Halka Açık Şirketler (Tıkla → Yatırım)</span><span>${stocks.length} şirket</span></h3>
        <div class="mw-grid">${stockCards}</div>
      </div>`;
    bindDynamicBodyActions();
  }

  function bindDynamicBodyActions() {
    el.body.querySelectorAll("[data-rm-cat]").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        removeCustomSymbol(btn.dataset.rmCat, btn.dataset.rmCode);
      });
    });

    el.body.querySelectorAll("[data-open-url]").forEach((node) => {
      node.addEventListener("click", (e) => {
        e.stopPropagation();
        openUrl(node.dataset.openUrl);
      });
    });
  }

  return {
    init,
  };
})();
