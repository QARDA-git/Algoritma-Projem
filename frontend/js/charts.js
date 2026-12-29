/* BütçeTakip — Bağımlılıksız, Tema & Koyu Mod Uyumlu Çevrimdışı Canvas Grafikleri */

const Charts = (() => {
  function cssVar(name, fallback) {
    const val = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    return val || fallback;
  }

  function setupCanvas(canvas) {
    const rect = canvas.getBoundingClientRect();
    const width = Math.max(100, Math.floor(rect.width));
    const height = Math.max(100, Math.floor(rect.height));
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.floor(width * dpr);
    canvas.height = Math.floor(height * dpr);
    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    return { ctx, width, height };
  }

  function drawDonut(canvas, items, currency) {
    if (!canvas) return;
    const { ctx, width, height } = setupCanvas(canvas);
    ctx.clearRect(0, 0, width, height);

    const textCol = cssVar("--text", "#E6EDF3");
    const mutedCol = cssVar("--muted", "#94A3B8");
    const borderCol = cssVar("--border", "rgba(255,255,255,0.12)");
    const cardCol = cssVar("--card", "#121821");

    const positive = (items || []).filter((x) => x.spent > 0);
    const total = positive.reduce((acc, x) => acc + x.spent, 0);

    const cx = width / 2;
    const cy = height / 2;
    const outerR = Math.min(width, height) * 0.42;
    const innerR = outerR * 0.64;

    if (total <= 0) {
      ctx.beginPath();
      ctx.arc(cx, cy, (outerR + innerR) / 2, 0, Math.PI * 2);
      ctx.strokeStyle = borderCol;
      ctx.lineWidth = outerR - innerR;
      ctx.stroke();

      ctx.fillStyle = mutedCol;
      ctx.font = "600 13px " + cssVar("--font-main", "sans-serif");
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText("Bu ay gider yok", cx, cy);
      return;
    }

    let startAngle = -Math.PI / 2;
    for (const item of positive) {
      const slice = (item.spent / total) * Math.PI * 2;
      const endAngle = startAngle + slice;
      ctx.beginPath();
      ctx.arc(cx, cy, outerR, startAngle, endAngle);
      ctx.arc(cx, cy, innerR, endAngle, startAngle, true);
      ctx.closePath();
      ctx.fillStyle = item.color || "#10B981";
      ctx.fill();
      ctx.lineWidth = 2;
      ctx.strokeStyle = cardCol;
      ctx.stroke();
      startAngle = endAngle;
    }

    ctx.fillStyle = mutedCol;
    ctx.font = "500 11.5px " + cssVar("--font-main", "sans-serif");
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText("Toplam Gider", cx, cy - 11);

    ctx.fillStyle = textCol;
    ctx.font = "700 15px " + cssVar("--font-main", "sans-serif");
    ctx.fillText(API.formatMoney(total, currency), cx, cy + 10);
  }

  let annualHitAreas = [];

  function drawAnnualBars(canvas, tooltipEl, months, currency) {
    if (!canvas) return;
    const { ctx, width, height } = setupCanvas(canvas);
    ctx.clearRect(0, 0, width, height);
    annualHitAreas = [];

    const textCol = cssVar("--text", "#E6EDF3");
    const mutedCol = cssVar("--muted", "#94A3B8");
    const borderCol = cssVar("--border", "rgba(255,255,255,0.12)");
    const incomeCol = cssVar("--income", "#10B981");
    const expenseCol = cssVar("--expense", "#EF4444");
    const accentCol = cssVar("--accent", "#10B981");
    const fontFamily = cssVar("--font-main", "sans-serif");

    const pad = { top: 20, right: 16, bottom: 34, left: 68 };
    const plotW = Math.max(40, width - pad.left - pad.right);
    const plotH = Math.max(40, height - pad.top - pad.bottom);

    const maxVal = Math.max(
      100,
      ...months.map((m) => Math.max(m.income || 0, m.expense || 0))
    );
    // Yuvarlak üst tavan
    const mag = Math.pow(10, Math.floor(Math.log10(maxVal)));
    const niceMax = Math.ceil(maxVal / mag) * mag;

    // Yatay ızgara çizgileri
    const steps = 4;
    ctx.font = "500 11px " + fontFamily;
    ctx.textAlign = "right";
    ctx.textBaseline = "middle";
    for (let i = 0; i <= steps; i++) {
      const ratio = i / steps;
      const y = pad.top + plotH - ratio * plotH;
      const val = niceMax * ratio;

      ctx.beginPath();
      ctx.moveTo(pad.left, y);
      ctx.lineTo(pad.left + plotW, y);
      ctx.strokeStyle = borderCol;
      ctx.lineWidth = 1;
      ctx.stroke();

      ctx.fillStyle = mutedCol;
      const shortVal = val >= 1000000
        ? `${(val / 1000000).toFixed(1)}M`
        : val >= 1000
          ? `${(val / 1000).toFixed(val >= 10000 ? 0 : 1)}B`
          : `${Math.round(val)}`;
      ctx.fillText(shortVal, pad.left - 10, y);
    }

    const groupW = plotW / 12;
    const barW = Math.max(6, Math.min(20, groupW * 0.32));
    const gap = Math.max(2, Math.min(6, groupW * 0.08));
    const netPoints = [];

    months.forEach((m, idx) => {
      const gx = pad.left + idx * groupW;
      const centerX = gx + groupW / 2;

      const incH = ((m.income || 0) / niceMax) * plotH;
      const expH = ((m.expense || 0) / niceMax) * plotH;

      const incX = centerX - barW - gap / 2;
      const expX = centerX + gap / 2;

      // Gelir çubuğu
      if (incH > 0) {
        ctx.fillStyle = incomeCol;
        roundTopRect(ctx, incX, pad.top + plotH - incH, barW, incH, 3);
      }

      // Gider çubuğu
      if (expH > 0) {
        ctx.fillStyle = expenseCol;
        roundTopRect(ctx, expX, pad.top + plotH - expH, barW, expH, 3);
      }

      // Net çizgi noktası (0 ile niceMax arasında kırpılır)
      const clampedNet = Math.max(0, Math.min(niceMax, m.net || 0));
      const netY = pad.top + plotH - (clampedNet / niceMax) * plotH;
      netPoints.push({ x: centerX, y: netY });

      // Ay etiketi
      ctx.fillStyle = mutedCol;
      ctx.font = "600 11.5px " + fontFamily;
      ctx.textAlign = "center";
      ctx.textBaseline = "top";
      ctx.fillText(m.shortLabel, centerX, pad.top + plotH + 10);

      annualHitAreas.push({
        x: gx,
        w: groupW,
        cx: centerX,
        month: m,
      });
    });

    // Net trend çizgisi (yalnızca veri varsa)
    if (months.some((m) => m.income > 0 || m.expense > 0)) {
      ctx.beginPath();
      netPoints.forEach((pt, i) => {
        if (i === 0) ctx.moveTo(pt.x, pt.y);
        else ctx.lineTo(pt.x, pt.y);
      });
      ctx.strokeStyle = accentCol;
      ctx.lineWidth = 2;
      ctx.stroke();

      for (const pt of netPoints) {
        ctx.beginPath();
        ctx.arc(pt.x, pt.y, 3, 0, Math.PI * 2);
        ctx.fillStyle = accentCol;
        ctx.fill();
      }
    }

    // Etkileşimli ipucu (tooltip)
    if (!canvas.dataset.boundTooltip) {
      canvas.dataset.boundTooltip = "1";
      canvas.addEventListener("mousemove", (ev) => {
        if (!tooltipEl || !annualHitAreas.length) return;
        const rect = canvas.getBoundingClientRect();
        const mx = ev.clientX - rect.left;
        const hit = annualHitAreas.find((a) => mx >= a.x && mx <= a.x + a.w);
        if (!hit) {
          tooltipEl.hidden = true;
          return;
        }
        const m = hit.month;
        const activeCur = canvas.dataset.currency || "TRY";
        tooltipEl.innerHTML = `
          <div style="font-weight:700;margin-bottom:5px;color:${textCol}">${API.escapeHtml(m.label)}</div>
          <div style="display:flex;justify-content:space-between;gap:12px;"><span>Gelir:</span><strong class="num text-income">${API.formatMoney(m.income, activeCur)}</strong></div>
          <div style="display:flex;justify-content:space-between;gap:12px;"><span>Gider:</span><strong class="num text-expense">${API.formatMoney(m.expense, activeCur)}</strong></div>
          <div style="display:flex;justify-content:space-between;gap:12px;margin-top:4px;padding-top:4px;border-top:1px solid var(--border);"><span>Net:</span><strong class="num">${API.formatMoney(m.net, activeCur)}</strong></div>
        `;
        tooltipEl.hidden = false;
        const left = Math.min(rect.width - 175, Math.max(8, hit.cx - 80));
        tooltipEl.style.left = `${left}px`;
        tooltipEl.style.top = `12px`;
      });
      canvas.addEventListener("mouseleave", () => {
        if (tooltipEl) tooltipEl.hidden = true;
      });
    }
    canvas.dataset.currency = currency;
  }

  function roundTopRect(ctx, x, y, w, h, r) {
    const radius = Math.min(r, w / 2, h);
    ctx.beginPath();
    ctx.moveTo(x, y + h);
    ctx.lineTo(x, y + radius);
    ctx.quadraticCurveTo(x, y, x + radius, y);
    ctx.lineTo(x + w - radius, y);
    ctx.quadraticCurveTo(x + w, y, x + w, y + radius);
    ctx.lineTo(x + w, y + h);
    ctx.closePath();
    ctx.fill();
  }

  return {
    drawDonut,
    drawAnnualBars,
  };
})();
