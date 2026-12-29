/* BütçeTakip REST API İstemcisi ve Biçimlendirme Yardımcıları */

const API = (() => {
  const CURRENCY_META = {
    TRY: { symbol: "₺" },
    USD: { symbol: "$" },
    EUR: { symbol: "€" },
    GBP: { symbol: "£" },
  };

  async function request(url, options = {}) {
    const config = {
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    };
    const res = await fetch(url, config);
    const data = await res.json().catch(() => ({}));
    if (!res.ok || data.ok === false) {
      throw new Error(data.error || `İstek başarısız (${res.status})`);
    }
    return data;
  }

  function formatMoney(value, currency = "TRY") {
    const num = Number(value || 0);
    const cur = CURRENCY_META[currency] || CURRENCY_META.TRY;
    const formatted = Math.abs(num).toLocaleString("tr-TR", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    });
    const sign = num < 0 ? "−" : "";
    return `${sign}${cur.symbol}${formatted}`;
  }

  function formatNumber(value, decimals = 2) {
    return Number(value || 0).toLocaleString("tr-TR", {
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
    });
  }

  function formatDateTR(isoDate) {
    if (!isoDate || isoDate.length < 10) return isoDate || "";
    const [y, m, d] = isoDate.slice(0, 10).split("-");
    return `${d}.${m}.${y}`;
  }

  function monthLabelTR(ym) {
    if (!ym || !ym.includes("-")) return ym || "";
    const months = [
      "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
      "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık",
    ];
    const [y, m] = ym.split("-");
    const idx = parseInt(m, 10) - 1;
    return `${months[idx] || m} ${y}`;
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  return {
    getState: () => request("/api/state"),
    getSummary: (month) => request(`/api/summary?month=${encodeURIComponent(month)}`),
    getAnnualReport: (year) => request(`/api/reports/annual?year=${encodeURIComponent(year)}`),
    getMarkets: (refresh = false) => request(`/api/markets?refresh=${refresh ? "1" : "0"}`),

    addTransaction: (payload) => request("/api/transactions", { method: "POST", body: JSON.stringify(payload) }),
    updateTransaction: (id, payload) => request(`/api/transactions/${encodeURIComponent(id)}`, { method: "PUT", body: JSON.stringify(payload) }),
    deleteTransaction: (id) => request(`/api/transactions/${encodeURIComponent(id)}`, { method: "DELETE" }),
    autoCategorize: (onlyUncategorized = true) =>
      request("/api/transactions/auto-categorize", { method: "POST", body: JSON.stringify({ onlyUncategorized }) }),

    addCategory: (payload) => request("/api/categories", { method: "POST", body: JSON.stringify(payload) }),
    updateCategory: (id, payload) => request(`/api/categories/${encodeURIComponent(id)}`, { method: "PUT", body: JSON.stringify(payload) }),
    deleteCategory: (id) => request(`/api/categories/${encodeURIComponent(id)}`, { method: "DELETE" }),

    addGoal: (payload) => request("/api/goals", { method: "POST", body: JSON.stringify(payload) }),
    updateGoal: (id, payload) => request(`/api/goals/${encodeURIComponent(id)}`, { method: "PUT", body: JSON.stringify(payload) }),
    contributeGoal: (id, amount) => request(`/api/goals/${encodeURIComponent(id)}/contribute`, { method: "POST", body: JSON.stringify({ amount }) }),
    deleteGoal: (id) => request(`/api/goals/${encodeURIComponent(id)}`, { method: "DELETE" }),

    addRecurring: (payload) => request("/api/recurring", { method: "POST", body: JSON.stringify(payload) }),
    updateRecurring: (id, payload) => request(`/api/recurring/${encodeURIComponent(id)}`, { method: "PUT", body: JSON.stringify(payload) }),
    deleteRecurring: (id) => request(`/api/recurring/${encodeURIComponent(id)}`, { method: "DELETE" }),
    applyRecurring: (month, recurringId = null) =>
      request("/api/recurring/apply", { method: "POST", body: JSON.stringify({ month, recurringId }) }),

    updateSettings: (payload) => request("/api/settings", { method: "PUT", body: JSON.stringify(payload) }),
    switchCurrency: (currency) => request("/api/settings/currency", { method: "POST", body: JSON.stringify({ currency }) }),
    saveMarketPreferences: (payload) => request("/api/markets/preferences", { method: "PUT", body: JSON.stringify(payload) }),
    addCustomMarket: (category, code) =>
      request("/api/markets/custom", { method: "POST", body: JSON.stringify({ category, code }) }),
    searchMarkets: (category, q, signal) =>
      request(`/api/markets/search?category=${encodeURIComponent(category)}&q=${encodeURIComponent(q)}`, { signal }),
    removeCustomMarket: (category, code) =>
      request(`/api/markets/custom/${encodeURIComponent(category)}/${encodeURIComponent(code)}`, { method: "DELETE" }),
    openExternalUrl: (url) =>
      request("/api/open-url", { method: "POST", body: JSON.stringify({ url }) }),

    restoreJson: (data) => request("/api/backup/json", { method: "POST", body: JSON.stringify({ data }) }),
    importCsv: (csv) => request("/api/backup/csv", { method: "POST", body: JSON.stringify({ csv }) }),

    formatMoney,
    formatNumber,
    formatDateTR,
    monthLabelTR,
    escapeHtml,
  };
})();
