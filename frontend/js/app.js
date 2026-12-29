/* BütçeTakip Ana Uygulama Denetleyicisi */

(() => {
  const today = new Date();
  const initialMonth = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, "0")}`;

  const state = {
    data: null,
    meta: null,
    summary: null,
    annualReport: null,
    activeTab: "overview",
    activeMonth: initialMonth,
    activeYear: today.getFullYear(),
    selectedCategoryFilter: "all",
    searchQuery: "",
    typeFilter: "all",
    sortBy: "date_desc",
    txModalType: "expense",
    recModalType: "expense",
    lastMarketSnapshot: null,
  };

  // --- Yardımcılar ---

  function toast(message, kind = "ok") {
    const container = document.getElementById("toast-container");
    const el = document.createElement("div");
    el.className = `toast toast--${kind}`;
    el.textContent = message;
    container.appendChild(el);
    setTimeout(() => {
      el.style.opacity = "0";
      el.style.transition = "opacity 220ms ease";
      setTimeout(() => el.remove(), 240);
    }, 3200);
  }

  function hexToRgb(hex) {
    const clean = String(hex || "#10B981").replace("#", "").trim();
    const full = clean.length === 3 ? clean.split("").map((c) => c + c).join("") : clean;
    const intVal = parseInt(full, 16);
    if (Number.isNaN(intVal)) return { r: 16, g: 185, b: 129 };
    return {
      r: (intVal >> 16) & 255,
      g: (intVal >> 8) & 255,
      b: intVal & 255,
    };
  }

  function mixHex(hexA, hexB, weightB) {
    const a = hexToRgb(hexA);
    const b = hexToRgb(hexB);
    const r = Math.round(a.r * (1 - weightB) + b.r * weightB);
    const g = Math.round(a.g * (1 - weightB) + b.g * weightB);
    const bl = Math.round(a.b * (1 - weightB) + b.b * weightB);
    return `rgb(${r}, ${g}, ${bl})`;
  }

  function contrastInk(hex) {
    const { r, g, b } = hexToRgb(hex);
    const luma = (0.299 * r + 0.587 * g + 0.114 * b) / 255;
    return luma > 0.58 ? "#0A0F14" : "#FFFFFF";
  }

  function applyThemeAndFont() {
    if (!state.data || !state.meta) return;
    const settings = state.data.settings;
    const theme = settings.theme || {};
    const mode = theme.mode === "light" ? "light" : "dark";
    const bg = theme.bg || "#0B0F14";
    const card = theme.card || "#121821";
    const accent = theme.button || "#10B981";
    const text = theme.text || "#E6EDF3";

    const root = document.documentElement;
    root.setAttribute("data-mode", mode);

    const textRgb = hexToRgb(text);
    const accentRgb = hexToRgb(accent);
    const surface2 = mode === "dark" ? mixHex(card, "#FFFFFF", 0.05) : mixHex(card, "#000000", 0.035);
    const surface3 = mode === "dark" ? mixHex(card, "#FFFFFF", 0.1) : mixHex(card, "#000000", 0.075);

    root.style.setProperty("--bg", bg);
    root.style.setProperty("--card", card);
    root.style.setProperty("--surface-2", surface2);
    root.style.setProperty("--surface-3", surface3);
    root.style.setProperty("--accent", accent);
    root.style.setProperty("--accent-ink", contrastInk(accent));
    root.style.setProperty("--accent-soft", `rgba(${accentRgb.r}, ${accentRgb.g}, ${accentRgb.b}, 0.15)`);
    root.style.setProperty("--text", text);
    root.style.setProperty("--muted", `rgba(${textRgb.r}, ${textRgb.g}, ${textRgb.b}, ${mode === "dark" ? 0.65 : 0.62})`);
    root.style.setProperty("--border", `rgba(${textRgb.r}, ${textRgb.g}, ${textRgb.b}, ${mode === "dark" ? 0.11 : 0.12})`);
    root.style.setProperty("--border-strong", `rgba(${textRgb.r}, ${textRgb.g}, ${textRgb.b}, ${mode === "dark" ? 0.22 : 0.24})`);
    root.style.setProperty("--table-head", `rgba(${textRgb.r}, ${textRgb.g}, ${textRgb.b}, ${mode === "dark" ? 0.04 : 0.035})`);
    root.style.setProperty("--hover-row", `rgba(${textRgb.r}, ${textRgb.g}, ${textRgb.b}, ${mode === "dark" ? 0.045 : 0.04})`);

    const fontPreset = state.meta.fontPresets[settings.font] || state.meta.fontPresets.system;
    root.style.setProperty("--font-main", fontPreset.stack);

    const metaTheme = document.querySelector('meta[name="theme-color"]');
    if (metaTheme) metaTheme.setAttribute("content", bg);

    // Favicon'u da iki renkli (halkalar=yazı, ok=vurgu) aktif tema renklerine göre canlı güncelle
    updateDynamicFavicon(bg, text, accent);

    // Grafikleri yeni temayla yeniden çiz
    requestAnimationFrame(() => {
      redrawVisibleCharts();
    });
  }

  let _logoLayersCache = null;
  function updateDynamicFavicon(bgHex, textHex, accentHex) {
    const draw = (ringsImg, arrowImg) => {
      const size = 64;
      const canvas = document.createElement("canvas");
      canvas.width = size;
      canvas.height = size;
      const ctx = canvas.getContext("2d");

      // Yuvarlatılmış tema arka planı
      const r = 14;
      ctx.beginPath();
      ctx.moveTo(r, 0);
      ctx.lineTo(size - r, 0);
      ctx.quadraticCurveTo(size, 0, size, r);
      ctx.lineTo(size, size - r);
      ctx.quadraticCurveTo(size, size, size - r, size);
      ctx.lineTo(r, size);
      ctx.quadraticCurveTo(0, size, 0, size - r);
      ctx.lineTo(0, r);
      ctx.quadraticCurveTo(0, 0, r, 0);
      ctx.closePath();
      ctx.fillStyle = bgHex;
      ctx.fill();

      const drawTinted = (img, colorHex) => {
        const layer = document.createElement("canvas");
        layer.width = size;
        layer.height = size;
        const lctx = layer.getContext("2d");
        const pad = 7;
        lctx.drawImage(img, pad, pad, size - pad * 2, size - pad * 2);
        lctx.globalCompositeOperation = "source-in";
        lctx.fillStyle = colorHex;
        lctx.fillRect(0, 0, size, size);
        ctx.drawImage(layer, 0, 0);
      };

      drawTinted(ringsImg, textHex);
      drawTinted(arrowImg, accentHex);

      const link = document.getElementById("dynamic-favicon");
      if (link) link.href = canvas.toDataURL("image/png");
    };

    if (_logoLayersCache) {
      draw(_logoLayersCache.rings, _logoLayersCache.arrow);
      return;
    }
    const ringsImg = new Image();
    const arrowImg = new Image();
    let loaded = 0;
    const onDone = () => {
      loaded += 1;
      if (loaded === 2) {
        _logoLayersCache = { rings: ringsImg, arrow: arrowImg };
        draw(ringsImg, arrowImg);
      }
    };
    ringsImg.onload = onDone;
    arrowImg.onload = onDone;
    ringsImg.src = "/assets/logo-rings.png";
    arrowImg.src = "/assets/logo-arrow.png";
  }

  function currency() {
    return state.data?.settings?.currency || "TRY";
  }

  function updateCurrencyLabels() {
    const cur = currency();
    document.querySelectorAll(".active-cur-label").forEach((el) => {
      el.textContent = cur;
    });
    const topSel = document.getElementById("topbar-currency");
    if (topSel) topSel.value = cur;
  }

  function shiftMonth(ym, delta) {
    const [y, m] = ym.split("-").map(Number);
    const dt = new Date(y, m - 1 + delta, 1);
    return `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, "0")}`;
  }

  // --- Veri Yükleme ---

  async function loadAll(initMarkets = false) {
    const res = await API.getState();
    state.data = res.data;
    state.meta = res.meta;

    applyThemeAndFont();
    updateCurrencyLabels();
    await loadMonthData();

    if (state.activeTab === "annual") {
      await loadAnnualData();
    }

    renderCategoriesTab();
    renderPlanningTab();
    renderSettingsTab();

    if (initMarkets) {
      MarketsWidget.init(
        state.data.settings.markets,
        (marketSnap) => {
          state.lastMarketSnapshot = marketSnap;
          renderFxInfoBox();
        }
      );
    }
  }

  async function loadMonthData() {
    document.getElementById("active-month-input").value = state.activeMonth;
    const res = await API.getSummary(state.activeMonth);
    state.summary = res.summary;
    renderAlerts();
    renderOverviewTab();
    renderCategoriesTab();
    renderPlanningTab();
  }

  async function loadAnnualData() {
    document.getElementById("annual-year-label").textContent = String(state.activeYear);
    const res = await API.getAnnualReport(state.activeYear);
    state.annualReport = res.report;
    renderAnnualTab();
  }

  function redrawVisibleCharts() {
    if (state.activeTab === "overview" && state.summary) {
      const expenseCats = state.summary.categoryBreakdown.filter((c) => c.type === "expense");
      Charts.drawDonut(document.getElementById("chart-monthly-donut"), expenseCats, currency());
    }
    if (state.activeTab === "annual" && state.annualReport) {
      Charts.drawAnnualBars(
        document.getElementById("chart-annual-bars"),
        document.getElementById("annual-chart-tooltip"),
        state.annualReport.months,
        currency()
      );
    }
  }

  // --- Bütçe Uyarıları ---

  function renderAlerts() {
    const banner = document.getElementById("alerts-banner");
    const alerts = state.summary?.alerts || [];
    if (!alerts.length) {
      banner.hidden = true;
      banner.innerHTML = "";
      return;
    }

    banner.hidden = false;
    banner.innerHTML = alerts
      .map((a) => {
        const cls = a.level === "exceeded" ? "alert-item--exceeded" : "alert-item--warning";
        const tag = a.level === "exceeded" ? "BÜTÇE AŞIMI" : "DİKKAT (%80+)";
        const catAttr = a.categoryId ? `data-alert-cat="${API.escapeHtml(a.categoryId)}"` : "";
        return `
          <div class="alert-item ${cls}" ${catAttr}>
            <div>
              <strong>${API.escapeHtml(a.title)}:</strong>
              ${API.escapeHtml(a.message)}
              <span class="text-muted num">(${API.formatMoney(a.spent, currency())} / ${API.formatMoney(a.limit, currency())})</span>
            </div>
            <span class="alert-item__tag">${tag}</span>
          </div>
        `;
      })
      .join("");

    banner.querySelectorAll("[data-alert-cat]").forEach((row) => {
      row.addEventListener("click", () => {
        switchTab("overview");
        state.selectedCategoryFilter = row.dataset.alertCat;
        renderOverviewTab();
      });
    });
  }

  // --- SEKME 1: AYLIK ÖZET ---

  function renderOverviewTab() {
    if (!state.summary || !state.data) return;
    const s = state.summary;
    const cur = currency();

    document.getElementById("overview-heading").textContent = `${API.monthLabelTR(state.activeMonth)} Özeti`;
    document.getElementById("overview-subtitle").textContent = `${s.transactionCount} işlem kaydı • Aktif para birimi: ${cur}`;

    // KPI değerleri
    const netEl = document.getElementById("kpi-net");
    netEl.textContent = API.formatMoney(s.netBalance, cur);
    netEl.className = `kpi-card__value num ${s.netBalance > 0 ? "text-income" : s.netBalance < 0 ? "text-expense" : ""}`;

    const netBadge = document.getElementById("kpi-net-badge");
    if (s.netBalance > 0) {
      netBadge.textContent = "Artıda";
      netBadge.className = "badge badge--ok";
    } else if (s.netBalance < 0) {
      netBadge.textContent = "Ekside";
      netBadge.className = "badge badge--exceeded";
    } else {
      netBadge.textContent = "Dengede";
      netBadge.className = "badge";
    }

    document.getElementById("kpi-tx-count").textContent = `${s.transactionCount} işlem kaydı`;
    document.getElementById("kpi-income").textContent = API.formatMoney(s.totalIncome, cur);
    document.getElementById("kpi-expense").textContent = API.formatMoney(s.totalExpense, cur);

    // Genel bütçe kullanımı
    document.getElementById("kpi-budget-limit").textContent =
      s.monthlyBudgetLimit > 0 ? API.formatMoney(s.monthlyBudgetLimit, cur) : "Limitsiz";

    const budgetBadge = document.getElementById("kpi-budget-badge");
    budgetBadge.textContent = s.monthlyBudgetLimit > 0 ? `%${API.formatNumber(s.budgetUsagePercent, 1)}` : "—";
    budgetBadge.className = `badge ${
      s.budgetStatus === "exceeded" ? "badge--exceeded" : s.budgetStatus === "warning" ? "badge--warning" : "badge--ok"
    }`;

    const bar = document.getElementById("kpi-budget-bar");
    bar.style.width = `${Math.min(100, s.budgetUsagePercent)}%`;
    bar.className = `progress-fill ${
      s.budgetStatus === "exceeded" ? "is-exceeded" : s.budgetStatus === "warning" ? "is-warning" : ""
    }`;

    const rem = s.monthlyBudgetLimit - s.totalExpense;
    document.getElementById("kpi-budget-meta").textContent =
      s.monthlyBudgetLimit <= 0
        ? "Bütçe & Kategoriler sekmesinden limit belirleyin"
        : rem >= 0
          ? `Kalan bütçe: ${API.formatMoney(rem, cur)}`
          : `Limit aşımı: ${API.formatMoney(Math.abs(rem), cur)}`;

    // Kategori kartları (tıklanabilir filtre)
    const expenseCats = s.categoryBreakdown.filter((c) => c.type === "expense");
    const cardsGrid = document.getElementById("category-cards-grid");
    const clearBtn = document.getElementById("btn-clear-cat-filter");
    clearBtn.hidden = state.selectedCategoryFilter === "all";

    cardsGrid.innerHTML = expenseCats
      .map((c) => {
        const isSelected = state.selectedCategoryFilter === c.id;
        const statusCls = c.status === "exceeded" ? "is-exceeded" : c.status === "warning" ? "is-warning" : "";
        const fillCls = c.status === "exceeded" ? "is-exceeded" : c.status === "warning" ? "is-warning" : "";
        const pct = Math.min(100, c.percent || 0);
        const limitTxt = c.limit > 0 ? `/ ${API.formatMoney(c.limit, cur)}` : "Limitsiz";
        return `
          <button class="cat-card ${isSelected ? "is-selected" : ""} ${statusCls}" data-cat-card="${API.escapeHtml(c.id)}" type="button">
            <div class="cat-card__head">
              <span class="cat-card__name">
                <span class="dot" style="background:${API.escapeHtml(c.color)}"></span>
                <span>${API.escapeHtml(c.name)}</span>
              </span>
              <span class="badge ${c.status === "exceeded" ? "badge--exceeded" : c.status === "warning" ? "badge--warning" : ""}">
                ${c.limit > 0 ? `%${API.formatNumber(c.percent, 0)}` : `${c.txCount}`}
              </span>
            </div>
            <div class="cat-card__amount num">${API.formatMoney(c.spent, cur)}</div>
            <div class="progress-track">
              <div class="progress-fill ${fillCls}" style="width:${pct}%;${!fillCls ? `background:${API.escapeHtml(c.color)}` : ""}"></div>
            </div>
            <div class="cat-card__meta">
              <span>${c.txCount} işlem</span>
              <span class="num">${limitTxt}</span>
            </div>
          </button>
        `;
      })
      .join("");

    cardsGrid.querySelectorAll("[data-cat-card]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const cid = btn.dataset.catCard;
        state.selectedCategoryFilter = state.selectedCategoryFilter === cid ? "all" : cid;
        document.getElementById("tx-cat-filter").value = state.selectedCategoryFilter;
        renderOverviewTab();
      });
    });

    // Donut Grafik + Lejant
    Charts.drawDonut(document.getElementById("chart-monthly-donut"), expenseCats, cur);
    const positiveCats = expenseCats.filter((c) => c.spent > 0).sort((a, b) => b.spent - a.spent);
    const totalExp = positiveCats.reduce((acc, x) => acc + x.spent, 0);
    const legendEl = document.getElementById("donut-legend");
    if (!positiveCats.length) {
      legendEl.innerHTML = `<span class="text-muted" style="grid-column:1/-1;text-align:center;">Henüz gider kaydı yok.</span>`;
    } else {
      legendEl.innerHTML = positiveCats.slice(0, 8).map((c) => {
        const share = totalExp > 0 ? (c.spent / totalExp) * 100 : 0;
        return `
          <div class="legend-item">
            <span class="legend-item__left">
              <span class="dot" style="background:${API.escapeHtml(c.color)}"></span>
              <span class="legend-item__name">${API.escapeHtml(c.name)}</span>
            </span>
            <span class="num text-muted">%${API.formatNumber(share, 1)}</span>
          </div>
        `;
      }).join("");
    }

    // Kategori filtre dropdown'ı doldur
    const catFilterSel = document.getElementById("tx-cat-filter");
    const opts = ['<option value="all">Tüm Kategoriler</option>'].concat(
      state.data.categories.map(
        (c) => `<option value="${API.escapeHtml(c.id)}">${API.escapeHtml(c.name)} (${c.type === "income" ? "Gelir" : "Gider"})</option>`
      )
    );
    catFilterSel.innerHTML = opts.join("");
    catFilterSel.value = state.selectedCategoryFilter;

    renderTransactionsTable();
  }

  function renderTransactionsTable() {
    const tbody = document.getElementById("tx-table-body");
    const emptyEl = document.getElementById("tx-empty-state");
    const cur = currency();
    const catMap = Object.fromEntries(state.data.categories.map((c) => [c.id, c]));

    let rows = state.data.transactions.filter((t) => String(t.date || "").startsWith(state.activeMonth));

    if (state.typeFilter !== "all") {
      rows = rows.filter((t) => t.type === state.typeFilter);
    }
    if (state.selectedCategoryFilter !== "all") {
      rows = rows.filter((t) => t.categoryId === state.selectedCategoryFilter);
    }
    if (state.searchQuery.trim()) {
      const q = state.searchQuery.trim().toLowerCase();
      rows = rows.filter(
        (t) =>
          (t.description || "").toLowerCase().includes(q) ||
          (t.categoryName || "").toLowerCase().includes(q) ||
          (t.date || "").includes(q)
      );
    }

    // Sıralama
    rows.sort((a, b) => {
      switch (state.sortBy) {
        case "date_asc":
          return (a.date || "").localeCompare(b.date || "");
        case "amount_desc":
          return (b.amount || 0) - (a.amount || 0);
        case "amount_asc":
          return (a.amount || 0) - (b.amount || 0);
        case "category_asc":
          return (a.categoryName || "").localeCompare(b.categoryName || "", "tr");
        case "date_desc":
        default:
          return (b.date || "").localeCompare(a.date || "") || (b.createdAt || "").localeCompare(a.createdAt || "");
      }
    });

    const summaryEl = document.getElementById("tx-filter-summary");
    const activeCatName = state.selectedCategoryFilter !== "all" ? catMap[state.selectedCategoryFilter]?.name : null;
    summaryEl.textContent = activeCatName
      ? `"${activeCatName}" kategorisinde ${rows.length} işlem gösteriliyor`
      : `${rows.length} işlem listeleniyor`;

    if (!rows.length) {
      tbody.innerHTML = "";
      emptyEl.hidden = false;
      return;
    }

    emptyEl.hidden = true;
    tbody.innerHTML = rows
      .map((tx) => {
        const catColor = catMap[tx.categoryId]?.color || (tx.type === "income" ? "#10B981" : "#64748B");
        const isInc = tx.type === "income";
        const sign = isInc ? "+" : "−";
        const origHint =
          tx.baseCurrency && tx.baseCurrency !== cur
            ? ` title="Orijinal: ${API.formatMoney(tx.baseAmount, tx.baseCurrency)}"`
            : "";
        return `
          <tr>
            <td class="num">${API.formatDateTR(tx.date)}</td>
            <td>
              <span class="cat-pill">
                <span class="dot" style="background:${API.escapeHtml(catColor)}"></span>
                <span>${API.escapeHtml(tx.categoryName)}</span>
              </span>
            </td>
            <td>${API.escapeHtml(tx.description)}</td>
            <td><span class="type-pill ${isInc ? "type-pill--income" : "type-pill--expense"}">${isInc ? "Gelir" : "Gider"}</span></td>
            <td class="num-col ${isInc ? "text-income" : "text-expense"}"${origHint}><strong>${sign}${API.formatMoney(tx.amount, cur)}</strong></td>
            <td class="actions-col">
              <div class="row-actions">
                <button class="icon-btn icon-btn--xs" data-edit-tx="${API.escapeHtml(tx.id)}" title="Düzenle" aria-label="İşlemi düzenle">
                  <svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><path d="M12 20h9"/><path d="M16.5 3.5a2.12 2.12 0 1 1 3 3L7 19l-4 1 1-4Z"/></svg>
                </button>
                <button class="icon-btn icon-btn--xs" data-del-tx="${API.escapeHtml(tx.id)}" title="Sil" aria-label="İşlemi sil">
                  <svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><path d="M3 6h18"/><path d="M8 6V4h8v2"/><path d="M19 6l-1 14H6L5 6"/></svg>
                </button>
              </div>
            </td>
          </tr>
        `;
      })
      .join("");

    tbody.querySelectorAll("[data-edit-tx]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const tx = state.data.transactions.find((x) => x.id === btn.dataset.editTx);
        if (tx) openTxModal(tx);
      });
    });

    tbody.querySelectorAll("[data-del-tx]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        if (!confirm("Bu işlemi silmek istediğinize emin misiniz?")) return;
        try {
          await API.deleteTransaction(btn.dataset.delTx);
          toast("İşlem silindi.");
          await loadAll();
        } catch (err) {
          toast(err.message, "err");
        }
      });
    });
  }

  // --- SEKME 2: BÜTÇE LİMİTLERİ & KATEGORİLER ---

  function renderCategoriesTab() {
    if (!state.data || !state.summary) return;
    const cur = currency();
    const s = state.summary;

    document.getElementById("input-overall-budget").value = state.data.settings.monthlyBudgetLimit ?? 0;

    const meter = document.getElementById("overall-budget-meter");
    const pct = Math.min(100, s.budgetUsagePercent || 0);
    const fillCls = s.budgetStatus === "exceeded" ? "is-exceeded" : s.budgetStatus === "warning" ? "is-warning" : "";
    meter.innerHTML = `
      <div style="display:flex;justify-content:space-between;font-size:13px;">
        <span>${API.monthLabelTR(state.activeMonth)} Harcaması: <strong class="num">${API.formatMoney(s.totalExpense, cur)}</strong></span>
        <span class="badge ${s.budgetStatus === "exceeded" ? "badge--exceeded" : s.budgetStatus === "warning" ? "badge--warning" : "badge--ok"}">
          %${API.formatNumber(s.budgetUsagePercent, 1)}
        </span>
      </div>
      <div class="progress-track"><div class="progress-fill ${fillCls}" style="width:${pct}%"></div></div>
    `;

    const breakdownById = Object.fromEntries((s.categoryBreakdown || []).map((c) => [c.id, c]));

    // Gider kategorileri
    const expList = document.getElementById("expense-categories-manage");
    const expCats = state.data.categories.filter((c) => c.type === "expense");
    expList.innerHTML = expCats
      .map((cat) => {
        const info = breakdownById[cat.id] || { spent: 0, percent: 0, status: "ok" };
        const fillC = info.status === "exceeded" ? "is-exceeded" : info.status === "warning" ? "is-warning" : "";
        return `
          <div class="manage-row" data-cat-row="${API.escapeHtml(cat.id)}">
            <input type="color" class="cat-edit-color" value="${API.escapeHtml(cat.color)}" aria-label="Kategori rengi" />
            <input type="text" class="cat-edit-name" value="${API.escapeHtml(cat.name)}" aria-label="Kategori adı" />
            <input type="number" class="cat-edit-limit num" min="0" step="0.01" value="${cat.limit}" aria-label="Aylık limit" title="Aylık limit (${cur})" />
            <div>
              <div style="display:flex;justify-content:space-between;font-size:11.5px;margin-bottom:4px;">
                <span class="num">${API.formatMoney(info.spent, cur)}</span>
                <span class="${info.status === "exceeded" ? "text-expense" : info.status === "warning" ? "text-warning" : "text-muted"} num">
                  ${cat.limit > 0 ? `%${API.formatNumber(info.percent, 0)}` : "Limitsiz"}
                </span>
              </div>
              <div class="progress-track"><div class="progress-fill ${fillC}" style="width:${Math.min(100, info.percent || 0)}%"></div></div>
            </div>
            <div class="btn-row">
              <button type="button" class="btn btn--secondary btn--xs" data-save-cat="${API.escapeHtml(cat.id)}">Kaydet</button>
              <button type="button" class="btn btn--danger btn--xs" data-del-cat="${API.escapeHtml(cat.id)}">Sil</button>
            </div>
          </div>
        `;
      })
      .join("");

    // Gelir kategorileri
    const incList = document.getElementById("income-categories-manage");
    const incCats = state.data.categories.filter((c) => c.type === "income");
    incList.innerHTML = incCats
      .map((cat) => `
        <div class="manage-row manage-row--income" data-cat-row="${API.escapeHtml(cat.id)}">
          <input type="color" class="cat-edit-color" value="${API.escapeHtml(cat.color)}" aria-label="Kategori rengi" />
          <input type="text" class="cat-edit-name" value="${API.escapeHtml(cat.name)}" aria-label="Kategori adı" />
          <div class="btn-row">
            <button type="button" class="btn btn--secondary btn--xs" data-save-cat="${API.escapeHtml(cat.id)}">Kaydet</button>
            <button type="button" class="btn btn--danger btn--xs" data-del-cat="${API.escapeHtml(cat.id)}">Sil</button>
          </div>
        </div>
      `)
      .join("");

    document.querySelectorAll("[data-save-cat]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const cid = btn.dataset.saveCat;
        const row = document.querySelector(`[data-cat-row="${cid}"]`);
        const payload = {
          name: row.querySelector(".cat-edit-name").value.trim(),
          color: row.querySelector(".cat-edit-color").value,
        };
        const limInput = row.querySelector(".cat-edit-limit");
        if (limInput) payload.limit = parseFloat(limInput.value || "0");
        try {
          await API.updateCategory(cid, payload);
          toast("Kategori güncellendi.");
          await loadAll();
        } catch (err) {
          toast(err.message, "err");
        }
      });
    });

    document.querySelectorAll("[data-del-cat]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        if (!confirm("Bu kategoriyi silmek istediğinize emin misiniz?")) return;
        try {
          await API.deleteCategory(btn.dataset.delCat);
          toast("Kategori silindi.");
          if (state.selectedCategoryFilter === btn.dataset.delCat) {
            state.selectedCategoryFilter = "all";
          }
          await loadAll();
        } catch (err) {
          toast(err.message, "err");
        }
      });
    });
  }

  // --- SEKME 3: YILLIK RAPOR ---

  function renderAnnualTab() {
    if (!state.annualReport) return;
    const r = state.annualReport;
    const cur = currency();

    document.getElementById("annual-total-income").textContent = API.formatMoney(r.totals.income, cur);
    document.getElementById("annual-avg-income").textContent = `Aylık ort: ${API.formatMoney(r.totals.avgMonthlyIncome, cur)}`;
    document.getElementById("annual-total-expense").textContent = API.formatMoney(r.totals.expense, cur);
    document.getElementById("annual-avg-expense").textContent = `Aylık ort: ${API.formatMoney(r.totals.avgMonthlyExpense, cur)}`;

    const netEl = document.getElementById("annual-total-net");
    netEl.textContent = API.formatMoney(r.totals.net, cur);
    netEl.className = `kpi-card__value num ${r.totals.net > 0 ? "text-income" : r.totals.net < 0 ? "text-expense" : ""}`;

    document.getElementById("annual-savings-rate").textContent = `%${API.formatNumber(r.totals.savingsRate, 1)}`;

    Charts.drawAnnualBars(
      document.getElementById("chart-annual-bars"),
      document.getElementById("annual-chart-tooltip"),
      r.months,
      cur
    );

    const tbody = document.getElementById("annual-table-body");
    tbody.innerHTML = r.months
      .map((m) => `
        <tr class="is-clickable" data-jump-month="${API.escapeHtml(m.month)}">
          <td><strong>${API.escapeHtml(m.label)}</strong></td>
          <td class="num-col text-muted">${m.txCount}</td>
          <td class="num-col text-income">${API.formatMoney(m.income, cur)}</td>
          <td class="num-col text-expense">${API.formatMoney(m.expense, cur)}</td>
          <td class="num-col ${m.net > 0 ? "text-income" : m.net < 0 ? "text-expense" : ""}"><strong>${API.formatMoney(m.net, cur)}</strong></td>
          <td class="num-col">%${API.formatNumber(m.savingsRate, 1)}</td>
        </tr>
      `)
      .join("");

    tbody.querySelectorAll("[data-jump-month]").forEach((tr) => {
      tr.addEventListener("click", async () => {
        state.activeMonth = tr.dataset.jumpMonth;
        switchTab("overview");
        await loadMonthData();
      });
    });
  }

  // --- SEKME 4: HEDEFLER & SABİT İŞLEMLER ---

  function renderPlanningTab() {
    if (!state.data) return;
    const cur = currency();

    // Tasarruf hedefleri
    const goalsList = document.getElementById("goals-list");
    const goalsEmpty = document.getElementById("goals-empty");
    const goals = state.data.goals || [];
    goalsEmpty.hidden = goals.length > 0;

    goalsList.innerHTML = goals
      .map((g) => {
        const pct = g.targetAmount > 0 ? Math.min(100, (g.currentAmount / g.targetAmount) * 100) : 0;
        const done = pct >= 100;
        return `
          <div class="goal-item">
            <div class="goal-item__top">
              <div>
                <div class="goal-item__title">
                  <span class="dot" style="background:${API.escapeHtml(g.color || "#10B981")}"></span>
                  <span>${API.escapeHtml(g.name)}</span>
                  ${done ? '<span class="badge badge--ok">Tamamlandı</span>' : ""}
                </div>
                ${g.deadline || g.note ? `<div class="rec-item__meta">${g.deadline ? `Hedef: ${API.formatDateTR(g.deadline)}` : ""}${g.deadline && g.note ? " • " : ""}${API.escapeHtml(g.note || "")}</div>` : ""}
              </div>
              <div class="row-actions">
                <button class="icon-btn icon-btn--xs" data-edit-goal="${API.escapeHtml(g.id)}" title="Düzenle">
                  <svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><path d="M12 20h9"/><path d="M16.5 3.5a2.12 2.12 0 1 1 3 3L7 19l-4 1 1-4Z"/></svg>
                </button>
                <button class="icon-btn icon-btn--xs" data-del-goal="${API.escapeHtml(g.id)}" title="Sil">
                  <svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><path d="M3 6h18"/><path d="M8 6V4h8v2"/><path d="M19 6l-1 14H6L5 6"/></svg>
                </button>
              </div>
            </div>
            <div class="goal-item__numbers">
              <strong class="num">${API.formatMoney(g.currentAmount, cur)} <span class="text-muted">/ ${API.formatMoney(g.targetAmount, cur)}</span></strong>
              <span class="badge">${`%${API.formatNumber(pct, 1)}`}</span>
            </div>
            <div class="progress-track">
              <div class="progress-fill" style="width:${pct}%;background:${API.escapeHtml(g.color || "#10B981")}"></div>
            </div>
            <div class="goal-contrib">
              <input type="number" min="0.01" step="0.01" placeholder="Birikim tutarı (${cur})" id="contrib-input-${API.escapeHtml(g.id)}" />
              <button type="button" class="btn btn--primary btn--xs" data-contrib-goal="${API.escapeHtml(g.id)}">+ Birikim Ekle</button>
            </div>
          </div>
        `;
      })
      .join("");

    goalsList.querySelectorAll("[data-contrib-goal]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const gid = btn.dataset.contribGoal;
        const input = document.getElementById(`contrib-input-${gid}`);
        const val = parseFloat(input.value || "0");
        if (!val || val <= 0) {
          toast("Lütfen geçerli bir birikim tutarı girin.", "warn");
          return;
        }
        try {
          await API.contributeGoal(gid, val);
          toast("Birikim hedefe eklendi.");
          await loadAll();
        } catch (err) {
          toast(err.message, "err");
        }
      });
    });

    goalsList.querySelectorAll("[data-edit-goal]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const g = state.data.goals.find((x) => x.id === btn.dataset.editGoal);
        if (g) openGoalModal(g);
      });
    });

    goalsList.querySelectorAll("[data-del-goal]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        if (!confirm("Bu tasarruf hedefini silmek istediğinize emin misiniz?")) return;
        try {
          await API.deleteGoal(btn.dataset.delGoal);
          toast("Hedef silindi.");
          await loadAll();
        } catch (err) {
          toast(err.message, "err");
        }
      });
    });

    // Sabit işlemler
    const recList = document.getElementById("recurring-list");
    const recEmpty = document.getElementById("recurring-empty");
    const recs = state.data.recurring || [];
    const appliedIds = new Set(state.summary?.appliedRecurringIds || []);
    recEmpty.hidden = recs.length > 0;

    recList.innerHTML = recs
      .map((r) => {
        const isInc = r.type === "income";
        const isApplied = appliedIds.has(r.id);
        return `
          <div class="rec-item">
            <div class="rec-item__info">
              <div class="rec-item__title">
                <span>${API.escapeHtml(r.description)}</span>
                <span class="type-pill ${isInc ? "type-pill--income" : "type-pill--expense"}">${isInc ? "Gelir" : "Gider"}</span>
                ${isApplied ? '<span class="badge badge--ok">Bu aya uygulandı</span>' : ""}
              </div>
              <div class="rec-item__meta">${API.escapeHtml(r.categoryName)} • Her ayın ${r.dayOfMonth}. günü</div>
            </div>
            <div class="rec-item__right">
              <strong class="num ${isInc ? "text-income" : "text-expense"}">${isInc ? "+" : "−"}${API.formatMoney(r.amount, cur)}</strong>
              <button class="btn btn--secondary btn--xs" data-apply-one-rec="${API.escapeHtml(r.id)}" ${isApplied ? "disabled" : ""}>Uygula</button>
              <button class="icon-btn icon-btn--xs" data-edit-rec="${API.escapeHtml(r.id)}" title="Düzenle">
                <svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><path d="M12 20h9"/><path d="M16.5 3.5a2.12 2.12 0 1 1 3 3L7 19l-4 1 1-4Z"/></svg>
              </button>
              <button class="icon-btn icon-btn--xs" data-del-rec="${API.escapeHtml(r.id)}" title="Sil">
                <svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><path d="M3 6h18"/><path d="M8 6V4h8v2"/><path d="M19 6l-1 14H6L5 6"/></svg>
              </button>
            </div>
          </div>
        `;
      })
      .join("");

    recList.querySelectorAll("[data-apply-one-rec]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          const res = await API.applyRecurring(state.activeMonth, btn.dataset.applyOneRec);
          toast(res.createdCount ? "Sabit işlem seçili aya eklendi." : "Bu işlem bu aya zaten uygulanmış.", res.createdCount ? "ok" : "warn");
          await loadAll();
        } catch (err) {
          toast(err.message, "err");
        }
      });
    });

    recList.querySelectorAll("[data-edit-rec]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const r = state.data.recurring.find((x) => x.id === btn.dataset.editRec);
        if (r) openRecModal(r);
      });
    });

    recList.querySelectorAll("[data-del-rec]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        if (!confirm("Bu sabit işlemi silmek istediğinize emin misiniz?")) return;
        try {
          await API.deleteRecurring(btn.dataset.delRec);
          toast("Sabit işlem silindi.");
          await loadAll();
        } catch (err) {
          toast(err.message, "err");
        }
      });
    });
  }

  // --- SEKME 5: AYARLAR & YEDEK ---

  function renderSettingsTab() {
    if (!state.data || !state.meta) return;
    const settings = state.data.settings;

    document.querySelectorAll("#settings-currency-grid .currency-option").forEach((btn) => {
      btn.classList.toggle("is-active", btn.dataset.currency === settings.currency);
    });
    renderFxInfoBox();

    // Font listesi
    const fontSel = document.getElementById("settings-font-select");
    fontSel.innerHTML = Object.entries(state.meta.fontPresets)
      .map(([k, v]) => `<option value="${API.escapeHtml(k)}">${API.escapeHtml(v.name)}</option>`)
      .join("");
    fontSel.value = settings.font || "system";

    // Hazır temalar
    const presetsGrid = document.getElementById("theme-presets-grid");
    presetsGrid.innerHTML = Object.entries(state.meta.themePresets)
      .map(([key, p]) => {
        const active = settings.themePreset === key ? "is-active" : "";
        return `
          <button type="button" class="theme-swatch ${active}" data-theme-preset="${API.escapeHtml(key)}">
            <div class="theme-swatch__dots">
              <i style="background:${API.escapeHtml(p.bg)}" title="Arka plan"></i>
              <i style="background:${API.escapeHtml(p.card)}" title="Kart"></i>
              <i style="background:${API.escapeHtml(p.button)}" title="Buton"></i>
              <i style="background:${API.escapeHtml(p.text)}" title="Yazı"></i>
            </div>
            <span class="theme-swatch__name">${API.escapeHtml(p.name)}</span>
          </button>
        `;
      })
      .join("");

    presetsGrid.querySelectorAll("[data-theme-preset]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const key = btn.dataset.themePreset;
        const preset = state.meta.themePresets[key];
        try {
          await API.updateSettings({ themePreset: key, theme: preset });
          toast(`Tema uygulandı: ${preset.name}`);
          await loadAll();
        } catch (err) {
          toast(err.message, "err");
        }
      });
    });

    // Özel renk seçiciler
    const t = settings.theme || {};
    setColorPicker("theme-color-bg", "theme-hex-bg", t.bg || "#0B0F14");
    setColorPicker("theme-color-card", "theme-hex-card", t.card || "#121821");
    setColorPicker("theme-color-button", "theme-hex-button", t.button || "#10B981");
    setColorPicker("theme-color-text", "theme-hex-text", t.text || "#E6EDF3");
    document.getElementById("theme-mode-select").value = t.mode === "light" ? "light" : "dark";

    document.getElementById("settings-data-file").textContent = state.meta.dataFile || "butce_verileri.json";
  }

  function renderFxInfoBox() {
    const box = document.getElementById("settings-fx-info");
    if (!box || !state.data) return;
    const rates = state.lastMarketSnapshot?.fxRatesToTry || state.data.settings.lastRatesToTry || {};
    const live = state.lastMarketSnapshot?.fxIsLive;
    const tag = live ? "Canlı kur" : "Referans / kayıtlı kur";
    box.innerHTML = `
      <strong>${tag}:</strong>
      1 USD = <span class="num">${API.formatNumber(rates.USD || 38.5, 4)} ₺</span> •
      1 EUR = <span class="num">${API.formatNumber(rates.EUR || 41.8, 4)} ₺</span> •
      1 GBP = <span class="num">${API.formatNumber(rates.GBP || 49.6, 4)} ₺</span>
    `;
  }

  function setColorPicker(inputId, hexId, value) {
    const inp = document.getElementById(inputId);
    const hex = document.getElementById(hexId);
    if (inp) inp.value = value;
    if (hex) hex.textContent = String(value).toUpperCase();
  }

  // --- Modallar ---

  function populateCategorySelect(selectEl, type, selectedId = null) {
    const list = (state.data?.categories || []).filter((c) => c.type === type);
    selectEl.innerHTML = list
      .map((c) => `<option value="${API.escapeHtml(c.id)}">${API.escapeHtml(c.name)}</option>`)
      .join("");
    if (selectedId && list.some((c) => c.id === selectedId)) {
      selectEl.value = selectedId;
    }
  }

  function openTxModal(existing = null) {
    const modal = document.getElementById("modal-tx");
    document.getElementById("modal-tx-title").textContent = existing ? "İşlemi Düzenle" : "Yeni İşlem Ekle";
    document.getElementById("tx-id").value = existing ? existing.id : "";

    state.txModalType = existing ? existing.type : "expense";
    modal.querySelectorAll("[data-tx-type]").forEach((b) => {
      b.classList.toggle("is-active", b.dataset.txType === state.txModalType);
    });

    populateCategorySelect(document.getElementById("tx-category"), state.txModalType, existing?.categoryId);
    document.getElementById("tx-amount").value = existing ? existing.amount : "";

    // Varsayılan tarih: aktif ayın bugünü (farklı aydaysa o ayın 1'i)
    const defaultDate = state.activeMonth === initialMonth
      ? today.toISOString().slice(0, 10)
      : `${state.activeMonth}-01`;
    document.getElementById("tx-date").value = existing ? existing.date : defaultDate;
    document.getElementById("tx-description").value = existing ? existing.description : "";

    modal.hidden = false;
    document.getElementById("tx-amount").focus();
  }

  function openGoalModal(existing = null) {
    const modal = document.getElementById("modal-goal");
    document.getElementById("modal-goal-title").textContent = existing ? "Hedefi Düzenle" : "Yeni Tasarruf Hedefi";
    document.getElementById("goal-id").value = existing ? existing.id : "";
    document.getElementById("goal-name").value = existing ? existing.name : "";
    document.getElementById("goal-target").value = existing ? existing.targetAmount : "";
    document.getElementById("goal-current").value = existing ? existing.currentAmount : 0;
    document.getElementById("goal-deadline").value = existing ? existing.deadline || "" : "";
    setColorPicker("goal-color", "goal-color-hex", existing ? existing.color || "#10B981" : "#10B981");
    document.getElementById("goal-note").value = existing ? existing.note || "" : "";
    modal.hidden = false;
    document.getElementById("goal-name").focus();
  }

  function openRecModal(existing = null) {
    const modal = document.getElementById("modal-rec");
    document.getElementById("modal-rec-title").textContent = existing ? "Sabit İşlemi Düzenle" : "Yeni Sabit İşlem";
    document.getElementById("rec-id").value = existing ? existing.id : "";
    state.recModalType = existing ? existing.type : "expense";
    modal.querySelectorAll("[data-rec-type]").forEach((b) => {
      b.classList.toggle("is-active", b.dataset.recType === state.recModalType);
    });
    populateCategorySelect(document.getElementById("rec-category"), state.recModalType, existing?.categoryId);
    document.getElementById("rec-amount").value = existing ? existing.amount : "";
    document.getElementById("rec-day").value = existing ? existing.dayOfMonth : 1;
    document.getElementById("rec-description").value = existing ? existing.description : "";
    modal.hidden = false;
    document.getElementById("rec-amount").focus();
  }

  function closeModal(id) {
    const m = document.getElementById(id);
    if (m) m.hidden = true;
  }

  // --- Sekme Geçişi ---

  function switchTab(tabId) {
    state.activeTab = tabId;
    document.querySelectorAll(".nav__btn").forEach((btn) => {
      const active = btn.dataset.tab === tabId;
      btn.classList.toggle("is-active", active);
      if (active) btn.setAttribute("aria-current", "page");
      else btn.removeAttribute("aria-current");
    });

    document.querySelectorAll(".tab-panel").forEach((sec) => {
      sec.hidden = sec.id !== `tab-${tabId}`;
    });

    if (tabId === "annual") {
      loadAnnualData();
    } else if (tabId === "overview") {
      requestAnimationFrame(redrawVisibleCharts);
    }
  }

  // --- Para Birimi Değişimi ---

  async function handleCurrencySwitch(newCurrency) {
    if (!state.data || newCurrency === state.data.settings.currency) return;
    try {
      const res = await API.switchCurrency(newCurrency);
      state.data = res.data;
      state.meta = res.meta;
      updateCurrencyLabels();
      await loadMonthData();
      if (state.activeTab === "annual") await loadAnnualData();
      renderSettingsTab();
      toast(
        `Para birimi ${newCurrency} olarak güncellendi (${res.ratesIsLive ? "canlı kur" : "referans kur"} • kayıpsız).`
      );
    } catch (err) {
      toast(err.message, "err");
      updateCurrencyLabels();
    }
  }

  // --- Olay Dinleyicileri ---

  function bindGlobalEvents() {
    // Sekme butonları
    document.querySelectorAll(".nav__btn").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    });
    document.getElementById("brand-home").addEventListener("click", () => switchTab("overview"));

    // Ay seçici
    document.getElementById("btn-prev-month").addEventListener("click", async () => {
      state.activeMonth = shiftMonth(state.activeMonth, -1);
      await loadMonthData();
    });
    document.getElementById("btn-next-month").addEventListener("click", async () => {
      state.activeMonth = shiftMonth(state.activeMonth, 1);
      await loadMonthData();
    });
    document.getElementById("active-month-input").addEventListener("change", async (e) => {
      if (e.target.value) {
        state.activeMonth = e.target.value;
        await loadMonthData();
      }
    });

    // Üst çubuk para birimi
    document.getElementById("topbar-currency").addEventListener("change", (e) => {
      handleCurrencySwitch(e.target.value);
    });

    // Ayarlar para birimi butonları
    document.querySelectorAll("#settings-currency-grid .currency-option").forEach((btn) => {
      btn.addEventListener("click", () => handleCurrencySwitch(btn.dataset.currency));
    });

    // İşlem ekle butonları
    document.getElementById("btn-open-tx-modal").addEventListener("click", () => openTxModal());
    document.getElementById("btn-empty-add-tx").addEventListener("click", () => openTxModal());

    // Filtreler & sıralama
    document.getElementById("btn-clear-cat-filter").addEventListener("click", () => {
      state.selectedCategoryFilter = "all";
      document.getElementById("tx-cat-filter").value = "all";
      renderOverviewTab();
    });
    document.getElementById("tx-search").addEventListener("input", (e) => {
      state.searchQuery = e.target.value;
      renderTransactionsTable();
    });
    document.getElementById("tx-type-filter").addEventListener("change", (e) => {
      state.typeFilter = e.target.value;
      renderTransactionsTable();
    });
    document.getElementById("tx-cat-filter").addEventListener("change", (e) => {
      state.selectedCategoryFilter = e.target.value;
      renderOverviewTab();
    });
    document.getElementById("tx-sort").addEventListener("change", (e) => {
      state.sortBy = e.target.value;
      renderTransactionsTable();
    });
    document.getElementById("btn-auto-categorize").addEventListener("click", async () => {
      try {
        const res = await API.autoCategorize(true);
        if (res.updated > 0) {
          toast(`${res.updated} işlem açıklamasına göre otomatik kategorize edildi.`);
          await loadAll();
        } else {
          toast("Kategorize edilecek yeni eşleşme bulunamadı.");
        }
      } catch (err) {
        toast(`Kategorize etme hatası: ${err.message}`, "err");
      }
    });

    // Modal kapatma
    document.querySelectorAll("[data-close-modal]").forEach((btn) => {
      btn.addEventListener("click", () => closeModal(btn.dataset.closeModal));
    });
    document.querySelectorAll(".modal-backdrop").forEach((backdrop) => {
      backdrop.addEventListener("click", (e) => {
        if (e.target === backdrop) backdrop.hidden = true;
      });
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        document.querySelectorAll(".modal-backdrop").forEach((m) => (m.hidden = true));
      }
    });

    // İşlem modalı tür seçimi + submit
    document.querySelectorAll("[data-tx-type]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.txModalType = btn.dataset.txType;
        document.querySelectorAll("[data-tx-type]").forEach((b) => b.classList.toggle("is-active", b === btn));
        populateCategorySelect(document.getElementById("tx-category"), state.txModalType);
      });
    });

    document.getElementById("form-tx").addEventListener("submit", async (e) => {
      e.preventDefault();
      const id = document.getElementById("tx-id").value;
      const payload = {
        type: state.txModalType,
        amount: parseFloat(document.getElementById("tx-amount").value),
        date: document.getElementById("tx-date").value,
        categoryId: document.getElementById("tx-category").value,
        description: document.getElementById("tx-description").value.trim(),
      };
      try {
        if (id) {
          await API.updateTransaction(id, payload);
          toast("İşlem güncellendi.");
        } else {
          await API.addTransaction(payload);
          toast("Yeni işlem eklendi.");
        }
        closeModal("modal-tx");
        // Eklenen işlemin ayı farklıysa kullanıcıyı bilgilendir
        if (payload.date && !payload.date.startsWith(state.activeMonth)) {
          state.activeMonth = payload.date.slice(0, 7);
        }
        await loadAll();
      } catch (err) {
        toast(err.message, "err");
      }
    });

    // Genel bütçe limiti formu
    document.getElementById("form-overall-budget").addEventListener("submit", async (e) => {
      e.preventDefault();
      const val = parseFloat(document.getElementById("input-overall-budget").value || "0");
      try {
        await API.updateSettings({ monthlyBudgetLimit: val });
        toast("Genel aylık gider limiti kaydedildi.");
        await loadAll();
      } catch (err) {
        toast(err.message, "err");
      }
    });

    // Yeni kategori formu
    document.getElementById("cat-new-type").addEventListener("change", (e) => {
      document.getElementById("cat-new-limit-wrap").style.display = e.target.value === "income" ? "none" : "flex";
    });
    document.getElementById("cat-new-color").addEventListener("input", (e) => {
      document.getElementById("cat-new-color-hex").textContent = e.target.value.toUpperCase();
    });
    document.getElementById("form-new-category").addEventListener("submit", async (e) => {
      e.preventDefault();
      const type = document.getElementById("cat-new-type").value;
      const payload = {
        name: document.getElementById("cat-new-name").value.trim(),
        type,
        color: document.getElementById("cat-new-color").value,
        limit: type === "expense" ? parseFloat(document.getElementById("cat-new-limit").value || "0") : 0,
      };
      try {
        await API.addCategory(payload);
        e.target.reset();
        setColorPicker("cat-new-color", "cat-new-color-hex", "#10B981");
        document.getElementById("cat-new-limit-wrap").style.display = "flex";
        toast("Yeni kategori eklendi.");
        await loadAll();
      } catch (err) {
        toast(err.message, "err");
      }
    });

    // Yıllık rapor yıl geçişi
    document.getElementById("btn-prev-year").addEventListener("click", async () => {
      state.activeYear -= 1;
      await loadAnnualData();
    });
    document.getElementById("btn-next-year").addEventListener("click", async () => {
      state.activeYear += 1;
      await loadAnnualData();
    });

    // Hedef modalı
    document.getElementById("btn-open-goal-modal").addEventListener("click", () => openGoalModal());
    document.getElementById("goal-color").addEventListener("input", (e) => {
      document.getElementById("goal-color-hex").textContent = e.target.value.toUpperCase();
    });
    document.getElementById("form-goal").addEventListener("submit", async (e) => {
      e.preventDefault();
      const id = document.getElementById("goal-id").value;
      const payload = {
        name: document.getElementById("goal-name").value.trim(),
        targetAmount: parseFloat(document.getElementById("goal-target").value),
        currentAmount: parseFloat(document.getElementById("goal-current").value || "0"),
        deadline: document.getElementById("goal-deadline").value,
        color: document.getElementById("goal-color").value,
        note: document.getElementById("goal-note").value.trim(),
      };
      try {
        if (id) {
          await API.updateGoal(id, payload);
          toast("Tasarruf hedefi güncellendi.");
        } else {
          await API.addGoal(payload);
          toast("Yeni tasarruf hedefi eklendi.");
        }
        closeModal("modal-goal");
        await loadAll();
      } catch (err) {
        toast(err.message, "err");
      }
    });

    // Sabit işlem modalı + tek tıkla uygula
    document.getElementById("btn-open-rec-modal").addEventListener("click", () => openRecModal());
    document.querySelectorAll("[data-rec-type]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.recModalType = btn.dataset.recType;
        document.querySelectorAll("[data-rec-type]").forEach((b) => b.classList.toggle("is-active", b === btn));
        populateCategorySelect(document.getElementById("rec-category"), state.recModalType);
      });
    });
    document.getElementById("form-rec").addEventListener("submit", async (e) => {
      e.preventDefault();
      const id = document.getElementById("rec-id").value;
      const payload = {
        type: state.recModalType,
        amount: parseFloat(document.getElementById("rec-amount").value),
        dayOfMonth: parseInt(document.getElementById("rec-day").value, 10),
        categoryId: document.getElementById("rec-category").value,
        description: document.getElementById("rec-description").value.trim(),
      };
      try {
        if (id) {
          await API.updateRecurring(id, payload);
          toast("Sabit işlem güncellendi.");
        } else {
          await API.addRecurring(payload);
          toast("Sabit işlem tanımlandı.");
        }
        closeModal("modal-rec");
        await loadAll();
      } catch (err) {
        toast(err.message, "err");
      }
    });

    const applyAllHandler = async () => {
      if (!(state.data?.recurring || []).length) {
        toast("Önce 'Hedefler & Sabitler' sekmesinden sabit işlem tanımlayın.", "warn");
        return;
      }
      try {
        const res = await API.applyRecurring(state.activeMonth);
        if (res.createdCount > 0) {
          toast(`${res.createdCount} sabit işlem ${API.monthLabelTR(state.activeMonth)} ayına uygulandı.`);
          await loadAll();
        } else {
          toast("Tüm aktif sabit işlemler bu aya zaten uygulanmış.", "warn");
        }
      } catch (err) {
        toast(err.message, "err");
      }
    };
    document.getElementById("btn-apply-recurring-quick").addEventListener("click", applyAllHandler);
    document.getElementById("btn-apply-all-recurring").addEventListener("click", applyAllHandler);

    // Font seçimi
    document.getElementById("settings-font-select").addEventListener("change", async (e) => {
      try {
        await API.updateSettings({ font: e.target.value });
        state.data.settings.font = e.target.value;
        applyThemeAndFont();
        toast("Yazı tipi güncellendi.");
      } catch (err) {
        toast(err.message, "err");
      }
    });

    // Özel renk canlı önizleme & kaydetme
    const colorBindings = [
      ["theme-color-bg", "theme-hex-bg"],
      ["theme-color-card", "theme-hex-card"],
      ["theme-color-button", "theme-hex-button"],
      ["theme-color-text", "theme-hex-text"],
    ];
    colorBindings.forEach(([inpId, hexId]) => {
      document.getElementById(inpId).addEventListener("input", (e) => {
        document.getElementById(hexId).textContent = e.target.value.toUpperCase();
        previewCustomTheme();
      });
    });
    document.getElementById("theme-mode-select").addEventListener("change", previewCustomTheme);

    document.getElementById("btn-save-custom-theme").addEventListener("click", async () => {
      const theme = readCustomThemeInputs();
      try {
        await API.updateSettings({ themePreset: "custom", theme });
        toast("Özel tema renkleri kaydedildi.");
        await loadAll();
      } catch (err) {
        toast(err.message, "err");
      }
    });

    document.getElementById("btn-reset-theme").addEventListener("click", async () => {
      const preset = state.meta.themePresets.obsidian;
      try {
        await API.updateSettings({ themePreset: "obsidian", theme: preset });
        toast("Varsayılan koyu temaya dönüldü.");
        await loadAll();
      } catch (err) {
        toast(err.message, "err");
      }
    });

    // Yedekleme (JSON & CSV)
    document.getElementById("btn-export-json").addEventListener("click", () => {
      triggerDownload("/api/backup/json", `butce_yedek_${today.toISOString().slice(0, 10)}.json`);
    });

    document.getElementById("input-import-json").addEventListener("change", async (e) => {
      const file = e.target.files?.[0];
      e.target.value = "";
      if (!file) return;
      if (!confirm("Seçilen JSON yedeği mevcut verilerin üzerine yazılacak. Devam edilsin mi?")) return;
      try {
        const text = await file.text();
        const parsed = JSON.parse(text);
        await API.restoreJson(parsed);
        toast("JSON yedeği başarıyla geri yüklendi.");
        await loadAll();
      } catch (err) {
        toast(`Geri yükleme hatası: ${err.message}`, "err");
      }
    });

    document.getElementById("btn-export-csv").addEventListener("click", () => {
      triggerDownload("/api/backup/csv", `butce_islemler_${today.toISOString().slice(0, 10)}.csv`);
    });

    async function readCsvFileText(file) {
      const buffer = await file.arrayBuffer();
      const bytes = new Uint8Array(buffer);
      if (bytes.length >= 2 && bytes[0] === 0xff && bytes[1] === 0xfe) {
        return new TextDecoder("utf-16le").decode(buffer);
      }
      if (bytes.length >= 2 && bytes[0] === 0xfe && bytes[1] === 0xff) {
        return new TextDecoder("utf-16be").decode(buffer);
      }
      try {
        return new TextDecoder("utf-8", { fatal: true }).decode(buffer);
      } catch {
        try {
          return new TextDecoder("windows-1254").decode(buffer);
        } catch {
          return new TextDecoder("iso-8859-9").decode(buffer);
        }
      }
    }

    document.getElementById("input-import-csv").addEventListener("change", async (e) => {
      const file = e.target.files?.[0];
      e.target.value = "";
      if (!file) return;
      try {
        const text = await readCsvFileText(file);
        const res = await API.importCsv(text);
        if (res.imported === 0) {
          toast("CSV dosyasından aktarılacak geçerli işlem bulunamadı.", "err");
        } else {
          const summaryParts = [];
          if (typeof res.incomeCount === "number") summaryParts.push(`${res.incomeCount} gelir`);
          if (typeof res.expenseCount === "number") summaryParts.push(`${res.expenseCount} gider`);
          if (res.autoCategorized > 0) summaryParts.push(`${res.autoCategorized} otomatik kategorize`);
          if (res.skipped > 0) summaryParts.push(`${res.skipped} satır atlandı`);
          const detail = summaryParts.length ? ` (${summaryParts.join(", ")})` : "";
          toast(`${res.imported} işlem CSV'den aktarıldı${detail}.`);
          if (
            res.latestMonth &&
            Array.isArray(res.months) &&
            !res.months.includes(state.activeMonth)
          ) {
            state.activeMonth = res.latestMonth;
            const parsedYear = Number(res.latestMonth.slice(0, 4));
            if (parsedYear > 1900) state.activeYear = parsedYear;
          }
        }
        await loadAll();
      } catch (err) {
        toast(`CSV içe aktarma hatası: ${err.message}`, "err");
      }
    });

    // Pencere boyutu değiştiğinde grafikleri yeniden çiz
    window.addEventListener("resize", () => {
      requestAnimationFrame(redrawVisibleCharts);
    });
  }

  function readCustomThemeInputs() {
    return {
      name: "Özel Tema",
      mode: document.getElementById("theme-mode-select").value === "light" ? "light" : "dark",
      bg: document.getElementById("theme-color-bg").value,
      card: document.getElementById("theme-color-card").value,
      button: document.getElementById("theme-color-button").value,
      text: document.getElementById("theme-color-text").value,
    };
  }

  function previewCustomTheme() {
    if (!state.data) return;
    state.data.settings.theme = readCustomThemeInputs();
    applyThemeAndFont();
  }

  async function triggerDownload(url, fallbackName) {
    try {
      const res = await fetch(url);
      if (!res.ok) throw new Error("Dosya indirilemedi.");
      const blob = await res.blob();
      const objUrl = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = objUrl;
      a.download = fallbackName;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(objUrl), 1500);
      toast(`İndirildi: ${fallbackName}`);
    } catch (err) {
      toast(err.message, "err");
    }
  }

  // --- Başlat ---

  document.addEventListener("DOMContentLoaded", async () => {
    bindGlobalEvents();
    try {
      await loadAll(true);
    } catch (err) {
      toast(`Başlatma hatası: ${err.message}`, "err");
    }
  });
})();
