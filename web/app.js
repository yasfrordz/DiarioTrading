/* ==========================================================================
   YasFroRdz v0.15 — Offline Vanilla JS Client
   ========================================================================== */
(() => {
  "use strict";

  const state = {
    view: "panel",
    calYear: new Date().getFullYear(),
    calMonth: new Date().getMonth() + 1,
    calData: null,
    selectedDayIso: null,
    panelAccountId: "",
    panelAsset: "",
    panelBdTab: "account",
    byAccount: [],
    byAsset: [],
    skin: "Violeta",
    dbPath: "",
    skins: ["Violeta", "Tornasol", "Jade", "Blanco", "Dorado"],
    strategies: [],
    emotions: [],
    behaviors: [],
    accounts: [],
    assets: [],
    trades: [],
    stats: null,
    searchQuery: "",
    qDir: "BUY",
    opsDir: "BUY",
    qBehaviors: {
      followed_plan: 1,
      respected_risk: 1,
      followed_rules: 1,
      overtrading: 0,
      moved_sl: 0,
      early_close: 0,
      impulsivity: 0,
      revenge_trading: 0,
    },
    opsBehaviors: {
      followed_plan: 1,
      respected_risk: 1,
      followed_rules: 1,
      overtrading: 0,
      moved_sl: 0,
      early_close: 0,
      impulsivity: 0,
      revenge_trading: 0,
    },
  };

  const QUICK_BEHAVIORS = ["followed_plan", "respected_risk", "followed_rules", "overtrading"];

  const SKIN_PREVIEW = {
    Violeta: "linear-gradient(120deg, #0B0E17 0%, #8B5CF6 50%, #2DD4BF 100%)",
    Tornasol: "linear-gradient(120deg, #101114 0%, #1D2026 32%, #8B5CF6 68%, #2DD4BF 100%)",
    Jade: "linear-gradient(120deg, #050507 0%, #1F2937 55%, #2DD4BF 100%)",
    Blanco: "linear-gradient(120deg, #FFFFFF 0%, #6366F1 55%, #0D9488 100%)",
    Dorado: "linear-gradient(120deg, #0B0B0D 0%, #B8860B 55%, #F5C451 100%)",
  };

  const $ = (id) => document.getElementById(id);

  function fmtMoney(val, showSign = false) {
    const n = Number(val || 0);
    const abs = Math.abs(n).toLocaleString("en-US", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    });
    if (showSign) {
      if (n > 0) return `+$${abs}`;
      if (n < 0) return `-$${abs}`;
      return `$0.00`;
    }
    return n < 0 ? `-$${abs}` : `$${abs}`;
  }

  function fmtPf(val) {
    if (val === null || val === undefined) return "∞";
    const n = Number(val);
    if (!Number.isFinite(n)) return "∞";
    return n.toFixed(2);
  }

  async function withSubmitLock(formEl, asyncFn) {
    if (!formEl || formEl.dataset.submitting === "1") return;
    formEl.dataset.submitting = "1";
    const btns = Array.from(formEl.querySelectorAll('button[type="submit"], input[type="submit"]'));
    btns.forEach((b) => { b.disabled = true; });
    try {
      await asyncFn();
    } finally {
      formEl.dataset.submitting = "0";
      btns.forEach((b) => { b.disabled = false; });
    }
  }

  function fmtDateShort(str) {
    if (!str) return "-";
    const s = String(str);
    const m = s.match(/^(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{2}:\d{2}))?/);
    if (!m) return s;
    return m[4] ? `${m[3]}/${m[2]}/${m[1]} ${m[4]}` : `${m[3]}/${m[2]}/${m[1]}`;
  }

  const esc = escapeHtml;
  function escapeHtml(value) {
    return String(value ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  function intensityLabel(v) {
    const n = Number(v || 5);
    if (n <= 3) return `${n}/10 - Calma`;
    if (n <= 6) return `${n}/10 - Moderada`;
    if (n <= 8) return `${n}/10 - Alta`;
    return `${n}/10 - Muy alta`;
  }

  function todayISO() {
    const d = new Date();
    const pad = (x) => String(x).padStart(2, "0");
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
  }

  function nowLocalInput() {
    const d = new Date();
    const pad = (x) => String(x).padStart(2, "0");
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
  }

  function toast(message, isError = false) {
    const stack = $("toastStack");
    const el = document.createElement("div");
    el.className = `toast${isError ? " error" : ""}`;
    el.textContent = message;
    stack.appendChild(el);
    setTimeout(() => {
      el.style.opacity = "0";
      el.style.transform = "translateY(8px)";
      el.style.transition = "all 0.22s ease";
      setTimeout(() => el.remove(), 240);
    }, 3200);
  }

  async function api(path, options = {}, retries = 2) {
    let lastErr = null;
    for (let attempt = 0; attempt <= retries; attempt++) {
      try {
        const res = await fetch(path, {
          cache: "no-store",
          headers: { "Content-Type": "application/json", ...(options.headers || {}) },
          ...options,
        });
        const text = await res.text();
        let data = {};
        if (text) {
          try {
            data = JSON.parse(text);
          } catch (_) {
            if (!res.ok) {
              throw new Error(`HTTP ${res.status} en ${path}: ${text.slice(0, 140)}`);
            }
          }
        }
        if (!res.ok) {
          const e = new Error(data.error || `HTTP ${res.status} en ${path}`);
          e.status = res.status;
          throw e;
        }
        return data;
      } catch (err) {
        lastErr = err;
        // Reintenta solo ante fallos de red/arranque transitorios
        if (attempt < retries && !err.status && !String(err.message || "").startsWith("HTTP ")) {
          await new Promise((r) => setTimeout(r, 350 * (attempt + 1)));
          continue;
        }
        throw err;
      }
    }
    throw lastErr || new Error(`Error de conexion en ${path}`);
  }

  // ---------- Skin Management ----------
  function applySkin(skin, persist = true) {
    if (!state.skins.includes(skin)) skin = "Violeta";
    state.skin = skin;
    document.documentElement.setAttribute("data-skin", skin);
    const sel = $("skinSelect");
    if (sel) sel.value = skin;
    document.querySelectorAll(".swatch").forEach((sw) => {
      sw.classList.toggle("active", sw.dataset.skin === skin);
    });
    document.querySelectorAll(".theme-card").forEach((tc) => {
      tc.classList.toggle("active", tc.dataset.skin === skin);
    });
    if (persist) {
      api("/api/prefs", { method: "POST", body: JSON.stringify({ skin }) }).catch(() => {});
    }
    // Re-render charts so SVG gradients reflect active skin vars immediately
    if (state.stats) {
      renderSparkline(state.stats.equity_curve || []);
      renderEquityCurve($("panelEquityWrap"), state.stats.equity_curve || [], state.stats.initial_balance || 0);
    }
  }

  function renderThemeCards() {
    const grid = $("themeCardsGrid");
    if (!grid) return;
    grid.innerHTML = state.skins
      .map(
        (s) => `
        <button type="button" class="theme-card${s === state.skin ? " active" : ""}" data-skin="${escapeHtml(s)}">
          <div class="theme-preview" style="background:${SKIN_PREVIEW[s] || SKIN_PREVIEW.Violeta}"></div>
          <span class="theme-name">${escapeHtml(s)}</span>
        </button>
      `
      )
      .join("");
    grid.querySelectorAll(".theme-card").forEach((btn) => {
      btn.addEventListener("click", () => {
        applySkin(btn.dataset.skin, true);
        toast(`Tema cambiado a ${btn.dataset.skin}`);
      });
    });
  }

  // ---------- View Navigation ----------
  function switchView(viewName) {
    state.view = viewName;
    document.querySelectorAll(".view").forEach((v) => v.classList.remove("active"));
    const target = $(`view-${viewName}`);
    if (target) target.classList.add("active");
    document.querySelectorAll(".nav-item").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.view === viewName);
    });
    if (viewName === "calendario") loadCalendar();
    if (viewName === "analisis") loadAnalysis();
    if (viewName === "psicologia") loadPsychology();
    if (viewName === "operaciones") loadFilteredTrades();
  }

  // ---------- Select & Pill Builders ----------
  function fillSelect(el, items, placeholder = null) {
    if (!el) return;
    const prev = el.value;
    let html = placeholder !== null ? `<option value="">${escapeHtml(placeholder)}</option>` : "";
    html += items
      .map((item) => {
        if (typeof item === "string") return `<option value="${escapeHtml(item)}">${escapeHtml(item)}</option>`;
        return `<option value="${escapeHtml(item.value)}">${escapeHtml(item.label)}</option>`;
      })
      .join("");
    el.innerHTML = html;
    if (prev && Array.from(el.options).some((o) => o.value === prev)) {
      el.value = prev;
    }
  }

  function ensureSelectOption(el, value, label = null) {
    if (!el || !value) return;
    const valStr = String(value);
    if (!Array.from(el.options).some((o) => o.value === valStr)) {
      const opt = document.createElement("option");
      opt.value = valStr;
      opt.textContent = label || valStr;
      el.appendChild(opt);
    }
    el.value = valStr;
  }

  function populateSelectors() {
    const activeAccounts = state.accounts.filter((a) => !a.archived);
    const accOpts = activeAccounts.map((a) => ({ value: String(a.id), label: a.name }));
    const allAccOpts = state.accounts.map((a) => ({
      value: String(a.id),
      label: a.archived ? `${a.name} (Archivada)` : a.name,
    }));

    fillSelect($("qAccount"), accOpts);
    fillSelect($("opsAccount"), accOpts);
    fillSelect($("fAccount"), allAccOpts, "Todas las cuentas");
    fillSelect($("panelAccountSelect"), accOpts, "Todas las cuentas");
    fillSelect($("calAccount"), allAccOpts, "Todas las cuentas");
    fillSelect($("anAccount"), allAccOpts, "Todas las cuentas");
    fillSelect($("psAccount"), allAccOpts, "Todas las cuentas");

    const assetSymbols = state.assets.map((a) => String(a.symbol || "").trim().toUpperCase()).filter(Boolean);
    const tradeAssetSymbols = state.trades.map((t) => String(t.asset_symbol || t.asset || "").trim().toUpperCase()).filter(Boolean);
    const allAssetSymbols = Array.from(new Set([...assetSymbols, ...tradeAssetSymbols])).sort();
    fillSelect($("qAsset"), allAssetSymbols);
    fillSelect($("opsAsset"), allAssetSymbols);
    fillSelect($("fAsset"), allAssetSymbols, "Todos los activos");
    fillSelect($("calAsset"), allAssetSymbols, "Todos los activos");
    fillSelect($("anAsset"), allAssetSymbols, "Todos los activos");
    const dl = $("assetsDatalist");
    if (dl) {
      dl.innerHTML = assetSymbols.map((s) => `<option value="${escapeHtml(s)}"></option>`).join("");
    }

    fillSelect($("opsStrategy"), state.strategies);
    fillSelect($("qEmotionBefore"), state.emotions);
    fillSelect($("qEmotionAfter"), state.emotions);
    fillSelect($("opsEmoBefore"), state.emotions);
    fillSelect($("opsEmoDuring"), state.emotions);
    fillSelect($("opsEmoAfter"), state.emotions);
    fillSelect($("refMood"), state.emotions);
  }

  function renderBehaviorPills(container, keys, targetMap) {
    if (!container) return;
    container.innerHTML = keys
      .map((key) => {
        const meta = state.behaviors.find((b) => b.key === key);
        if (!meta) return "";
        const active = Boolean(targetMap[key]);
        const cls = active ? (meta.kind === "positive" ? "on-pos" : "on-neg") : "";
        const icon = active ? (meta.kind === "positive" ? "&#10003;" : "&#10005;") : (meta.kind === "positive" ? "+" : "&bull;");
        return `<button type="button" class="pill-toggle ${cls}" data-key="${key}">${icon} ${escapeHtml(meta.label)}</button>`;
      })
      .join("");
    container.querySelectorAll(".pill-toggle").forEach((btn) => {
      btn.addEventListener("click", () => {
        const k = btn.dataset.key;
        targetMap[k] = targetMap[k] ? 0 : 1;
        renderBehaviorPills(container, keys, targetMap);
      });
    });
  }

  function setSegDir(toggleEl, val, stateKey) {
    state[stateKey] = val;
    if (!toggleEl) return;
    toggleEl.querySelectorAll(".seg-btn").forEach((b) => {
      b.classList.remove("active-buy", "active-sell");
      if (b.dataset.val === val) {
        b.classList.add(val === "BUY" ? "active-buy" : "active-sell");
      }
    });
  }

  function bindSegToggle(toggleId, stateKey) {
    const el = $(toggleId);
    if (!el) return;
    el.querySelectorAll(".seg-btn").forEach((btn) => {
      btn.addEventListener("click", () => setSegDir(el, btn.dataset.val, stateKey));
    });
  }

  // ---------- Badges ----------
  function originBadgeHtml(origin) {
    const o = String(origin || "ESTIMADO").toUpperCase();
    if (o === "REAL") return `<span class="origin-badge real">REAL</span>`;
    if (o === "ESTIMADO") return `<span class="origin-badge estimado">ESTIMADO</span>`;
    return `<span class="origin-badge unknown">NO IDENTIFICADO</span>`;
  }

  function resultBadgeHtml(res) {
    const r = String(res || "BE").toUpperCase();
    if (r === "WIN") return `<span class="badge-pill win">WIN</span>`;
    if (r === "LOSS") return `<span class="badge-pill loss">LOSS</span>`;
    return `<span class="badge-pill be">BE</span>`;
  }

  function dirBadgeHtml(dir) {
    const d = String(dir || "BUY").toUpperCase();
    return `<span class="badge-pill ${d === "BUY" ? "buy" : "sell"}">${d}</span>`;
  }

  function pnlClass(v) {
    const n = Number(v || 0);
    if (n > 0.004) return "pnl-pos";
    if (n < -0.004) return "pnl-neg";
    return "pnl-zero";
  }

  // ---------- SVG Sparkline ----------
  function renderSparkline(curve) {
    const svg = $("pnlSparkline");
    if (!svg) return;
    if (!curve || curve.length < 2) {
      svg.innerHTML = `<path d="M2 28 Q 25 22, 46 24 T 90 12" fill="none" stroke="var(--accent-primary)" stroke-width="2" stroke-opacity="0.4" stroke-linecap="round"/>`;
      return;
    }
    const vals = curve.map((p) => Number(p.equity || 0));
    const min = Math.min(...vals);
    const max = Math.max(...vals);
    const span = max - min || 1;
    const w = 90;
    const h = 34;
    const pts = vals.map((v, i) => [
      2 + (i / (vals.length - 1)) * (w - 4),
      h - 3 - ((v - min) / span) * (h - 7),
    ]);
    const lineD = pts.map((p, i) => `${i === 0 ? "M" : "L"}${p[0].toFixed(1)} ${p[1].toFixed(1)}`).join(" ");
    const areaD = `${lineD} L${pts[pts.length - 1][0].toFixed(1)} ${h} L${pts[0][0].toFixed(1)} ${h} Z`;
    svg.innerHTML = `
      <defs>
        <linearGradient id="spGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="var(--accent-primary)" stop-opacity="0.38"/>
          <stop offset="100%" stop-color="var(--accent-primary)" stop-opacity="0"/>
        </linearGradient>
      </defs>
      <path d="${areaD}" fill="url(#spGrad)"/>
      <path d="${lineD}" fill="none" stroke="var(--accent-primary)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
    `;
  }

  // ---------- Interactive Smooth Bezier Equity Curve ----------
  function buildSmoothPath(pts) {
    if (pts.length === 0) return "";
    if (pts.length === 1) return `M ${pts[0].x} ${pts[0].y}`;
    let d = `M ${pts[0].x.toFixed(2)} ${pts[0].y.toFixed(2)}`;
    for (let i = 0; i < pts.length - 1; i++) {
      const p0 = pts[i];
      const p1 = pts[i + 1];
      const cx = (p0.x + p1.x) / 2;
      d += ` C ${cx.toFixed(2)} ${p0.y.toFixed(2)}, ${cx.toFixed(2)} ${p1.y.toFixed(2)}, ${p1.x.toFixed(2)} ${p1.y.toFixed(2)}`;
    }
    return d;
  }

  function renderEquityCurve(container, curve, initialBalance = 0) {
    if (!container) return;
    if (!curve || curve.length === 0) {
      container.innerHTML = `<div class="empty-state">Registra tu primera operación cerrada para ver la curva de equity interactiva.</div>`;
      return;
    }

    const uid = container.id || "eq";
    const W = 760;
    const H = 240;
    const padL = 68;
    const padR = 24;
    const padT = 22;
    const padB = 34;
    const innerW = W - padL - padR;
    const innerH = H - padT - padB;

    const equities = curve.map((d) => Number(d.equity));
    const minEq = Math.min(initialBalance, ...equities);
    const maxEq = Math.max(initialBalance, ...equities);
    const padVal = Math.max((maxEq - minEq) * 0.14, 10);
    const yMin = minEq - padVal;
    const yMax = maxEq + padVal;
    const ySpan = yMax - yMin || 1;

    const pts = curve.map((d, i) => ({
      x: curve.length === 1 ? padL + innerW / 2 : padL + (i / (curve.length - 1)) * innerW,
      y: padT + (1 - (Number(d.equity) - yMin) / ySpan) * innerH,
      data: d,
    }));

    const linePath = buildSmoothPath(pts);
    const areaPath =
      pts.length > 1
        ? `${linePath} L ${pts[pts.length - 1].x.toFixed(2)} ${(padT + innerH).toFixed(2)} L ${pts[0].x.toFixed(2)} ${(padT + innerH).toFixed(2)} Z`
        : "";

    // Grid lines
    let gridHtml = "";
    for (let g = 0; g <= 4; g++) {
      const y = padT + (g / 4) * innerH;
      const val = yMax - (g / 4) * ySpan;
      gridHtml += `
        <line x1="${padL}" y1="${y.toFixed(1)}" x2="${W - padR}" y2="${y.toFixed(1)}" stroke="var(--chart-grid)" stroke-width="1"/>
        <text x="${padL - 9}" y="${(y + 4).toFixed(1)}" text-anchor="end" fill="var(--text-muted)" font-size="10.5">${fmtMoney(val)}</text>
      `;
    }

    // Subtle bars for per-trade magnitude
    const maxAbsPnl = Math.max(...curve.map((c) => Math.abs(Number(c.pnl || 0))), 1);
    const barW = Math.min(18, Math.max(6, innerW / Math.max(curve.length * 2.8, 1)));
    const barsHtml = pts
      .map((p) => {
        const bh = Math.max(4, (Math.abs(Number(p.data.pnl || 0)) / maxAbsPnl) * 34);
        const bx = p.x - barW / 2;
        const by = padT + innerH - bh;
        const fill = Number(p.data.pnl || 0) >= 0 ? "var(--chart-bar)" : "rgba(244,63,94,0.28)";
        return `<rect x="${bx.toFixed(1)}" y="${by.toFixed(1)}" width="${barW.toFixed(1)}" height="${bh.toFixed(1)}" rx="3" fill="${fill}"/>`;
      })
      .join("");

    // X-axis labels (thin out if many trades)
    const step = Math.max(1, Math.ceil(pts.length / 10));
    const labelsHtml = pts
      .filter((_, idx) => idx % step === 0 || idx === pts.length - 1)
      .map(
        (p) =>
          `<text x="${p.x.toFixed(1)}" y="${H - 10}" text-anchor="middle" fill="var(--text-muted)" font-size="10.5">${escapeHtml(p.data.label)}</text>`
      )
      .join("");

    const dotsHtml = pts
      .map(
        (p, idx) =>
          `<circle class="eq-dot" data-idx="${idx}" cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="4.2" fill="var(--text)" stroke="var(--accent-primary)" stroke-width="2.2" filter="url(#eqGlow-${uid})"/>`
      )
      .join("");

    container.innerHTML = `
      <svg class="equity-svg" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none">
        <defs>
          <linearGradient id="eqStroke-${uid}" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stop-color="var(--accent-secondary)"/>
            <stop offset="58%" stop-color="var(--accent-secondary-bright)"/>
            <stop offset="100%" stop-color="var(--accent-primary)"/>
          </linearGradient>
          <linearGradient id="eqArea-${uid}" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="var(--accent-primary)" stop-opacity="0.28"/>
            <stop offset="65%" stop-color="var(--accent-secondary)" stop-opacity="0.08"/>
            <stop offset="100%" stop-color="var(--accent-secondary)" stop-opacity="0"/>
          </linearGradient>
          <filter id="eqGlow-${uid}" x="-80%" y="-80%" width="260%" height="260%">
            <feGaussianBlur stdDeviation="2.5" result="blur"/>
            <feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge>
          </filter>
        </defs>
        ${gridHtml}
        ${barsHtml}
        ${areaPath ? `<path d="${areaPath}" fill="url(#eqArea-${uid})"/>` : ""}
        <path d="${linePath}" fill="none" stroke="url(#eqStroke-${uid})" stroke-width="3" stroke-linecap="round" filter="url(#eqGlow-${uid})"/>
        <line id="cross-${uid}" x1="0" y1="${padT}" x2="0" y2="${padT + innerH}" stroke="var(--accent-primary)" stroke-width="1.2" stroke-dasharray="4 4" opacity="0"/>
        <circle id="hlDot-${uid}" cx="0" cy="0" r="6.5" fill="var(--accent-primary)" stroke="#fff" stroke-width="2" opacity="0"/>
        ${dotsHtml}
        ${labelsHtml}
        <rect class="eq-hover-zone" x="${padL}" y="${padT}" width="${innerW}" height="${innerH}" fill="transparent" style="cursor:crosshair"/>
      </svg>
    `;

    const svg = container.querySelector("svg");
    const zone = container.querySelector(".eq-hover-zone");
    const cross = $(`cross-${uid}`);
    const hlDot = $(`hlDot-${uid}`);
    const tooltip = $("chartTooltip");

    zone.addEventListener("mousemove", (ev) => {
      const rect = svg.getBoundingClientRect();
      const relX = ((ev.clientX - rect.left) / rect.width) * W;
      let nearest = pts[0];
      let bestDist = Infinity;
      for (const p of pts) {
        const d = Math.abs(p.x - relX);
        if (d < bestDist) {
          bestDist = d;
          nearest = p;
        }
      }
      cross.setAttribute("x1", nearest.x);
      cross.setAttribute("x2", nearest.x);
      cross.setAttribute("opacity", "0.85");
      hlDot.setAttribute("cx", nearest.x);
      hlDot.setAttribute("cy", nearest.y);
      hlDot.setAttribute("opacity", "1");

      const d = nearest.data;
      tooltip.innerHTML = `
        <div class="tt-title">${escapeHtml(d.label)} &bull; ${escapeHtml(d.asset)} (${escapeHtml(d.direction)})</div>
        <div class="tt-val">${fmtMoney(d.equity)} USD</div>
        <div class="tt-meta">P/L op: <strong class="${pnlClass(d.pnl)}">${fmtMoney(d.pnl, true)}</strong> &bull; ${escapeHtml(d.origin)}</div>
        <div class="tt-meta">${escapeHtml(fmtDateShort(d.date))} &bull; ${escapeHtml(d.account)}</div>
      `;
      tooltip.classList.remove("hidden");
      const tx = Math.min(window.innerWidth - 210, ev.clientX + 14);
      const ty = Math.max(12, ev.clientY - 78);
      tooltip.style.left = `${tx}px`;
      tooltip.style.top = `${ty}px`;
    });

    zone.addEventListener("mouseleave", () => {
      cross.setAttribute("opacity", "0");
      hlDot.setAttribute("opacity", "0");
      tooltip.classList.add("hidden");
    });
  }

  // ---------- Render Panel ----------
  function renderPanelBreakdown() {
    const head = $("panelBdHead");
    const body = $("panelBdBody");
    if (!head || !body) return;

    if (state.panelBdTab === "account") {
      head.innerHTML = `<tr><th>Cuenta</th><th>Ops</th><th>W / L / BE</th><th>Win Rate</th><th>P/L Neto</th><th>PF</th><th>Promedio</th><th>Balance</th></tr>`;
      if (!state.byAccount.length) {
        body.innerHTML = `<tr><td colspan="8" class="empty-state">No hay cuentas para mostrar.</td></tr>`;
        return;
      }
      body.innerHTML = state.byAccount
        .map((a) => {
          const sel = String(a.account_id) === String(state.panelAccountId) ? "selected" : "";
          return `
            <tr class="bd-row ${sel}" data-bd-acc="${a.account_id}">
              <td><strong>${escapeHtml(a.name)}</strong></td>
              <td>${a.trades}</td>
              <td><span class="t-win">${a.wins}</span> / <span class="t-loss">${a.losses}</span> / <span class="t-be">${a.be}</span></td>
              <td>${Number(a.win_rate || 0).toFixed(1)}%</td>
              <td class="${pnlClass(a.net)}">${fmtMoney(a.net, true)}</td>
              <td>${fmtPf(a.profit_factor)}</td>
              <td class="${pnlClass(a.avg_net)}">${fmtMoney(a.avg_net, true)}</td>
              <td><strong>${fmtMoney(a.balance)}</strong></td>
            </tr>`;
        })
        .join("");

      body.querySelectorAll("[data-bd-acc]").forEach((tr) => {
        tr.addEventListener("click", async () => {
          const aid = tr.dataset.bdAcc;
          state.panelAccountId = String(state.panelAccountId) === String(aid) ? "" : aid;
          await refreshAll();
        });
      });
    } else {
      head.innerHTML = `<tr><th>Activo</th><th>Ops</th><th>W / L / BE</th><th>Win Rate</th><th>P/L Neto</th><th>PF</th><th>Promedio</th><th>Max DD</th></tr>`;
      if (!state.byAsset.length) {
        body.innerHTML = `<tr><td colspan="8" class="empty-state">No hay operaciones para desglosar por activo.</td></tr>`;
        return;
      }
      body.innerHTML = state.byAsset
        .map((row) => {
          const sel = String(row.asset).toUpperCase() === String(state.panelAsset).toUpperCase() ? "selected" : "";
          return `
            <tr class="bd-row ${sel}" data-bd-asset="${escapeHtml(row.asset)}">
              <td><strong>${escapeHtml(row.asset)}</strong></td>
              <td>${row.trades}</td>
              <td><span class="t-win">${row.wins}</span> / <span class="t-loss">${row.losses}</span> / <span class="t-be">${row.be}</span></td>
              <td>${Number(row.win_rate || 0).toFixed(1)}%</td>
              <td class="${pnlClass(row.net)}">${fmtMoney(row.net, true)}</td>
              <td>${fmtPf(row.profit_factor)}</td>
              <td class="${pnlClass(row.avg_net)}">${fmtMoney(row.avg_net, true)}</td>
              <td>${fmtMoney(row.max_drawdown)}</td>
            </tr>`;
        })
        .join("");

      body.querySelectorAll("[data-bd-asset]").forEach((tr) => {
        tr.addEventListener("click", async () => {
          const sym = tr.dataset.bdAsset;
          state.panelAsset = String(state.panelAsset).toUpperCase() === String(sym).toUpperCase() ? "" : sym;
          await refreshAll();
        });
      });
    }
  }

  function renderPanel() {
    const s = state.stats;
    if (!s) return;

    $("kpiBalance").textContent = fmtMoney(s.estimated_balance);
    const streakEl = $("kpiStreakBadge");
    if (s.streak_count > 0 && s.streak_type !== "NONE") {
      streakEl.textContent = `Racha: ${s.streak_count} ${s.streak_type}`;
      streakEl.className = `kpi-badge ${s.streak_type === "WIN" ? "teal" : "loss"}`;
    } else {
      streakEl.textContent = "Sin racha activa";
      streakEl.className = "kpi-badge teal";
    }

    const netEl = $("kpiNetPnl");
    netEl.textContent = fmtMoney(s.net_pnl, true);
    netEl.className = `kpi-value ${s.net_pnl >= 0 ? "positive" : "negative"}`;
    $("kpiAvgHint").textContent = `Expectancy: ${fmtMoney(s.expectancy, true)}`;
    renderSparkline(s.equity_curve);

    $("kpiWinRate").textContent = `${Number(s.win_rate || 0).toFixed(1)}%`;
    $("kpiWlBe").innerHTML = `<span class="t-win">${s.wins} WIN</span> / <span class="t-loss">${s.losses} LOSS</span> / <span class="t-be">${s.bes} BE</span>`;
    const circumference = 2 * Math.PI * 24;
    const offset = circumference * (1 - Math.max(0, Math.min(100, s.win_rate)) / 100);
    $("winRateArc").style.strokeDashoffset = offset.toFixed(2);

    $("kpiTotalTrades").textContent = String(s.total_trades);
    $("kpiWinCount").textContent = `Win: ${s.wins}`;
    $("kpiLossCount").textContent = `Loss: ${s.losses}`;

    $("kpiProfitFactor").textContent = fmtPf(s.profit_factor);
    $("kpiMaxDd").textContent = `${fmtMoney(s.max_drawdown)} (${Number(s.max_drawdown_pct || 0).toFixed(2)}%)`;

    $("chartOpsCount").textContent = `${s.total_trades} ${s.total_trades === 1 ? "operación" : "operaciones"}`;
    renderEquityCurve($("panelEquityWrap"), s.equity_curve || [], s.initial_balance || 0);

    // Recent Activity Table
    const recent = state.trades.slice(0, 7);
    const accLabel = state.panelAccountId
      ? (state.accounts.find((a) => String(a.id) === String(state.panelAccountId))?.name || "Cuenta")
      : "Todas las cuentas activas";
    const assetLabel = state.panelAsset ? ` &bull; ${state.panelAsset}` : " &bull; Todos los activos";
    $("panelAccountBadge").innerHTML = `${escapeHtml(accLabel)}${assetLabel}`;
    $("panelResetFilterBtn").classList.toggle("hidden", !state.panelAccountId && !state.panelAsset);
    $("panelAccountSelect").value = state.panelAccountId || "";
    $("panelAssetSelect").value = state.panelAsset || "";
    renderPanelBreakdown();

    const tbody = $("recentActivityBody");
    if (recent.length === 0) {
      tbody.innerHTML = `<tr><td colspan="9" class="empty-state">No hay operaciones registradas todavía.</td></tr>`;
      return;
    }
    tbody.innerHTML = recent
      .map(
        (t) => `
        <tr>
          <td>#${String(t.id).padStart(3, "0")}</td>
          <td>${escapeHtml(fmtDateShort(t.closed_at))}</td>
          <td>${escapeHtml(t.account_name || "-")}</td>
          <td><strong>${escapeHtml(t.asset_symbol)}</strong></td>
          <td>${dirBadgeHtml(t.direction)}</td>
          <td>${Number(t.volume).toFixed(2)}</td>
          <td class="${pnlClass(t.pnl_net)}">${fmtMoney(t.pnl_net, true)}</td>
          <td>${originBadgeHtml(t.pnl_origin)}</td>
          <td>${resultBadgeHtml(t.result)}</td>
        </tr>
      `
      )
      .join("");
  }

  // ---------- Render Operaciones ----------
  async function loadFilteredTrades() {
    const params = new URLSearchParams();
    if ($("fAccount").value) params.set("account_id", $("fAccount").value);
    if ($("fAsset").value) params.set("asset", $("fAsset").value);
    if ($("fOrigin").value) params.set("origin", $("fOrigin").value);
    if ($("fDateFrom").value) params.set("date_from", $("fDateFrom").value);
    if ($("fDateTo").value) params.set("date_to", $("fDateTo").value);
    if (state.searchQuery) params.set("search", state.searchQuery);

    const data = await api(`/api/trades?${params.toString()}`);
    renderOpsTable(data.trades || [], data.stats);
  }

  function renderOpsTable(trades, stats) {
    const sum = $("filterSummary");
    if (stats) {
      sum.innerHTML = `
        <span>Resultados: <strong>${stats.total_trades}</strong> operaciones</span>
        <span>|</span>
        <span class="t-win">WIN: ${stats.wins}</span>
        <span class="t-loss">LOSS: ${stats.losses}</span>
        <span class="t-be">BE: ${stats.bes}</span>
        <span>|</span>
        <span>P/L neto: <strong class="${pnlClass(stats.net_pnl)}">${fmtMoney(stats.net_pnl, true)} USD</strong></span>
      `;
    }

    const tbody = $("opsTableBody");
    if (!trades || trades.length === 0) {
      tbody.innerHTML = `<tr><td colspan="13" class="empty-state">No hay operaciones que coincidan con los filtros.</td></tr>`;
      return;
    }

    tbody.innerHTML = trades
      .map(
        (t) => `
        <tr>
          <td>${String(t.id).padStart(3, "0")}</td>
          <td>${escapeHtml(fmtDateShort(t.closed_at))}</td>
          <td>${escapeHtml(t.account_name || "-")}</td>
          <td><strong>${escapeHtml(t.asset_symbol)}</strong></td>
          <td>${dirBadgeHtml(t.direction)}</td>
          <td>${Number(t.volume).toFixed(2)}</td>
          <td>${Number(t.entry_price)}</td>
          <td>${Number(t.exit_price)}</td>
          <td class="${pnlClass(t.pnl_gross)}">${fmtMoney(t.pnl_gross, true)}</td>
          <td class="${pnlClass(t.pnl_net)}">${fmtMoney(t.pnl_net, true)}</td>
          <td>${originBadgeHtml(t.pnl_origin)}</td>
          <td>${resultBadgeHtml(t.result)}</td>
          <td>
            <button type="button" class="icon-action" data-edit="${t.id}" title="Editar">&#9998;</button>
            <button type="button" class="icon-action del" data-del="${t.id}" title="Eliminar">&#128465;</button>
          </td>
        </tr>
      `
      )
      .join("");

    tbody.querySelectorAll("[data-edit]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const trade = trades.find((x) => x.id === Number(btn.dataset.edit));
        if (trade) loadTradeIntoOpsForm(trade);
      });
    });

    tbody.querySelectorAll("[data-del]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const id = btn.dataset.del;
        if (!confirm(`¿Eliminar definitivamente la operación #${id}?`)) return;
        try {
          await api(`/api/trades/${id}`, { method: "DELETE" });
          toast(`Operación #${id} eliminada`);
          await refreshAll();
        } catch (err) {
          toast(err.message, true);
        }
      });
    });
  }

  function loadTradeIntoOpsForm(t) {
    $("opsEditId").value = String(t.id);
    $("opsFormTitle").textContent = `Editando Operación #${String(t.id).padStart(3, "0")}`;
    $("opsSubmitLabel").textContent = "✓ Actualizar operación";
    $("opsCancelEditBtn").classList.remove("hidden");

    $("opsAccount").value = String(t.account_id);
    ensureSelectOption($("opsAsset"), String(t.asset_symbol || t.asset || "").toUpperCase());
    setSegDir($("opsDirToggle"), t.direction, "opsDir");
    $("opsVolume").value = t.volume;
    $("opsEntry").value = t.entry_price;
    $("opsExit").value = t.exit_price;
    $("opsSl").value = t.stop_loss ?? "";
    $("opsTp").value = t.take_profit ?? "";
    $("opsPnlReal").value = t.pnl_real ?? "";
    if ($("opsCommission")) $("opsCommission").value = t.commission ?? "";
    if ($("opsSwap")) $("opsSwap").value = t.swap ?? "";
    if ($("opsFee")) $("opsFee").value = t.fee ?? "";
    if (t.closed_at) {
      $("opsClosedAt").value = t.closed_at.replace(" ", "T").slice(0, 16);
    }
    $("opsStrategy").value = t.strategy || state.strategies[0] || "";
    $("opsIntensity").value = t.emotion_intensity || 5;
    $("opsIntensityLabel").textContent = intensityLabel(t.emotion_intensity || 5);
    $("opsEmoBefore").value = t.emotion_before || "Neutral";
    $("opsEmoDuring").value = t.emotion_during || "Neutral";
    $("opsEmoAfter").value = t.emotion_after || "Neutral";
    $("opsNotes").value = t.setup_notes || "";

    state.behaviors.forEach((b) => {
      state.opsBehaviors[b.key] = t[b.key] ? 1 : 0;
    });
    renderBehaviorPills($("opsBehaviorPills"), state.behaviors.map((b) => b.key), state.opsBehaviors);
    $("view-operaciones").scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function resetOpsForm() {
    $("opsEditId").value = "";
    $("opsFormTitle").textContent = "Registrar Operación Cerrada";
    $("opsSubmitLabel").textContent = "✓ Guardar operación y calcular P/L";
    $("opsCancelEditBtn").classList.add("hidden");
    $("opsTradeForm").reset();
    $("opsVolume").value = "0.01";
    $("opsClosedAt").value = nowLocalInput();
    $("opsIntensity").value = "5";
    $("opsIntensityLabel").textContent = intensityLabel(5);
    setSegDir($("opsDirToggle"), "BUY", "opsDir");
    state.opsBehaviors = {
      followed_plan: 1,
      respected_risk: 1,
      followed_rules: 1,
      overtrading: 0,
      moved_sl: 0,
      early_close: 0,
      impulsivity: 0,
      revenge_trading: 0,
    };
    renderBehaviorPills($("opsBehaviorPills"), state.behaviors.map((b) => b.key), state.opsBehaviors);
  }

  // ---------- Render Trading Calendar (v0.16) ----------
  async function loadCalendar() {
    const params = new URLSearchParams({
      year: String(state.calYear),
      month: String(state.calMonth),
    });
    if ($("calAccount")?.value) params.set("account_id", $("calAccount").value);
    if ($("calAsset")?.value) params.set("asset", $("calAsset").value);

    const data = await api(`/api/calendar?${params.toString()}`);
    state.calData = data;
    renderCalendar(data);
  }

  function renderCalendar(data) {
    if (!data) return;
    $("calMonthLabel").textContent = data.month_label || `${data.month}/${data.year}`;
    const s = data.summary;
    const bestText = s.best_day ? `${fmtMoney(s.best_day.net_pnl, true)}` : "$0.00";
    const bestSub = s.best_day ? fmtDateShort(s.best_day.date) : "Sin operaciones";
    const worstText = s.worst_day ? `${fmtMoney(s.worst_day.net_pnl, true)}` : "$0.00";
    const worstSub = s.worst_day ? fmtDateShort(s.worst_day.date) : "Sin operaciones";

    $("calKpiGrid").innerHTML = `
      <article class="kpi-card neon-border">
        <div class="kpi-label">P/L del mes</div>
        <div class="kpi-value sm ${s.net_pnl >= 0 ? "positive" : "negative"}">${fmtMoney(s.net_pnl, true)}</div>
        <div class="kpi-sub">WR mensual: ${s.win_rate.toFixed(1)}%</div>
      </article>
      <article class="kpi-card">
        <div class="kpi-label">Días WIN / LOSS</div>
        <div class="kpi-value sm"><span class="t-win">${s.win_days}</span> / <span class="t-loss">${s.loss_days}</span></div>
        <div class="kpi-sub">${s.traded_days} días operados (${s.be_days} BE)</div>
      </article>
      <article class="kpi-card">
        <div class="kpi-label">Mejor día</div>
        <div class="kpi-value sm positive">${bestText}</div>
        <div class="kpi-sub">${escapeHtml(bestSub)}</div>
      </article>
      <article class="kpi-card">
        <div class="kpi-label">Peor día</div>
        <div class="kpi-value sm ${s.worst_day && s.worst_day.net_pnl < 0 ? "negative" : ""}">${worstText}</div>
        <div class="kpi-sub">${escapeHtml(worstSub)}</div>
      </article>
      <article class="kpi-card">
        <div class="kpi-label">Promedio / día</div>
        <div class="kpi-value sm ${s.avg_per_traded_day >= 0 ? "positive" : "negative"}">${fmtMoney(s.avg_per_traded_day, true)}</div>
        <div class="kpi-sub">Sobre días operados</div>
      </article>
      <article class="kpi-card">
        <div class="kpi-label">Total ops</div>
        <div class="kpi-value sm">${s.total_trades}</div>
        <div class="kpi-sub">${s.wins}W / ${s.losses}L / ${s.bes}BE</div>
      </article>
    `;

    const grid = $("calGrid");
    const todayStr = todayISO();
    const monthStr = `${String(data.year).padStart(4, "0")}-${String(data.month).padStart(2, "0")}`;
    let html = "";

    for (const wk of data.weeks || []) {
      for (const iso of wk.dates) {
        const isCurrentMonth = iso.startsWith(monthStr);
        const dayNum = Number(iso.slice(8, 10));
        const info = data.days?.[iso] || null;
        const hasTrades = Boolean(info && info.total_trades > 0);
        const hasJournal = Boolean(info && info.has_journal);

        let cls = "cal-cell";
        if (!isCurrentMonth) cls += " outside";
        if (iso === todayStr) cls += " is-today";
        if (isCurrentMonth && hasTrades) {
          if (info.net_pnl > 0.004) cls += " day-win";
          else if (info.net_pnl < -0.004) cls += " day-loss";
          else cls += " day-be";
        }

        const inner = isCurrentMonth
          ? `
            <div class="cal-cell-top">
              <span class="cal-day-num">${dayNum}</span>
              ${hasJournal ? `<span class="cal-journal-dot" title="Tiene reflexión en diario"></span>` : ""}
            </div>
            ${
              hasTrades
                ? `<div>
                    <div class="cal-pnl ${pnlClass(info.net_pnl)}">${fmtMoney(info.net_pnl, true)}</div>
                    <div class="cal-ops">${info.total_trades} op${info.total_trades === 1 ? "" : "s"} &bull; ${info.win_rate.toFixed(0)}%</div>
                  </div>`
                : `<div class="cal-ops">${hasJournal ? "Diario" : "&nbsp;"}</div>`
            }
          `
          : `<div class="cal-cell-top"><span class="cal-day-num">${dayNum}</span></div>`;

        html += `<button type="button" class="${cls}" ${isCurrentMonth ? `data-day="${iso}"` : "disabled"}>${inner}</button>`;
      }

      let wCls = "cal-week-cell";
      if (wk.total_trades > 0) {
        if (wk.net_pnl > 0.004) wCls += " wk-win";
        else if (wk.net_pnl < -0.004) wCls += " wk-loss";
      }
      html += `
        <div class="${wCls}">
          <span class="cal-week-title">Semana ${wk.week_num}</span>
          <span class="cal-week-pnl ${wk.total_trades > 0 ? pnlClass(wk.net_pnl) : ""}">${wk.total_trades > 0 ? fmtMoney(wk.net_pnl, true) : "$0.00"}</span>
          <span class="cal-week-meta">${wk.total_trades} ops &bull; ${wk.traded_days}d</span>
        </div>
      `;
    }

    grid.innerHTML = html;
    grid.querySelectorAll("[data-day]").forEach((btn) => {
      btn.addEventListener("click", () => openDayModal(btn.dataset.day));
    });
  }

  function openDayModal(iso) {
    state.selectedDayIso = iso;
    const info = state.calData?.days?.[iso] || {
      date: iso,
      net_pnl: 0,
      total_trades: 0,
      wins: 0,
      losses: 0,
      bes: 0,
      win_rate: 0,
      has_journal: false,
      journals: [],
      trades: [],
    };
    $("dayModalTitle").textContent = `Detalle del ${fmtDateShort(iso)}`;
    $("dayModalSub").textContent = info.total_trades > 0
      ? `${info.total_trades} operación(es) cerrada(s)`
      : "Sin operaciones registradas este día";

    $("dayModalStats").innerHTML = `
      <div class="day-modal-stat"><div class="kpi-label">P/L Neto</div><div class="kpi-value sm ${pnlClass(info.net_pnl)}">${fmtMoney(info.net_pnl, true)}</div></div>
      <div class="day-modal-stat"><div class="kpi-label">Operaciones</div><div class="kpi-value sm">${info.total_trades}</div></div>
      <div class="day-modal-stat"><div class="kpi-label">Win Rate</div><div class="kpi-value sm">${Number(info.win_rate || 0).toFixed(1)}%</div></div>
      <div class="day-modal-stat"><div class="kpi-label">Desglose</div><div class="kpi-value sm"><span class="t-win">${info.wins}W</span> / <span class="t-loss">${info.losses}L</span> / <span class="t-be">${info.bes}B</span></div></div>
    `;

    const tw = $("dayModalTradesWrap");
    if (!info.trades.length) {
      tw.innerHTML = `<div class="empty-state">No hay operaciones cerradas en esta fecha.</div>`;
    } else {
      tw.innerHTML = `
        <table class="data-table">
          <thead>
            <tr>
              <th>Hora</th><th>Cuenta</th><th>Activo</th><th>Dir</th><th>Vol</th><th>P/L Neto</th><th>Origen</th><th>Res</th>
            </tr>
          </thead>
          <tbody>
            ${info.trades
              .map(
                (t) => `
              <tr>
                <td>${escapeHtml(t.trade_time || "-")}</td>
                <td>${escapeHtml(t.account_name || "-")}</td>
                <td><strong>${escapeHtml(t.asset)}</strong></td>
                <td>${dirBadgeHtml(t.direction)}</td>
                <td>${Number(t.volume).toFixed(2)}</td>
                <td class="${pnlClass(t.net)}">${fmtMoney(t.net, true)}</td>
                <td>${originBadgeHtml(t.pnl_source)}</td>
                <td>${resultBadgeHtml(t.result)}</td>
              </tr>`
              )
              .join("")}
          </tbody>
        </table>
      `;
    }

    const jb = $("dayModalJournalBody");
    if (!info.journals || !info.journals.length) {
      jb.innerHTML = `<div class="muted-p">No hay reflexión guardada en el diario para este día.</div>`;
    } else {
      jb.innerHTML = info.journals
        .map(
          (j) => `
        <div class="reflection-item">
          <div class="reflection-head"><strong>${escapeHtml(j.session || "General")}</strong><span class="badge-pill info">${escapeHtml(fmtDateShort(j.journal_date))}</span></div>
          ${j.summary ? `<div><span class="muted">Resumen:</span> ${escapeHtml(j.summary)}</div>` : ""}
          ${j.did_well ? `<div><span class="muted">Bien hecho:</span> ${escapeHtml(j.did_well)}</div>` : ""}
          ${j.mistakes ? `<div><span class="muted">Errores:</span> ${escapeHtml(j.mistakes)}</div>` : ""}
          ${j.lesson ? `<div><span class="muted">Lección:</span> ${escapeHtml(j.lesson)}</div>` : ""}
          ${j.next_plan ? `<div><span class="muted">Próximo plan:</span> ${escapeHtml(j.next_plan)}</div>` : ""}
        </div>`
        )
        .join("");
    }

    $("dayModalBackdrop").classList.remove("hidden");
  }

  function closeDayModal() {
    $("dayModalBackdrop").classList.add("hidden");
  }

  // ---------- Render Analysis ----------
  function syncAnQuickChips(periodVal) {
    const wrap = $("anQuickChips");
    if (!wrap) return;
    wrap.querySelectorAll(".an-chip").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.period === periodVal);
    });
  }

  function syncAnCompareVisibility() {
    const mode = $("anCompareMode")?.value || "none";
    const wrap = $("anCompareDatesWrap");
    if (!wrap) return;
    wrap.classList.toggle("hidden", mode !== "custom");
  }

  function setAnError(msg) {
    const el = $("anErrorMsg");
    if (!el) return;
    if (!msg) {
      el.textContent = "";
      el.classList.add("hidden");
    } else {
      el.textContent = msg;
      el.classList.remove("hidden");
    }
  }

  function fmtCompareDelta(diff, fmtFn, lowerIsBetter = false) {
    if (diff === null || diff === undefined || !Number.isFinite(diff)) {
      return `<span class="an-delta flat">&bull; —</span>`;
    }
    if (Math.abs(diff) < 1e-9) {
      return `<span class="an-delta flat">&bull; ${fmtFn(0)}</span>`;
    }
    const isUp = diff > 0;
    const isGood = lowerIsBetter ? !isUp : isUp;
    const cls = isGood ? "up" : "down";
    const arrow = isUp ? "▲" : "▼";
    return `<span class="an-delta ${cls}">${arrow} ${fmtFn(diff)}</span>`;
  }

  function renderAnalysisCompare(data) {
    const card = $("anCompareCard");
    const sub = $("anCompareSub");
    const body = $("anCompareBody");
    if (!card || !body) return;

    const mode = data.compare_mode || "none";
    const prev = data.previous;
    const cur = data.current;

    if (mode === "none" || !prev) {
      card.classList.add("hidden");
      body.innerHTML = "";
      if (sub) sub.textContent = "";
      return;
    }

    card.classList.remove("hidden");
    const bDays = data.compare_days_count ? ` (${data.compare_days_count} ${data.compare_days_count === 1 ? "día" : "días"})` : "";
    if (sub) {
      sub.textContent = `${fmtDateShort(data.prev_from)} – ${fmtDateShort(data.prev_to)}${bDays}`;
    }

    const avgA = cur.total_trades > 0 ? cur.net_pnl / cur.total_trades : 0;
    const avgB = prev.total_trades > 0 ? prev.net_pnl / prev.total_trades : 0;

    const pfNumA = (cur.profit_factor !== null && cur.profit_factor !== undefined && Number.isFinite(Number(cur.profit_factor))) ? Number(cur.profit_factor) : null;
    const pfNumB = (prev.profit_factor !== null && prev.profit_factor !== undefined && Number.isFinite(Number(prev.profit_factor))) ? Number(prev.profit_factor) : null;
    const pfDiff = (pfNumA !== null && pfNumB !== null) ? pfNumA - pfNumB : null;

    const hasBoth = cur.total_trades > 0 && prev.total_trades > 0;
    const noOpsNote = !prev.total_trades
      ? `<tr><td colspan="4" class="muted-p">El periodo comparado (B) no tiene operaciones registradas.</td></tr>`
      : (!cur.total_trades ? `<tr><td colspan="4" class="muted-p">El periodo actual (A) no tiene operaciones registradas.</td></tr>` : "");

    const rows = [
      {
        label: "P/L Neto",
        a: fmtMoney(cur.net_pnl, true),
        b: fmtMoney(prev.net_pnl, true),
        d: fmtCompareDelta(cur.net_pnl - prev.net_pnl, (v) => fmtMoney(v, true)),
      },
      {
        label: "Operaciones",
        a: String(cur.total_trades),
        b: String(prev.total_trades),
        d: fmtCompareDelta(cur.total_trades - prev.total_trades, (v) => `${v > 0 ? "+" : ""}${Math.round(v)}`),
      },
      {
        label: "Win Rate",
        a: cur.total_trades > 0 ? `${cur.win_rate.toFixed(1)}%` : "—",
        b: prev.total_trades > 0 ? `${prev.win_rate.toFixed(1)}%` : "—",
        d: hasBoth ? fmtCompareDelta(cur.win_rate - prev.win_rate, (v) => `${v > 0 ? "+" : ""}${v.toFixed(1)}%`) : `<span class="an-delta flat">&bull; —</span>`,
      },
      {
        label: "Profit Factor",
        a: cur.total_trades > 0 ? fmtPf(cur.profit_factor) : "—",
        b: prev.total_trades > 0 ? fmtPf(prev.profit_factor) : "—",
        d: fmtCompareDelta(pfDiff, (v) => `${v > 0 ? "+" : ""}${v.toFixed(2)}`),
      },
      {
        label: "Promedio / op",
        a: cur.total_trades > 0 ? fmtMoney(avgA, true) : "—",
        b: prev.total_trades > 0 ? fmtMoney(avgB, true) : "—",
        d: hasBoth ? fmtCompareDelta(avgA - avgB, (v) => fmtMoney(v, true)) : `<span class="an-delta flat">&bull; —</span>`,
      },
      {
        label: "Max Drawdown",
        a: fmtMoney(cur.max_drawdown),
        b: fmtMoney(prev.max_drawdown),
        d: fmtCompareDelta(cur.max_drawdown - prev.max_drawdown, (v) => fmtMoney(v, true), true),
      },
    ];

    body.innerHTML =
      rows
        .map(
          (r) => `<tr>
            <td><strong>${esc(r.label)}</strong></td>
            <td>${r.a}</td>
            <td>${r.b}</td>
            <td>${r.d}</td>
          </tr>`
        )
        .join("") + noOpsNote;
  }

  async function loadActivity() {
    const mode = $("actMode").value;
    const today = todayISO();
    if (!$("actDay").value) $("actDay").value = today;
    if (!$("actMonth").value) $("actMonth").value = today.slice(0, 7);
    if (!$("actYear").value) $("actYear").value = today.slice(0, 4);
    if (!$("actFrom").value) $("actFrom").value = today.slice(0, 8) + "01";
    if (!$("actTo").value) $("actTo").value = today;
    const show = { actDay: "day", actMonth: "month", actYear: "year", actFrom: "custom", actTo: "custom" };
    Object.entries(show).forEach(([id, m]) => $(id).classList.toggle("hidden", m !== mode));

    let from = "", to = "";
    if (mode === "day") from = to = $("actDay").value;
    if (mode === "month") {
      const [y, m] = $("actMonth").value.split("-").map(Number);
      from = `${$("actMonth").value}-01`;
      to = `${$("actMonth").value}-${new Date(y, m, 0).getDate()}`;
    }
    if (mode === "year") { from = `${$("actYear").value}-01-01`; to = `${$("actYear").value}-12-31`; }
    if (mode === "custom") { from = $("actFrom").value; to = $("actTo").value; }
    if (from > to) { $("actKpis").innerHTML = ""; $("actBody").innerHTML = `<tr><td colspan="4">"Desde" no puede ser posterior a "Hasta".</td></tr>`; return; }

    const q = new URLSearchParams();
    if ($("anAccount").value) q.set("account_id", $("anAccount").value);
    if ($("anAsset").value) q.set("asset", $("anAsset").value);
    if (from) q.set("date_from", from);
    if (to) q.set("date_to", to);
    const trades = (await api(`/api/trades?${q}`)).trades || [];

    const days = {};
    trades.forEach((t) => {
      const d = (days[t.trade_date] ||= { n: 0, WIN: 0, LOSS: 0, BE: 0, net: 0 });
      d.n++; d[t.result]++; d.net += Number(t.net || 0);
    });
    const keys = Object.keys(days).sort().reverse();
    // Los días futuros no cuentan para el promedio
    const start = from || keys[keys.length - 1] || today;
    const end = mode === "all" ? (keys[0] > today ? keys[0] : today) : to > today ? today : to;
    const span = Math.max(0, Math.round((Date.parse(end) - Date.parse(start)) / 86400000) + 1);
    const months = span ? (Number(end.slice(0, 4)) - Number(start.slice(0, 4))) * 12 + Number(end.slice(5, 7)) - Number(start.slice(5, 7)) + 1 : 0;
    const avg = (n) => (n ? (trades.length / n).toFixed(2) : "—");
    const tile = (label, value, sub) => `<article class="kpi-card"><div class="kpi-label">${label}</div><div class="kpi-value">${value}</div><div class="kpi-sub">${sub}</div></article>`;
    $("actKpis").innerHTML =
      tile("Total de operaciones", trades.length, `${keys.length} días con operaciones`) +
      tile("Promedio por día operado", avg(keys.length), "solo días en que operaste") +
      tile("Promedio por día", avg(span), `entre ${span} días naturales`) +
      tile("Promedio por mes", avg(months), `entre ${months} mes(es)`);
    $("actBody").innerHTML = keys.length
      ? keys.map((k) => { const d = days[k]; return `<tr><td><strong>${fmtDateShort(k)}</strong></td><td>${d.n}</td><td>${d.WIN} / ${d.LOSS} / ${d.BE}</td><td class="${d.net > 0 ? "positive" : d.net < 0 ? "negative" : ""}">${fmtMoney(d.net, true)}</td></tr>`; }).join("")
      : `<tr><td colspan="4" class="empty-state">No hay operaciones en este periodo.</td></tr>`;
  }

  async function loadAnalysis() {
    setAnError("");
    const period = $("anPeriod").value || "30d";
    const dFrom = ($("anDateFrom")?.value || "").trim();
    const dTo = ($("anDateTo")?.value || "").trim();
    const compareMode = $("anCompareMode")?.value || "none";
    const cFrom = ($("anCompareFrom")?.value || "").trim();
    const cTo = ($("anCompareTo")?.value || "").trim();

    if (period === "custom" && (dFrom || dTo)) {
      if (!dFrom || !dTo) {
        setAnError("Indica ambas fechas (Desde y Hasta) para el rango personalizado.");
        return;
      }
      if (dFrom > dTo) {
        setAnError("La fecha 'Desde' no puede ser posterior a la fecha 'Hasta'.");
        return;
      }
    }
    if (compareMode === "custom" && (cFrom || cTo)) {
      if (!cFrom || !cTo) {
        setAnError("Indica ambas fechas (Desde y Hasta) para el periodo comparado (B).");
        return;
      }
      if (cFrom > cTo) {
        setAnError("En la comparación, 'Desde' no puede ser posterior a 'Hasta'.");
        return;
      }
    }

    const params = new URLSearchParams();
    if ($("anAccount").value) params.set("account_id", $("anAccount").value);
    if ($("anAsset").value) params.set("asset", $("anAsset").value);
    params.set("period", period);
    if (period === "custom" && dFrom && dTo) {
      params.set("date_from", dFrom);
      params.set("date_to", dTo);
    }
    params.set("compare_mode", compareMode);
    if (compareMode === "custom" && cFrom && cTo) {
      params.set("compare_from", cFrom);
      params.set("compare_to", cTo);
    }

    let data;
    try {
      data = await api(`/api/analysis?${params.toString()}`);
    } catch (err) {
      setAnError(err.message || "Error al calcular el análisis.");
      throw err;
    }

    const cur = data.current;
    const prev = data.previous;

    // Keep date inputs synced with resolved range when using preset periods
    if (period !== "custom" && $("anDateFrom") && $("anDateTo")) {
      $("anDateFrom").value = data.date_from || "";
      $("anDateTo").value = data.date_to || "";
    }
    syncAnQuickChips(period);
    syncAnCompareVisibility();

    const rangeEl = $("anPeriodRange");
    if (data.date_from && data.date_to) {
      const daysLbl = data.days_count ? ` (${data.days_count} ${data.days_count === 1 ? "día" : "días"})` : "";
      const cmpLbl =
        compareMode !== "none" && data.prev_from && data.prev_to
          ? ` &nbsp;|&nbsp; Comparado con: <strong>${fmtDateShort(data.prev_from)}</strong> &ndash; <strong>${fmtDateShort(data.prev_to)}</strong>`
          : "";
      rangeEl.innerHTML = `Analizando: <strong>${fmtDateShort(data.date_from)}</strong> &ndash; <strong>${fmtDateShort(data.date_to)}</strong>${daysLbl}${cmpLbl}`;
    } else {
      rangeEl.innerHTML = `Analizando: <strong>todo el historial</strong>.`;
    }

    const deltaPnl = prev ? cur.net_pnl - prev.net_pnl : null;
    const deltaWr = prev && cur.total_trades > 0 && prev.total_trades > 0 ? cur.win_rate - prev.win_rate : null;

    $("anKpiGrid").innerHTML = `
      <article class="kpi-card neon-border">
        <div class="kpi-label">P/L Neto Periodo</div>
        <div class="kpi-value ${cur.net_pnl >= 0 ? "positive" : "negative"}">${fmtMoney(cur.net_pnl, true)}</div>
        <div class="kpi-sub">${deltaPnl !== null ? `vs B: ${fmtMoney(deltaPnl, true)}` : `${cur.total_trades} ops`}</div>
      </article>
      <article class="kpi-card">
        <div class="kpi-label">Win Rate</div>
        <div class="kpi-value">${cur.total_trades > 0 ? `${cur.win_rate.toFixed(1)}%` : "—"}</div>
        <div class="kpi-sub">${deltaWr !== null ? `vs B: ${deltaWr >= 0 ? "+" : ""}${deltaWr.toFixed(1)}%` : `${cur.wins} WIN / ${cur.losses} LOSS`}</div>
      </article>
      <article class="kpi-card">
        <div class="kpi-label">Profit Factor</div>
        <div class="kpi-value">${cur.total_trades > 0 ? fmtPf(cur.profit_factor) : "—"}</div>
        <div class="kpi-sub">Avg Win ${fmtMoney(cur.avg_win)} / Loss ${fmtMoney(cur.avg_loss)}</div>
      </article>
      <article class="kpi-card">
        <div class="kpi-label">Max Drawdown</div>
        <div class="kpi-value sm">${fmtMoney(cur.max_drawdown)}</div>
        <div class="kpi-sub">${cur.max_drawdown_pct.toFixed(2)}% &bull; Mejor op: ${fmtMoney(cur.best_trade, true)}</div>
      </article>
    `;

    $("anPrevCompare").textContent = prev
      ? `Periodo comparado (B): ${prev.total_trades} ops (${fmtMoney(prev.net_pnl, true)})`
      : "Sin comparación activa";

    renderAnalysisCompare(data);
    await loadActivity();
    renderEquityCurve($("anEquityWrap"), cur.equity_curve || [], cur.initial_balance || 0);

    const accTbody = $("anAccountBody");
    if (accTbody) {
      if (!cur.by_account || cur.by_account.length === 0) {
        accTbody.innerHTML = `<tr><td colspan="8" class="empty-state">Sin cuentas en este periodo.</td></tr>`;
      } else {
        accTbody.innerHTML = cur.by_account
          .map(
            (a) => `
            <tr>
              <td><strong>${escapeHtml(a.name)}</strong></td>
              <td>${a.trades}</td>
              <td><span class="t-win">${a.wins}</span> / <span class="t-loss">${a.losses}</span> / <span class="t-be">${a.be}</span></td>
              <td>${Number(a.win_rate || 0).toFixed(1)}%</td>
              <td class="${pnlClass(a.net)}">${fmtMoney(a.net, true)}</td>
              <td>${fmtPf(a.profit_factor)}</td>
              <td class="${pnlClass(a.avg_net)}">${fmtMoney(a.avg_net, true)}</td>
              <td><strong>${fmtMoney(a.balance)}</strong></td>
            </tr>`
          )
          .join("");
      }
    }

    const tbody = $("anAssetBody");
    if (!cur.by_asset || cur.by_asset.length === 0) {
      tbody.innerHTML = `<tr><td colspan="7" class="empty-state">Sin operaciones en este periodo.</td></tr>`;
    } else {
      tbody.innerHTML = cur.by_asset
        .map(
          (row) => `
          <tr>
            <td><strong>${escapeHtml(row.symbol)}</strong></td>
            <td>${row.count}</td>
            <td class="t-win">${row.wins}</td>
            <td class="t-loss">${row.losses}</td>
            <td class="t-be">${row.bes}</td>
            <td>${row.win_rate.toFixed(1)}%</td>
            <td class="${pnlClass(row.net_pnl)}">${fmtMoney(row.net_pnl, true)}</td>
          </tr>
        `
        )
        .join("");
    }
  }

  // ---------- Render Psychology ----------
  async function loadPsychology() {
    try { await loadPrayerForDate($("psDay")?.value || todayISO()); } catch (_) {}
    const params = new URLSearchParams();
    if ($("psAccount").value) params.set("account_id", $("psAccount").value);
    if ($("psDateFrom").value) params.set("date_from", $("psDateFrom").value);
    if ($("psDateTo").value) params.set("date_to", $("psDateTo").value);
    if ($("psDay").value) params.set("day", $("psDay").value);

    const data = await api(`/api/psychology?${params.toString()}`);
    const s = data.summary;
    const d = data.daily_summary;

    $("psKpiGrid").innerHTML = `
      <article class="kpi-card neon-border">
        <div class="kpi-label">Índice de Disciplina</div>
        <div class="kpi-value positive">${s.discipline_rate.toFixed(1)}%</div>
        <div class="kpi-sub">Plan ${s.plan_adherence}% &bull; Riesgo ${s.risk_adherence}%</div>
      </article>
      <article class="kpi-card">
        <div class="kpi-label">Intensidad Emocional Prom.</div>
        <div class="kpi-value">${s.avg_intensity.toFixed(1)}<span class="kpi-unit"> / 10</span></div>
        <div class="kpi-sub">Basado en ${s.total_trades} ops</div>
      </article>
      <article class="kpi-card">
        <div class="kpi-label">Adherencia a Reglas</div>
        <div class="kpi-value">${s.rules_adherence.toFixed(1)}%</div>
        <div class="kpi-sub">Operaciones sin romper reglas</div>
      </article>
      <article class="kpi-card">
        <div class="kpi-label">Tasa de Errores</div>
        <div class="kpi-value ${s.error_rate > 25 ? "negative" : ""}">${s.error_rate.toFixed(1)}%</div>
        <div class="kpi-sub">Overtrading, SL movido, FOMO...</div>
      </article>
    `;

    $("psDailyDateBadge").textContent = fmtDateShort(d.date);
    $("psDailySummaryText").textContent = d.message;

    const bhBody = $("psBehaviorBody");
    if (!s.by_behavior || s.by_behavior.length === 0) {
      bhBody.innerHTML = `<tr><td colspan="5" class="empty-state">Sin datos suficientes.</td></tr>`;
    } else {
      bhBody.innerHTML = s.by_behavior
        .map(
          (b) => `
          <tr>
            <td><span class="badge-pill ${b.kind === "positive" ? "win" : "loss"}">${escapeHtml(b.label)}</span></td>
            <td>${b.count}</td>
            <td>${b.pct.toFixed(1)}%</td>
            <td>${b.win_rate.toFixed(1)}%</td>
            <td class="${pnlClass(b.net_pnl)}">${fmtMoney(b.net_pnl, true)}</td>
          </tr>
        `
        )
        .join("");
    }

    const emBody = $("psEmotionBody");
    if (!s.by_emotion || s.by_emotion.length === 0) {
      emBody.innerHTML = `<tr><td colspan="5" class="empty-state">Sin datos suficientes.</td></tr>`;
    } else {
      emBody.innerHTML = s.by_emotion
        .map(
          (e) => `
          <tr>
            <td><strong>${escapeHtml(e.emotion)}</strong></td>
            <td>${e.count}</td>
            <td>${e.avg_intensity.toFixed(1)}/10</td>
            <td>${e.win_rate.toFixed(1)}%</td>
            <td class="${pnlClass(e.net_pnl)}">${fmtMoney(e.net_pnl, true)}</td>
          </tr>
        `
        )
        .join("");
    }

    renderReflections(data.reflections || []);
  }

  function renderReflections(refs) {
    const list = $("reflectionsList");
    if (!refs.length) {
      list.innerHTML = `<div class="empty-state">Aún no hay reflexiones guardadas.</div>`;
      return;
    }
    list.innerHTML = refs
      .map(
        (r) => `
        <div class="reflection-item">
          <div class="reflection-head">
            <strong>${escapeHtml(fmtDateShort(r.reflection_date))} &bull; ${escapeHtml(r.mood)}</strong>
            <div>
              <span class="badge-pill info">Disciplina ${r.discipline_score}/10</span>
              <button type="button" class="icon-action del" data-del-ref="${r.id}" title="Eliminar">&times;</button>
            </div>
          </div>
          ${r.followed_plan_summary ? `<div><span class="muted">Plan:</span> ${escapeHtml(r.followed_plan_summary)}</div>` : ""}
          ${r.mistakes_summary ? `<div><span class="muted">Errores:</span> ${escapeHtml(r.mistakes_summary)}</div>` : ""}
          ${r.lessons_learned ? `<div><span class="muted">Lecciones:</span> ${escapeHtml(r.lessons_learned)}</div>` : ""}
          ${r.tomorrow_focus ? `<div><span class="muted">Mañana:</span> ${escapeHtml(r.tomorrow_focus)}</div>` : ""}
        </div>
      `
      )
      .join("");

    list.querySelectorAll("[data-del-ref]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          await api(`/api/reflections/${btn.dataset.delRef}`, { method: "DELETE" });
          toast("Reflexión eliminada");
          await loadPsychology();
        } catch (err) {
          toast(err.message, true);
        }
      });
    });
  }

  // ---------- Render Accounts ----------
  function renderAccounts() {
    const tbody = $("accountsTableBody");
    if (!state.accounts.length) {
      tbody.innerHTML = `<tr><td colspan="9" class="empty-state">No hay cuentas creadas.</td></tr>`;
      return;
    }
    tbody.innerHTML = state.accounts
      .map(
        (a) => `
        <tr>
          <td><strong>${escapeHtml(a.name)}</strong></td>
          <td>${escapeHtml(a.broker || "-")}</td>
          <td><span class="badge-pill info">${escapeHtml(a.account_type)}</span></td>
          <td>${fmtMoney(a.initial_balance)} ${escapeHtml(a.currency)}</td>
          <td class="${pnlClass(a.net_pnl)}">${fmtMoney(a.net_pnl, true)}</td>
          <td><strong>${fmtMoney(a.current_balance)}</strong></td>
          <td>${a.trades_count}</td>
          <td>${a.archived ? `<span class="badge-pill be">Archivada</span>` : `<span class="badge-pill win">Activa</span>`}</td>
          <td>
            ${a.mt5_login ? `<span class="badge-pill info">MT5 ${escapeHtml(a.mt5_login)}</span>` : ""}
            <button type="button" class="icon-action" data-edit-acc="${a.id}">Editar</button>
            <button type="button" class="icon-action" data-del-acc="${a.id}">Borrar</button>
            <button type="button" class="icon-action" data-toggle-arch="${a.id}" data-arch="${a.archived ? 0 : 1}">
              ${a.archived ? "Restaurar" : "Archivar"}
            </button>
          </td>
        </tr>
      `
      )
      .join("");

    tbody.querySelectorAll("[data-edit-acc]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const a = state.accounts.find((x) => String(x.id) === btn.dataset.editAcc);
        if (a) setAccountForm(a);
      });
    });

    tbody.querySelectorAll("[data-del-acc]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const a = state.accounts.find((x) => String(x.id) === btn.dataset.delAcc);
        if (!a) return;
        const link = a.mt5_login ? `\nEstá vinculada a MT5 (${a.mt5_login}).` : "";
        if (!confirm(`¿Borrar la cuenta «${a.name}»?${link}\nSe borrarán también sus ${a.trades_count} operaciones y su diario.\nAntes se guardará un respaldo.`)) return;
        try {
          await api(`/api/accounts/${a.id}`, { method: "DELETE" }, 0);
          if (String(state.panelAccountId) === String(a.id)) state.panelAccountId = "";
          setAccountForm(null);
          toast("Cuenta borrada");
          await refreshAll();
        } catch (err) {
          toast(err.message, true);
        }
      });
    });

    tbody.querySelectorAll("[data-toggle-arch]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const id = btn.dataset.toggleArch;
        const arch = Number(btn.dataset.arch);
        try {
          await api(`/api/accounts/${id}`, {
            method: "PUT",
            body: JSON.stringify({ archived: arch }),
          });
          toast(arch ? "Cuenta archivada" : "Cuenta restaurada");
          await refreshAll();
        } catch (err) {
          toast(err.message, true);
        }
      });
    });
  }

  // null = modo crear; una cuenta = modo editar
  function setAccountForm(a) {
    const form = $("accountForm");
    form.reset();
    form.dataset.editId = a ? a.id : "";
    $("accName").value = a ? a.name : "";
    $("accBroker").value = a ? a.broker || "" : "";
    $("accType").value = a ? a.account_type : "Live";
    $("accCurrency").value = a ? a.currency : "USD";
    $("accBalance").value = a ? a.initial_balance : "10000";
    const linked = !!(a && a.mt5_login);
    ["accBroker", "accType", "accCurrency", "accBalance"].forEach((id) => ($(id).disabled = linked));
    form.closest("article").querySelector("h2").textContent = !a
      ? "Crear Nueva Cuenta"
      : linked ? "Editar cuenta (vinculada a MT5: solo el nombre)" : "Editar cuenta";
    const submit = form.querySelector('[type="submit"]');
    submit.textContent = a ? "Guardar cambios" : "+ Crear cuenta";
    let cancel = $("accCancel");
    if (!cancel) {
      cancel = document.createElement("button");
      cancel.type = "button";
      cancel.id = "accCancel";
      cancel.className = "icon-action";
      cancel.textContent = "Cancelar";
      cancel.addEventListener("click", () => setAccountForm(null));
      submit.after(cancel);
    }
    cancel.classList.toggle("hidden", !a);
    if (a) form.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  // ---------- Render Assets CFD ----------
  const PRIORITY_ASSETS = ["GOLD", "NASD", "ES", "DNY", "RUSSELL"];

  function populateAssetPicker() {
    const picker = $("asPicker");
    if (!picker) return;
    const prev = picker.value;
    const assetMap = new Map();
    for (const a of state.assets || []) {
      const sym = String(a.symbol || "").trim().toUpperCase();
      if (sym) assetMap.set(sym, { symbol: sym, name: a.name || sym, data: a });
    }
    for (const t of state.trades || []) {
      const sym = String(t.asset_symbol || t.asset || "").trim().toUpperCase();
      if (sym && !assetMap.has(sym)) {
        assetMap.set(sym, { symbol: sym, name: sym, data: null });
      }
    }
    const items = Array.from(assetMap.values()).sort((a, b) => {
      const ia = PRIORITY_ASSETS.indexOf(a.symbol);
      const ib = PRIORITY_ASSETS.indexOf(b.symbol);
      if (ia !== -1 && ib !== -1) return ia - ib;
      if (ia !== -1) return -1;
      if (ib !== -1) return 1;
      return a.symbol.localeCompare(b.symbol);
    });

    picker.innerHTML =
      items
        .map((it) => `<option value="${escapeHtml(it.symbol)}">${escapeHtml(it.symbol)} — ${escapeHtml(it.name)}</option>`)
        .join("") +
      `<option value="__OTHER__">Otro (agregar o editar personalizado)...</option>`;

    if (prev && Array.from(picker.options).some((o) => o.value === prev)) {
      picker.value = prev;
    } else if (items.length > 0) {
      picker.value = items[0].symbol;
    } else {
      picker.value = "__OTHER__";
    }
  }

  function fillAssetFormFromSymbol(sym) {
    if (sym === "__OTHER__") {
      $("asSymbol").value = "";
      $("asName").value = "";
      $("asContractSize").value = "1";
      $("asTickSize").value = "0.01";
      $("asTickValue").value = "0.01";
      $("asComm").value = "0";
      $("asSpread").value = "0";
      $("asIsDefault").value = "0";
      $("asNotes").value = "";
      $("asSymbol").focus();
      return;
    }
    const found = (state.assets || []).find(
      (a) => String(a.symbol || "").trim().toUpperCase() === String(sym || "").trim().toUpperCase()
    );
    $("asSymbol").value = sym;
    if (found) {
      $("asName").value = found.name || sym;
      $("asCategory").value = found.category || "CFD";
      $("asContractSize").value = found.value_per_point ?? found.contract_size ?? 1;
      $("asTickSize").value = found.volume_step ?? found.tick_size ?? 0.01;
      $("asTickValue").value = found.min_volume ?? 0.01;
      $("asComm").value = found.commission_per_lot ?? 0;
      $("asSpread").value = found.spread_default ?? 0;
      $("asIsDefault").value = found.is_default_spec ? "1" : "0";
      $("asNotes").value = found.notes || "";
    } else {
      $("asName").value = sym;
      $("asContractSize").value = "1";
      $("asTickSize").value = "0.01";
      $("asTickValue").value = "0.01";
      $("asComm").value = "0";
    }
  }

  function renderAssets() {
    populateAssetPicker();
    const tbody = $("assetsTableBody");
    if (!state.assets.length) {
      tbody.innerHTML = `<tr><td colspan="7" class="empty-state">No hay activos configurados.</td></tr>`;
      return;
    }
    tbody.innerHTML = state.assets
      .map(
        (a) => `
        <tr>
          <td><strong>${escapeHtml(a.symbol)}</strong></td>
          <td>${escapeHtml(a.name)}</td>
          <td><span class="badge-pill info">${escapeHtml(a.category)}</span></td>
          <td>${a.contract_size}</td>
          <td>${fmtMoney(a.commission_per_lot)}</td>
          <td>${a.is_default_spec ? `<span class="badge-pill warn">Por defecto</span>` : `<span class="badge-pill win">Verificado</span>`}</td>
          <td>
            <button type="button" class="icon-action" data-edit-asset="${a.id}">Editar</button>
            <button type="button" class="icon-action del" data-del-asset="${a.id}">&#128465;</button>
          </td>
        </tr>
      `
      )
      .join("");

    tbody.querySelectorAll("[data-edit-asset]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const a = state.assets.find((x) => x.id === Number(btn.dataset.editAsset));
        if (!a) return;
        ensureSelectOption($("asPicker"), String(a.symbol || "").toUpperCase(), `${a.symbol} — ${a.name || a.symbol}`);
        fillAssetFormFromSymbol(String(a.symbol || "").toUpperCase());
      });
    });

    tbody.querySelectorAll("[data-del-asset]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const id = btn.dataset.delAsset;
        if (!confirm("¿Eliminar este activo?")) return;
        try {
          await api(`/api/assets/${id}`, { method: "DELETE" });
          toast("Activo eliminado");
          await refreshAll();
        } catch (err) {
          toast(err.message, true);
        }
      });
    });
  }

  // ---------- MetaTrader 5 (Solo lectura) ----------
  let mt5Login = "";
  let mt5LinkedId = "";

  function populateMt5Accounts() {
    const box = $("mt5AccountList");
    if (!box) return;
    const prev = box.querySelector("input:checked")?.value;
    const list = state.accounts.filter((a) => !a.archived);
    const linked = list.find((a) => mt5Login && String(a.mt5_login) === mt5Login);
    const rows = list.map((a) => {
      const other = !!(mt5Login && a.mt5_login && String(a.mt5_login) !== mt5Login);
      const note = linked === a ? " (vinculada ahora a esta cuenta MT5)" : a.mt5_login ? ` (vinculada a MT5 ${a.mt5_login})` : "";
      return { id: String(a.id), text: a.name + note, off: other };
    });
    mt5LinkedId = linked ? String(linked.id) : "";
    if (mt5Login) rows.push({ id: "new", text: "Crear una cuenta nueva para esta MT5", off: false });
    const usable = rows.filter((r) => !r.off);
    const pick = usable.some((r) => r.id === prev) ? prev : mt5LinkedId;
    box.innerHTML = rows
      .map((r) => `<label style="display:block;padding:6px 0;opacity:${r.off ? 0.45 : 1}"><input type="radio" name="mt5acc" value="${r.id}" ${r.off ? "disabled" : ""} ${r.id === pick ? "checked" : ""}/> ${esc(r.text)}</label>`)
      .join("");
    toggleMt5New();
  }

  function toggleMt5New() {
    const isNew = document.querySelector('input[name="mt5acc"]:checked')?.value === "new";
    $("mt5NewWrap")?.classList.toggle("hidden", !isNew);
    if (isNew && !$("mt5NewName").value) $("mt5NewName").value = `MT5 ${mt5Login}`;
  }

  function updateMt5CustomDates() {
    const wrap = $("mt5CustomDates");
    const sel = $("mt5Range");
    if (!wrap || !sel) return;
    const isCustom = sel.value === "custom";
    wrap.classList.toggle("hidden", !isCustom);
    if (isCustom) {
      if (!$("mt5EndDate").value) $("mt5EndDate").value = todayISO();
      if (!$("mt5StartDate").value) {
        const d = new Date();
        d.setDate(d.getDate() - 30);
        $("mt5StartDate").value = d.toISOString().slice(0, 10);
      }
    }
  }

  function renderMt5Status(st) {
    const libEl = $("mt5LibStatus");
    const termEl = $("mt5TermStatus");
    const accEl = $("mt5AccStatus");
    const hintEl = $("mt5InstallHint");
    const msgEl = $("mt5StatusMsg");
    if (!libEl || !termEl || !accEl) return;
    const login = String(st.account?.login || "");
    if (login !== mt5Login) {
      mt5Login = login;
      $("mt5NewName").value = "";
      $("mt5NewBalance").value = "";
    }
    populateMt5Accounts();

    libEl.className = "mt5-stat-val";
    termEl.className = "mt5-stat-val";
    accEl.className = "mt5-stat-val";

    if (!st.library_installed) {
      libEl.textContent = "No instalada";
      libEl.classList.add("is-warn");
      termEl.textContent = "No disponible";
      accEl.textContent = "—";
      if (hintEl) hintEl.classList.remove("hidden");
    } else {
      libEl.textContent = "Instalada";
      libEl.classList.add("is-ok");
      if (hintEl) hintEl.classList.add("hidden");

      if (st.connected) {
        termEl.textContent = "Conectado";
        termEl.classList.add("is-ok");
      } else if (st.terminal_open) {
        termEl.textContent = "Abierto (sin cuenta)";
        termEl.classList.add("is-warn");
      } else {
        termEl.textContent = "No conectado";
        termEl.classList.add("is-warn");
      }

      if (st.account) {
        const broker = st.account.company || st.account.server || "MT5";
        const bal = `${Number(st.account.balance || 0).toFixed(2)} ${st.account.currency || "USD"}`;
        accEl.textContent = `${st.account.login} · ${broker} · ${bal}`;
        accEl.classList.add("is-ok");
      } else {
        accEl.textContent = "—";
      }
    }
    if (msgEl) msgEl.textContent = st.message || "";
  }

  async function checkMt5Status(connect = true) {
    const msgEl = $("mt5StatusMsg");
    if (msgEl) msgEl.textContent = connect ? "Verificando conexión con MetaTrader 5..." : "Comprobando librería MetaTrader5...";
    try {
      const st = await api(`/api/mt5/status${connect ? "?connect=1" : ""}`, {}, 0);
      renderMt5Status(st);
      return st;
    } catch (err) {
      if (msgEl) msgEl.textContent = err.message || "Error al verificar MT5.";
      toast(err.message || "Error al verificar MT5.", true);
      return null;
    }
  }

  function buildMt5Payload(dryRun) {
    const pick = document.querySelector('input[name="mt5acc"]:checked')?.value;
    if (!mt5Login) throw new Error('Primero pulsa "Detectar cuenta" con MT5 abierto.');
    if (!pick) throw new Error("Paso 2: elige en qué cuenta guardar las operaciones.");
    const accountId = pick === "new" ? 0 : Number(pick);
    const range = $("mt5Range")?.value || "30";
    const lookback = Number($("mt5Lookback")?.value || 120) || 120;
    const payload = { expected_login: mt5Login, account_id: accountId, dry_run: !!dryRun, lookback_days: lookback };
    if (range === "custom") {
      const sd = $("mt5StartDate")?.value || "";
      const ed = $("mt5EndDate")?.value || "";
      if (!sd || !ed) throw new Error("Indica las fechas Desde y Hasta.");
      payload.start_date = sd;
      payload.end_date = ed;
    } else {
      payload.days = Number(range) || 30;
    }
    return payload;
  }

  function renderMt5Result(res) {
    const box = $("mt5ResultBox");
    if (!box) return;
    box.classList.remove("hidden");
    const isDry = !!res.dry_run;
    const netVal = Number(res.net_total || 0);
    const netCls = netVal > 0 ? "pnl-pos" : netVal < 0 ? "pnl-neg" : "";
    const countLabel = isDry
      ? `<strong>${res.would_import || 0}</strong> nuevas`
      : `<strong>${res.imported || 0}</strong> nuevas`;
    const updLabel = `<strong>${res.updated || 0}</strong> actualizadas`;
    const dupLabel = `<strong>${res.skipped_duplicates || 0}</strong> omitidas por duplicado`;
    const missLabel = `<strong>${res.skipped_missing_entry || 0}</strong> sin apertura en lookback (${Number(res.lookback_days || 120)}d)`;
    const netLabel = `P/L neto ${isDry ? "previsto" : "sincronizado"}: <strong class="${netCls}">${fmtMoney(netVal, true)}</strong>`;
    const assetsNote =
      !isDry && res.created_assets && res.created_assets.length
        ? `<div class="muted-p" style="margin-top:6px;">Activos creados con tamaño neutro (1.00): <strong>${esc(res.created_assets.join(", "))}</strong></div>`
        : "";

    let previewHtml = "";
    if (isDry && Array.isArray(res.preview) && res.preview.length) {
      const rows = res.preview
        .map((p) => {
          const dupCls = p.is_duplicate ? "mt5-dup-row" : "";
          const badge = p.is_duplicate
            ? `<span class="mt5-badge is-dup">Ya existe</span>`
            : `<span class="mt5-badge is-new">Nueva</span>`;
          const pNet = Number(p.net || 0);
          const pNetCls = pNet > 0 ? "pnl-pos" : pNet < 0 ? "pnl-neg" : "";
          return `<tr class="${dupCls}">
            <td>${badge}</td>
            <td>${esc(p.trade_date || "")} ${esc(p.trade_time || "")}</td>
            <td><strong>${esc(p.asset || "")}</strong></td>
            <td>${esc(p.direction || "")}</td>
            <td>${Number(p.volume || 0).toFixed(2)}</td>
            <td>${Number(p.gross || 0).toFixed(2)}</td>
            <td>${Number(p.commission || 0).toFixed(2)}</td>
            <td>${Number(p.swap || 0).toFixed(2)}</td>
            <td class="${pNetCls}">${fmtMoney(pNet, true)}</td>
          </tr>`;
        })
        .join("");
      previewHtml = `
        <div class="mt5-preview-wrap table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>Estado</th>
                <th>Fecha</th>
                <th>Activo</th>
                <th>Dir</th>
                <th>Vol</th>
                <th>Bruto</th>
                <th>Comisión</th>
                <th>Swap</th>
                <th>Neto</th>
              </tr>
            </thead>
            <tbody>${rows}</tbody>
          </table>
        </div>`;
    } else if (isDry && (!res.preview || !res.preview.length)) {
      previewHtml = `<p class="muted-p" style="margin:6px 0 0;">No se encontraron operaciones cerradas en el rango seleccionado (${esc(res.date_from)} a ${esc(res.date_to)}).</p>`;
    }

    box.innerHTML = `
      <div class="mt5-result-summary">
        <span>${countLabel}</span>
        <span>${updLabel}</span>
        ${res.moved ? `<span><strong>${res.moved}</strong> movidas a esta cuenta</span>` : ""}
        <span>${dupLabel}</span>
        <span>${missLabel}</span>
        <span>${netLabel}</span>
      </div>
      <div class="muted-p">Rango analizado: ${esc(res.date_from || "")} a ${esc(res.date_to || "")} &bull; Total encontradas en MT5: ${res.total_found || 0}${res.non_trade_summary && res.non_trade_summary.count > 0 ? ` &bull; Movimientos de balance/crédito omitidos: ${res.non_trade_summary.count} (${fmtMoney(res.non_trade_summary.total, true)})` : ""}</div>
      ${assetsNote}
      ${previewHtml}
    `;
  }

  let mt5Busy = false;
  async function runMt5Sync(dryRun) {
    if (mt5Busy) return;
    const form = $("mt5SyncForm");
    mt5Busy = true;
    const previewBtn = $("mt5PreviewBtn");
    const syncBtn = $("mt5SyncBtn");
    const checkBtn = $("mt5CheckBtn");
    if (previewBtn) previewBtn.disabled = true;
    if (syncBtn) syncBtn.disabled = true;
    if (checkBtn) checkBtn.disabled = true;
    try {
      const payload = buildMt5Payload(dryRun);
      const chosen = document.querySelector('input[name="mt5acc"]:checked').value;
      payload.relink = !!mt5LinkedId && chosen !== mt5LinkedId;
      if (!dryRun && payload.relink && !confirm("Esta cuenta MT5 está vinculada a otra cuenta de YasFroRdz. ¿Mover el vínculo y sus operaciones de MT5 a la que elegiste?")) return;
      if (!dryRun && !payload.account_id) {
        const name = $("mt5NewName").value.trim();
        const bal = $("mt5NewBalance").value;
        if (!name || bal === "") throw new Error("Escribe el nombre y el balance inicial de la cuenta nueva.");
        const made = await api("/api/accounts", { method: "POST", body: JSON.stringify({ name, initial_balance: Number(bal) }) }, 0);
        payload.account_id = made.account.id;
        await refreshAll();
        populateMt5Accounts();
        const radio = document.querySelector(`input[name="mt5acc"][value="${made.account.id}"]`);
        if (radio) radio.checked = true;
        toggleMt5New();
      }
      const res = await api("/api/mt5/sync", { method: "POST", body: JSON.stringify(payload) }, 0);
      renderMt5Result(res);
      if (res.account_info) {
        renderMt5Status({
          library_installed: true,
          connected: true,
          terminal_open: true,
          account: res.account_info,
          message: `Conectado en solo lectura a ${res.account_info.company || res.account_info.server} (cuenta ${res.account_info.login}).`,
        });
      }
      if (!dryRun) {
        toast(`Sincronización MT5 completa: ${res.imported} nuevas, ${res.skipped_duplicates} omitidas.`);
        await refreshAll(); populateMt5Accounts();
        try { await loadCalendar(); } catch (_) {}
        try { await loadAnalysis(); } catch (_) {}
      } else {
        toast(`Vista previa MT5 lista: ${res.would_import} operaciones nuevas.`);
      }
    } catch (err) {
      toast(err.message || "Error al sincronizar con MT5.", true);
      const box = $("mt5ResultBox");
      if (box) {
        box.classList.remove("hidden");
        box.innerHTML = `<div class="muted-p" style="color: var(--loss, #f87171);">${esc(err.message || "Error al sincronizar con MT5.")}</div>`;
      }
    } finally {
      mt5Busy = false;
      if (previewBtn) previewBtn.disabled = false;
      if (syncBtn) syncBtn.disabled = false;
      if (checkBtn) checkBtn.disabled = false;
      if (form) form.dataset.submitting = "0";
    }
  }

  function openMt5Modal() {
    populateMt5Accounts();
    updateMt5CustomDates();
    const box = $("mt5ResultBox");
    if (box) {
      box.classList.add("hidden");
      box.innerHTML = "";
    }
    $("mt5ModalBackdrop")?.classList.remove("hidden");
    mt5Login = "";
    checkMt5Status(true);
  }

  function closeMt5Modal() {
    $("mt5ModalBackdrop")?.classList.add("hidden");
  }

  // ---------- Versículo del día (100% offline, 31 versículos) ----------
  const BIBLE_VERSES = [
    { ref: "Proverbios 16:3", text: "Encomienda al Señor tus obras, y tus pensamientos serán afirmados." },
    { ref: "Colosenses 3:23", text: "Y todo lo que hagáis, hacedlo de corazón, como para el Señor y no para los hombres." },
    { ref: "Proverbios 21:5", text: "Los pensamientos del diligente ciertamente tienden a la abundancia; mas todo el que se apresura alocadamente, de cierto va a la pobreza." },
    { ref: "Filipenses 4:6-7", text: "Por nada estéis afanosos, sino sean conocidas vuestras peticiones delante de Dios en toda oración y ruego, con acción de gracias. Y la paz de Dios sobrepasará todo entendimiento." },
    { ref: "Josué 1:9", text: "Mira que te mando que te esfuerces y seas valiente; no temas ni desmayes, porque el Señor tu Dios estará contigo dondequiera que vayas." },
    { ref: "Santiago 1:5", text: "Y si alguno de vosotros tiene falta de sabiduría, pídala a Dios, el cual da a todos abundantemente y sin reproche, y le será dada." },
    { ref: "Isaías 41:10", text: "No temas, porque yo estoy contigo; no desmayes, porque yo soy tu Dios que te esfuerzo; siempre te ayudaré." },
    { ref: "Salmos 23:1", text: "El Señor es mi pastor; nada me faltará." },
    { ref: "Salmos 37:5", text: "Encomienda al Señor tu camino, y confía en él; y él hará." },
    { ref: "Proverbios 3:5-6", text: "Fíate del Señor de todo tu corazón, y no te apoyes en tu propia prudencia. Reconócelo en todos tus caminos, y él enderezará tus veredas." },
    { ref: "Proverbios 4:23", text: "Sobre toda cosa guardada, guarda tu corazón; porque de él mana la vida." },
    { ref: "Proverbios 13:11", text: "Las riquezas de vanidad disminuirán; pero el que recoge con mano laboriosa las aumenta." },
    { ref: "Proverbios 15:22", text: "Los pensamientos son frustrados donde no hay consejo; mas en la multitud de consejeros se afirman." },
    { ref: "Proverbios 16:32", text: "Mejor es el que tarda en airarse que el fuerte; y el que se enseñorea de su espíritu, que el que toma una ciudad." },
    { ref: "Proverbios 25:28", text: "Como ciudad derribada y sin muro es el hombre cuyo espíritu no tiene rienda." },
    { ref: "Eclesiastés 7:8", text: "Mejor es el fin del negocio que su principio; mejor es el sufrido de espíritu que el altivo de espíritu." },
    { ref: "Eclesiastés 11:2", text: "Reparte a siete, y aun a ocho; porque no sabes el mal que vendrá sobre la tierra." },
    { ref: "Salmos 32:8", text: "Te haré entender, y te enseñaré el camino en que debes andar; sobre ti fijaré mis ojos." },
    { ref: "Salmos 46:10", text: "Estad quietos, y conoced que yo soy Dios." },
    { ref: "Salmos 90:17", text: "Sea la luz del Señor nuestro Dios sobre nosotros, y la obra de nuestras manos confirma sobre nosotros." },
    { ref: "Salmos 119:105", text: "Lámpara es a mis pies tu palabra, y lumbrera a mi camino." },
    { ref: "Isaías 26:3", text: "Tú guardarás en completa paz a aquel cuyo pensamiento en ti persevera; porque en ti ha confiado." },
    { ref: "Isaías 30:15", text: "En descanso y en reposo seréis salvos; en quietud y en confianza será vuestra fortaleza." },
    { ref: "Jeremías 29:11", text: "Porque yo sé los pensamientos que tengo acerca de vosotros, dice el Señor, pensamientos de paz, y no de mal, para daros el fin que esperáis." },
    { ref: "Mateo 6:33", text: "Mas buscad primeramente el reino de Dios y su justicia, y todas estas cosas os serán añadidas." },
    { ref: "Lucas 16:10", text: "El que es fiel en lo muy poco, también en lo más es fiel." },
    { ref: "Romanos 12:12", text: "Gozosos en la esperanza; sufridos en la tribulación; constantes en la oración." },
    { ref: "1 Corintios 14:40", text: "Hágase todo decentemente y con orden." },
    { ref: "Gálatas 6:9", text: "No nos cansemos, pues, de hacer bien; porque a su tiempo segaremos, si no desmayamos." },
    { ref: "Filipenses 4:13", text: "Todo lo puedo en Cristo que me fortalece." },
    { ref: "2 Timoteo 1:7", text: "Porque no nos ha dado Dios espíritu de cobardía, sino de poder, de amor y de dominio propio." },
  ];

  let activeVerseIdx = null;

  function getDailyVerseIndex() {
    const now = new Date();
    const start = new Date(now.getFullYear(), 0, 0);
    const diff = now - start;
    const dayOfYear = Math.floor(diff / 86400000);
    return ((dayOfYear % BIBLE_VERSES.length) + BIBLE_VERSES.length) % BIBLE_VERSES.length;
  }

  function renderPanelVerse(overrideIdx = null) {
    const card = $("panelVerseCard");
    const textEl = $("panelVerseText");
    const refEl = $("panelVerseRef");
    if (!card || !textEl || !refEl) return;

    const prefs = state.prefs || {};
    const show = prefs.show_verse !== false;
    card.classList.toggle("hidden", !show);
    if (!show) return;

    const mode = prefs.verse_mode === "fixed" ? "fixed" : "daily";
    let verse;
    if (overrideIdx !== null) {
      activeVerseIdx = ((overrideIdx % BIBLE_VERSES.length) + BIBLE_VERSES.length) % BIBLE_VERSES.length;
      verse = BIBLE_VERSES[activeVerseIdx];
    } else if (mode === "fixed") {
      if (prefs.custom_verse_text && String(prefs.custom_verse_text).trim()) {
        verse = {
          text: String(prefs.custom_verse_text).trim(),
          ref: String(prefs.custom_verse_ref || "Personalizado").trim(),
        };
      } else {
        const idx = Number(prefs.fixed_verse_index || 0) % BIBLE_VERSES.length;
        activeVerseIdx = idx;
        verse = BIBLE_VERSES[idx];
      }
    } else {
      if (activeVerseIdx === null) activeVerseIdx = getDailyVerseIndex();
      verse = BIBLE_VERSES[activeVerseIdx];
    }

    textEl.textContent = `“${verse.text}”`;
    refEl.textContent = `— ${verse.ref}`;
  }

  function syncVerseConfigVisibility() {
    const modeSel = $("cfgVerseMode");
    const fixedWrap = $("cfgFixedVerseWrap");
    const customWrap = $("cfgCustomVerseWrap");
    const fixedSel = $("cfgFixedVerseSelect");
    if (!modeSel || !fixedWrap || !customWrap || !fixedSel) return;
    const isFixed = modeSel.value === "fixed";
    fixedWrap.classList.toggle("hidden", !isFixed);
    customWrap.classList.toggle("hidden", !(isFixed && fixedSel.value === "custom"));
  }

  function populateVerseConfig() {
    const showEl = $("cfgShowVerse");
    const modeSel = $("cfgVerseMode");
    const fixedSel = $("cfgFixedVerseSelect");
    const customText = $("cfgCustomVerseText");
    const customRef = $("cfgCustomVerseRef");
    if (!showEl || !modeSel || !fixedSel) return;

    if (!fixedSel.options.length) {
      BIBLE_VERSES.forEach((v, idx) => {
        const opt = document.createElement("option");
        opt.value = String(idx);
        opt.textContent = `${v.ref} — ${v.text.slice(0, 42)}${v.text.length > 42 ? "…" : ""}`;
        fixedSel.appendChild(opt);
      });
      const cOpt = document.createElement("option");
      cOpt.value = "custom";
      cOpt.textContent = "Texto personalizado…";
      fixedSel.appendChild(cOpt);
    }

    const prefs = state.prefs || {};
    showEl.checked = prefs.show_verse !== false;
    modeSel.value = prefs.verse_mode === "fixed" ? "fixed" : "daily";
    if (prefs.custom_verse_text && String(prefs.custom_verse_text).trim()) {
      fixedSel.value = "custom";
      if (customText) customText.value = prefs.custom_verse_text;
      if (customRef) customRef.value = prefs.custom_verse_ref || "";
    } else {
      fixedSel.value = String(Number(prefs.fixed_verse_index || 0) % BIBLE_VERSES.length);
      if (customText) customText.value = "";
      if (customRef) customRef.value = "";
    }
    syncVerseConfigVisibility();
  }

  // ---------- Momento de oración (Psicología) ----------
  async function loadPrayerForDate(dateStr) {
    const d = (dateStr || todayISO()).slice(0, 10);
    const badge = $("psPrayerDateBadge");
    const check = $("psPrayerCheck");
    const input = $("psPrayerGratitude");
    if (!check || !input) return;
    if (badge) badge.textContent = d;
    try {
      const rec = await api(`/api/prayer?date=${encodeURIComponent(d)}`, {}, 0);
      check.checked = !!rec.prayed;
      input.value = rec.gratitude || "";
    } catch (_) {}
  }

  async function savePrayer(silent = false) {
    const d = ($("psDay")?.value || todayISO()).slice(0, 10);
    const prayed = !!$("psPrayerCheck")?.checked;
    const gratitude = ($("psPrayerGratitude")?.value || "").trim();
    try {
      await api("/api/prayer", { method: "POST", body: JSON.stringify({ prayer_date: d, prayed, gratitude }) }, 0);
      if (!silent) toast("Momento de oración guardado.");
    } catch (err) {
      toast(err.message || "Error al guardar oración.", true);
    }
  }

  // ---------- Bootstrap & Refresh ----------
  async function refreshAll() {
    const dashParams = new URLSearchParams();
    if (state.panelAccountId) dashParams.set("account_id", state.panelAccountId);
    if (state.panelAsset) dashParams.set("asset", state.panelAsset);
    const data = await api(`/api/dashboard${dashParams.toString() ? `?${dashParams.toString()}` : ""}`);
    state.skins = data.skins || state.skins;
    state.strategies = data.strategies || [];
    state.emotions = data.emotions || [];
    state.behaviors = data.behaviors || [];
    state.accounts = data.accounts || [];
    state.assets = data.assets || [];
    state.trades = data.trades || [];
    state.prefs = data.prefs || state.prefs || {};
    state.stats = data.stats;
    state.byAccount = data.by_account || [];
    state.byAsset = data.by_asset || [];
    state.dbPath = data.db_path || "";

    $("cfgDbPath").textContent = state.dbPath;
    populateSelectors();
    populateVerseConfig();
    renderPanelVerse();
    renderBehaviorPills($("qBehaviorPills"), QUICK_BEHAVIORS, state.qBehaviors);
    renderBehaviorPills($("opsBehaviorPills"), state.behaviors.map((b) => b.key), state.opsBehaviors);
    renderThemeCards();
    applySkin(data.prefs?.skin || "Violeta", false);
    renderPanel();
    updatePipHud();
    renderAccounts();
    renderAssets();
    if (state.view === "operaciones") await loadFilteredTrades();
    if (state.view === "calendario") await loadCalendar();
    if (state.view === "analisis") await loadAnalysis();
    if (state.view === "psicologia") await loadPsychology();
  }

  // ---------- Wire Events ----------
  function bindEvents() {
    // Sidebar nav
    document.querySelectorAll(".nav-item").forEach((btn) => {
      btn.addEventListener("click", () => switchView(btn.dataset.view));
    });
    document.querySelectorAll("[data-goto]").forEach((btn) => {
      btn.addEventListener("click", () => switchView(btn.dataset.goto));
    });

    // Skin selector & swatches
    $("skinSelect").addEventListener("change", (e) => {
      applySkin(e.target.value, true);
      toast(`Skin aplicado: ${e.target.value}`);
    });
    document.querySelectorAll(".swatch").forEach((sw) => {
      sw.addEventListener("click", () => {
        applySkin(sw.dataset.skin, true);
        toast(`Skin aplicado: ${sw.dataset.skin}`);
      });
    });

    // Search bar
    $("globalSearch").addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        state.searchQuery = e.target.value.trim();
        switchView("operaciones");
        loadFilteredTrades();
      }
    });

    // Downloads & shutdown
    const exportCsv = () => {
      const params = new URLSearchParams();
      const acc = $("fAccount")?.value || "";
      const asset = $("fAsset")?.value || "";
      const origin = $("fOrigin")?.value || "";
      const df = $("fDateFrom")?.value || "";
      const dt = $("fDateTo")?.value || "";
      if (acc) params.set("account_id", acc);
      if (asset) params.set("asset", asset);
      if (origin) params.set("origin", origin);
      if (df) params.set("date_from", df);
      if (dt) params.set("date_to", dt);
      const q = params.toString();
      window.location.href = q ? `/api/export/csv?${q}` : "/api/export/csv";
    };
    const backupDb = () => { window.location.href = "/api/backup/db"; };
    const shutdownApp = async () => {
      if (!confirm("¿Cerrar YasFroRdz y detener el servidor local?")) return;
      try {
        await api("/api/shutdown", { method: "POST" });
      } catch (_) {}
      document.body.innerHTML = `<div style="display:grid;place-items:center;height:100vh;background:#0B0E17;color:#F1F5F9;font-family:Segoe UI,sans-serif;text-align:center;"><div><h2 style="margin:0 0 8px;">YasFroRdz cerrado correctamente</h2><p style="color:#7C8AA8;margin:0;">Puedes cerrar esta ventana.</p></div></div>`;
    };

    ["topExportCsvBtn", "opsExportCsvBtn", "cfgExportCsvBtn"].forEach((id) => $(id)?.addEventListener("click", exportCsv));
    ["topBackupDbBtn", "opsBackupBtn", "cfgBackupDbBtn"].forEach((id) => $(id)?.addEventListener("click", backupDb));
    ["topShutdownBtn", "cfgShutdownBtn"].forEach((id) => $(id)?.addEventListener("click", shutdownApp));

    // Direction segmented toggles
    bindSegToggle("qDirToggle", "qDir");
    bindSegToggle("opsDirToggle", "opsDir");

    // Sliders
    $("qIntensity").addEventListener("input", (e) => {
      $("qIntensityLabel").textContent = `${e.target.value}/10`;
    });
    $("opsIntensity").addEventListener("input", (e) => {
      $("opsIntensityLabel").textContent = intensityLabel(e.target.value);
    });
    $("refDisc").addEventListener("input", (e) => {
      $("refDiscLabel").textContent = `${e.target.value}/10`;
    });

    // Quick trade form
    $("quickResetBtn").addEventListener("click", () => {
      $("quickTradeForm").reset();
      $("qVolume").value = "0.01";
      $("qIntensity").value = "5";
      $("qIntensityLabel").textContent = "5/10";
      setSegDir($("qDirToggle"), "BUY", "qDir");
    });

    $("quickTradeForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      await withSubmitLock($("quickTradeForm"), async () => {
      try {
        const payload = {
          account_id: Number($("qAccount").value),
          asset_symbol: $("qAsset").value.trim().toUpperCase(),
          direction: state.qDir,
          volume: Number($("qVolume").value),
          entry_price: Number($("qEntry").value),
          exit_price: Number($("qExit").value),
          stop_loss: $("qSl").value || null,
          take_profit: $("qTp").value || null,
          pnl_real: $("qPnlReal").value !== "" ? Number($("qPnlReal").value) : null,
          emotion_intensity: Number($("qIntensity").value),
          emotion_before: $("qEmotionBefore").value,
          emotion_after: $("qEmotionAfter").value,
          emotion_predominant: $("qEmotionBefore").value,
          ...state.qBehaviors,
        };
        const res = await api("/api/trades", { method: "POST", body: JSON.stringify(payload) });
        toast(`Operación guardada: ${fmtMoney(res.trade.pnl_net, true)} USD (${res.trade.pnl_origin})`);
        $("qEntry").value = "";
        $("qExit").value = "";
        $("qPnlReal").value = "";
        await refreshAll();
      } catch (err) {
        toast(err.message, true);
      }
      });
    });

    // Ops full trade form
    $("opsNewBtn").addEventListener("click", resetOpsForm);
    $("opsCancelEditBtn").addEventListener("click", resetOpsForm);

    $("opsTradeForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      await withSubmitLock($("opsTradeForm"), async () => {
      const editId = $("opsEditId").value;
      const payload = {
        account_id: Number($("opsAccount").value),
        asset_symbol: $("opsAsset").value.trim().toUpperCase(),
        direction: state.opsDir,
        volume: Number($("opsVolume").value),
        entry_price: Number($("opsEntry").value),
        exit_price: Number($("opsExit").value),
        stop_loss: $("opsSl").value || null,
        take_profit: $("opsTp").value || null,
        pnl_real: $("opsPnlReal").value !== "" ? Number($("opsPnlReal").value) : null,
        commission: $("opsCommission")?.value !== "" ? Number($("opsCommission").value) : null,
        swap: $("opsSwap")?.value !== "" ? Number($("opsSwap").value) : 0,
        fee: $("opsFee")?.value !== "" ? Number($("opsFee").value) : 0,
        closed_at: $("opsClosedAt").value ? $("opsClosedAt").value.replace("T", " ") : "",
        strategy: $("opsStrategy").value,
        emotion_intensity: Number($("opsIntensity").value),
        emotion_before: $("opsEmoBefore").value,
        emotion_during: $("opsEmoDuring").value,
        emotion_after: $("opsEmoAfter").value,
        emotion_predominant: $("opsEmoDuring").value || $("opsEmoBefore").value,
        setup_notes: $("opsNotes").value.trim(),
        ...state.opsBehaviors,
      };
      try {
        if (editId) {
          const res = await api(`/api/trades/${editId}`, { method: "PUT", body: JSON.stringify(payload) });
          toast(`Operación #${editId} actualizada (${fmtMoney(res.trade.pnl_net, true)})`);
        } else {
          const res = await api("/api/trades", { method: "POST", body: JSON.stringify(payload) });
          toast(`Operación guardada (${fmtMoney(res.trade.pnl_net, true)} • ${res.trade.pnl_origin})`);
        }
        resetOpsForm();
        await refreshAll();
      } catch (err) {
        toast(err.message, true);
      }
      });
    });

    // Ops filters
    $("applyFiltersBtn").addEventListener("click", () => loadFilteredTrades().catch((e) => toast(e.message, true)));
    $("clearFiltersBtn").addEventListener("click", () => {
      $("fAccount").value = "";
      $("fAsset").value = "";
      $("fOrigin").value = "";
      $("fDateFrom").value = "";
      $("fDateTo").value = "";
      state.searchQuery = "";
      $("globalSearch").value = "";
      loadFilteredTrades().catch((e) => toast(e.message, true));
    });

    // Panel filters & Manual breakdown (v0.16.4)
    $("panelAccountSelect").addEventListener("change", async (e) => {
      state.panelAccountId = e.target.value;
      await refreshAll();
    });
    $("panelAssetSelect").addEventListener("change", async (e) => {
      state.panelAsset = e.target.value;
      await refreshAll();
    });
    $("panelResetFilterBtn").addEventListener("click", async () => {
      state.panelAccountId = "";
      state.panelAsset = "";
      await refreshAll();
    });
    document.querySelectorAll("#panelBdTabs .bd-tab").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.panelBdTab = btn.dataset.tab;
        document.querySelectorAll("#panelBdTabs .bd-tab").forEach((b) => b.classList.toggle("active", b === btn));
        renderPanelBreakdown();
      });
    });

    // Trading Calendar controls (v0.16)
    $("calPrevBtn").addEventListener("click", () => {
      state.calMonth -= 1;
      if (state.calMonth < 1) { state.calMonth = 12; state.calYear -= 1; }
      loadCalendar().catch((e) => toast(e.message, true));
    });
    $("calNextBtn").addEventListener("click", () => {
      state.calMonth += 1;
      if (state.calMonth > 12) { state.calMonth = 1; state.calYear += 1; }
      loadCalendar().catch((e) => toast(e.message, true));
    });
    $("calTodayBtn").addEventListener("click", () => {
      const now = new Date();
      state.calYear = now.getFullYear();
      state.calMonth = now.getMonth() + 1;
      loadCalendar().catch((e) => toast(e.message, true));
    });
    $("calAccount").addEventListener("change", () => loadCalendar().catch((e) => toast(e.message, true)));
    $("calAsset").addEventListener("change", () => loadCalendar().catch((e) => toast(e.message, true)));
    $("calRefreshBtn").addEventListener("click", () => loadCalendar().catch((e) => toast(e.message, true)));
    $("dayModalCloseBtn").addEventListener("click", closeDayModal);
    $("dayModalBackdrop").addEventListener("click", (e) => {
      if (e.target === $("dayModalBackdrop")) closeDayModal();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key !== "Escape") return;
      if ($("mt5ModalBackdrop") && !$("mt5ModalBackdrop").classList.contains("hidden")) {
        closeMt5Modal();
        return;
      }
      if (!$("dayModalBackdrop").classList.contains("hidden")) {
        closeDayModal();
      }
    });
    $("dayModalOpenPsyBtn").addEventListener("click", () => {
      const d = state.selectedDayIso || todayISO();
      closeDayModal();
      $("psDay").value = d;
      $("refDate").value = d;
      switchView("psicologia");
    });

    // MT5 Read-Only Sync Modal
    $("opsMt5SyncBtn")?.addEventListener("click", openMt5Modal);
    $("accMt5SyncBtn")?.addEventListener("click", openMt5Modal);
    $("mt5ModalCloseBtn")?.addEventListener("click", closeMt5Modal);
    $("mt5ModalBackdrop")?.addEventListener("click", (e) => {
      if (e.target === $("mt5ModalBackdrop")) closeMt5Modal();
    });
    $("mt5Range")?.addEventListener("change", updateMt5CustomDates);
    $("mt5AccountList")?.addEventListener("change", toggleMt5New);
    ["actMode", "actDay", "actMonth", "actYear", "actFrom", "actTo"].forEach((id) =>
      $(id)?.addEventListener("change", () => loadActivity().catch((e) => toast(e.message, true))));
    $("mt5CheckBtn")?.addEventListener("click", () => checkMt5Status(true));
    $("mt5PreviewBtn")?.addEventListener("click", () => runMt5Sync(true));
    $("mt5SyncForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      await withSubmitLock(e.currentTarget, () => runMt5Sync(false));
    });

    // Versículo del día
    $("panelVerseNextBtn")?.addEventListener("click", () => {
      const base = activeVerseIdx !== null ? activeVerseIdx : getDailyVerseIndex();
      renderPanelVerse((base + 1) % BIBLE_VERSES.length);
    });
    $("cfgVerseMode")?.addEventListener("change", syncVerseConfigVisibility);
    $("cfgFixedVerseSelect")?.addEventListener("change", syncVerseConfigVisibility);
    $("cfgVerseForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      await withSubmitLock(e.currentTarget, async () => {
        const showVerse = !!$("cfgShowVerse")?.checked;
        const mode = $("cfgVerseMode")?.value === "fixed" ? "fixed" : "daily";
        const selVal = $("cfgFixedVerseSelect")?.value || "0";
        const isCustom = mode === "fixed" && selVal === "custom";
        const payload = {
          show_verse: showVerse,
          verse_mode: mode,
          fixed_verse_index: isCustom ? 0 : (Number(selVal) || 0),
          custom_verse_text: isCustom ? ($("cfgCustomVerseText")?.value || "").trim() : "",
          custom_verse_ref: isCustom ? ($("cfgCustomVerseRef")?.value || "").trim() : "",
        };
        try {
          const saved = await api("/api/prefs", { method: "POST", body: JSON.stringify(payload) }, 0);
          state.prefs = saved;
          activeVerseIdx = null;
          renderPanelVerse();
          toast("Preferencia de versículo guardada.");
        } catch (err) {
          toast(err.message || "No se pudo guardar la preferencia.", true);
        }
      });
    });

    // Momento de oración (Psicología)
    $("psDay")?.addEventListener("change", () => loadPrayerForDate($("psDay").value));
    $("psPrayerCheck")?.addEventListener("change", () => savePrayer(true));
    $("psPrayerForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      await withSubmitLock(e.currentTarget, () => savePrayer(false));
    });

    // Analysis & Psychology
    $("anApplyBtn").addEventListener("click", () => loadAnalysis().catch((e) => toast(e.message, true)));
    $("anAccount")?.addEventListener("change", () => loadAnalysis().catch((e) => toast(e.message, true)));
    $("anAsset")?.addEventListener("change", () => loadAnalysis().catch((e) => toast(e.message, true)));
    $("anPeriod")?.addEventListener("change", () => {
      const pVal = $("anPeriod").value;
      syncAnQuickChips(pVal);
      if (pVal !== "custom") {
        loadAnalysis().catch((e) => toast(e.message, true));
      }
    });
    $("anQuickChips")?.addEventListener("click", (e) => {
      const btn = e.target.closest(".an-chip");
      if (!btn || !btn.dataset.period) return;
      $("anPeriod").value = btn.dataset.period;
      syncAnQuickChips(btn.dataset.period);
      loadAnalysis().catch((err) => toast(err.message, true));
    });
    $("anDateFrom")?.addEventListener("change", () => {
      $("anPeriod").value = "custom";
      syncAnQuickChips("custom");
    });
    $("anDateTo")?.addEventListener("change", () => {
      $("anPeriod").value = "custom";
      syncAnQuickChips("custom");
    });
    $("anCompareMode")?.addEventListener("change", () => {
      syncAnCompareVisibility();
      const mode = $("anCompareMode").value;
      if (mode !== "custom") {
        loadAnalysis().catch((e) => toast(e.message, true));
      } else if ($("anCompareFrom").value && $("anCompareTo").value) {
        loadAnalysis().catch((e) => toast(e.message, true));
      }
    });
    $("anCompareFrom")?.addEventListener("change", () => {
      if ($("anCompareMode").value === "custom" && $("anCompareFrom").value && $("anCompareTo").value) {
        loadAnalysis().catch((e) => toast(e.message, true));
      }
    });
    $("anCompareTo")?.addEventListener("change", () => {
      if ($("anCompareMode").value === "custom" && $("anCompareFrom").value && $("anCompareTo").value) {
        loadAnalysis().catch((e) => toast(e.message, true));
      }
    });
    $("psApplyBtn").addEventListener("click", () => loadPsychology().catch((e) => toast(e.message, true)));

    // Reflections form
    $("reflectionForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      await withSubmitLock($("reflectionForm"), async () => {
      const payload = {
        reflection_date: $("refDate").value,
        mood: $("refMood").value,
        discipline_score: Number($("refDisc").value),
        followed_plan_summary: $("refPlan").value.trim(),
        mistakes_summary: $("refMistakes").value.trim(),
        lessons_learned: $("refLessons").value.trim(),
        tomorrow_focus: $("refFocus").value.trim(),
      };
      try {
        await api("/api/reflections", { method: "POST", body: JSON.stringify(payload) });
        toast("Reflexión diaria guardada");
        $("refPlan").value = "";
        $("refMistakes").value = "";
        $("refLessons").value = "";
        $("refFocus").value = "";
        await loadPsychology();
      } catch (err) {
        toast(err.message, true);
      }
      });
    });

    // Accounts form
    $("accountForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      await withSubmitLock($("accountForm"), async () => {
      const payload = {
        name: $("accName").value.trim(),
        broker: $("accBroker").value.trim(),
        account_type: $("accType").value,
        currency: $("accCurrency").value.trim().toUpperCase() || "USD",
        initial_balance: Number($("accBalance").value),
      };
      try {
        const editId = $("accountForm").dataset.editId;
        await api(editId ? `/api/accounts/${editId}` : "/api/accounts", {
          method: editId ? "PUT" : "POST",
          body: JSON.stringify(payload),
        }, 0);
        toast(`Cuenta "${payload.name}" ${editId ? "actualizada" : "creada"}`);
        setAccountForm(null);
        await refreshAll();
      } catch (err) {
        toast(err.message, true);
      }
      });
    });

    // Assets form
    $("asPicker")?.addEventListener("change", (e) => {
      fillAssetFormFromSymbol(e.target.value);
    });
    $("assetClearBtn").addEventListener("click", () => {
      if ($("asPicker")) $("asPicker").value = "__OTHER__";
      fillAssetFormFromSymbol("__OTHER__");
    });

    $("assetForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      await withSubmitLock($("assetForm"), async () => {
      const payload = {
        symbol: $("asSymbol").value.trim().toUpperCase(),
        name: $("asName").value.trim(),
        category: $("asCategory").value,
        contract_size: Number($("asContractSize").value),
        volume_step: Number($("asTickSize").value),
        min_volume: Number($("asTickValue").value),
        tick_size: Number($("asTickSize").value),
        tick_value: Number($("asTickValue").value),
        commission_per_lot: Number($("asComm").value),
        spread_default: Number($("asSpread").value),
        is_default_spec: Number($("asIsDefault").value),
        notes: $("asNotes").value.trim(),
      };
      try {
        await api("/api/assets", { method: "POST", body: JSON.stringify(payload) });
        toast(`Activo ${payload.symbol} guardado`);
        await refreshAll();
        ensureSelectOption($("asPicker"), payload.symbol, `${payload.symbol} — ${payload.name || payload.symbol}`);
      } catch (err) {
        toast(err.message, true);
      }
      });
    });
  }

  function showDiagnosticPanel(err) {
    const existing = document.getElementById("diagBanner");
    if (existing) existing.remove();
    const isServerError = Boolean(err?.status && err.status >= 400) || /Error interno/i.test(String(err?.message || ""));
    const title = isServerError ? "Error interno en la app" : "No se pudo conectar con el servidor local";
    const desc = isServerError
      ? "El servidor local respondio con un error al procesar la solicitud. Revisa <code>yasfrordz_error.log</code> para mas detalle."
      : "Verifica que la ventana de consola de <strong>YasFroRdz</strong> siga abierta.";
    const banner = document.createElement("div");
    banner.id = "diagBanner";
    banner.style.cssText =
      "position:fixed;inset:24px;z-index:2000;display:grid;place-items:center;background:rgba(11,14,23,0.94);backdrop-filter:blur(8px);border:1px solid #F43F5E;border-radius:14px;padding:24px;text-align:center;color:#F1F5F9;font-family:Segoe UI,sans-serif;";
    banner.innerHTML = `
      <div style="max-width:520px;">
        <h2 style="margin:0 0 10px;color:#FB7185;">${title}</h2>
        <p style="margin:0 0 12px;color:#B4C0D8;font-size:0.9rem;line-height:1.5;">
          ${desc}<br/>
          URL actual: <code>${escapeHtml(window.location.origin)}</code>
        </p>
        <div style="background:#0F1422;border:1px solid #252E47;border-radius:8px;padding:10px;font-family:monospace;font-size:0.8rem;color:#FDE08A;margin-bottom:16px;word-break:break-word;">
          ${escapeHtml(err?.message || String(err))}
        </div>
        <button type="button" id="diagRetryBtn" style="padding:9px 18px;border:none;border-radius:9px;background:linear-gradient(95deg,#2DD4BF,#8B5CF6);color:#071019;font-weight:800;cursor:pointer;">
          Reintentar conexion
        </button>
      </div>
    `;
    document.body.appendChild(banner);
    document.getElementById("diagRetryBtn")?.addEventListener("click", () => {
      banner.remove();
      init();
    });
  }

  function startHeartbeat() {
    const beat = () => {
      fetch("/api/heartbeat", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" }).catch(() => {});
    };
    beat();
    setInterval(beat, 12000);
  }

  async function loadBackupsList() {
    const tbody = $("cfgBackupsBody");
    if (!tbody) return;
    try {
      const data = await api("/api/backups");
      const list = data.backups || [];
      if (!list.length) {
        tbody.innerHTML = `<tr><td colspan="5" class="empty-state">No hay respaldos todavía.</td></tr>`;
        return;
      }
      tbody.innerHTML = list
        .map((b) => {
          const kb = Math.max(1, Math.round((b.size_bytes || 0) / 1024));
          const tc = b.trade_count === null || b.trade_count === undefined ? "—" : String(b.trade_count);
          return `<tr>
            <td><code>${escapeHtml(b.filename)}</code></td>
            <td>${escapeHtml(b.modified_at || "-")}</td>
            <td>${escapeHtml(tc)}</td>
            <td>${kb} KB</td>
            <td><button type="button" class="icon-action" data-restore="${escapeHtml(b.filename)}" data-trades="${escapeHtml(tc)}" data-date="${escapeHtml(b.modified_at || "-")}" data-kb="${kb}" title="Restaurar">Restaurar</button></td>
          </tr>`;
        })
        .join("");
      tbody.querySelectorAll("[data-restore]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const name = btn.getAttribute("data-restore");
          if (!name) return;
          const tc = btn.getAttribute("data-trades") || "—";
          const dt = btn.getAttribute("data-date") || "-";
          const kb = btn.getAttribute("data-kb") || "?";
          if (!confirm(`¿Restaurar el respaldo «${name}»?\nFecha: ${dt} | Tamaño: ${kb} KB | Operaciones: ${tc}\nSe creará una copia de seguridad de la base actual antes de sobrescribirla.`)) return;
          try {
            const res = await api("/api/backups/restore", {
              method: "POST",
              body: JSON.stringify({ filename: name }),
            });
            toast(`Base restaurada desde ${name}. Copia previa: ${res.pre_restore_backup || "-"}`);
            await refreshAll();
            await loadBackupsList();
          } catch (err) {
            toast(err.message || "No se pudo restaurar", true);
          }
        });
      });
    } catch (err) {
      tbody.innerHTML = `<tr><td colspan="5" class="empty-state">${escapeHtml(err.message || "Error")}</td></tr>`;
    }
  }

  // ---------- Window Controls (v0.18.3: Fullscreen / Compact / Floating PiP HUD) ----------
  let pipWindow = null;
  let compactActive = false;

  function computeTodayStats() {
    const today = todayISO();
    const list = (state.trades || []).filter((t) => String(t.trade_date || "").slice(0, 10) === today);
    const net = list.reduce((acc, t) => acc + Number(t.pnl_net ?? t.net ?? 0), 0);
    return { count: list.length, net };
  }

  function updatePipHud() {
    if (!pipWindow || pipWindow.closed) return;
    const doc = pipWindow.document;
    const s = state.stats || {};
    const tToday = computeTodayStats();
    const elTotal = doc.getElementById("pipTotalNet");
    const elToday = doc.getElementById("pipTodayNet");
    const elWr = doc.getElementById("pipWinRate");
    const elCnt = doc.getElementById("pipTodayCount");
    const elTotalCnt = doc.getElementById("pipTotalCount");
    if (elTotal) {
      const v = Number(s.net_pnl || 0);
      elTotal.textContent = fmtMoney(v);
      elTotal.className = "pip-val " + (v >= 0 ? "win" : "loss");
    }
    if (elToday) {
      elToday.textContent = fmtMoney(tToday.net);
      elToday.className = "pip-val " + (tToday.net >= 0 ? "win" : "loss");
    }
    if (elWr) elWr.textContent = `${Number(s.win_rate || 0).toFixed(1)}%`;
    if (elCnt) elCnt.textContent = String(tToday.count);
    if (elTotalCnt) elTotalCnt.textContent = String(s.total_trades || (state.trades || []).length || 0);
  }

  function setCompactBtnState(active) {
    const btn = $("topCompactBtn");
    if (!btn) return;
    btn.classList.toggle("is-active", !!active);
    const lbl = btn.querySelector(".win-btn-label");
    if (lbl) lbl.textContent = active ? "Expandir" : "Compacto";
  }

  function closePipHud() {
    if (pipWindow && !pipWindow.closed) {
      try { pipWindow.close(); } catch (_) { /* ignore */ }
    }
    pipWindow = null;
    if (!compactActive) setCompactBtnState(false);
  }

  async function openPipHud() {
    try {
      const pw = await window.documentPictureInPicture.requestWindow({ width: 320, height: 210 });
      pipWindow = pw;
      const doc = pw.document;
      doc.title = "YasFroRdz — HUD";
      const bg = getComputedStyle(document.documentElement).getPropertyValue("--bg").trim() || "#0b0e17";
      const card = getComputedStyle(document.documentElement).getPropertyValue("--card").trim() || "#131826";
      const text = getComputedStyle(document.documentElement).getPropertyValue("--text").trim() || "#f1f5f9";
      const muted = getComputedStyle(document.documentElement).getPropertyValue("--muted").trim() || "#94a3b8";
      const border = getComputedStyle(document.documentElement).getPropertyValue("--border").trim() || "#252f47";
      const accent = getComputedStyle(document.documentElement).getPropertyValue("--accent").trim() || "#2dd4bf";
      const style = doc.createElement("style");
      style.textContent = `
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body { font-family: system-ui, -apple-system, Segoe UI, sans-serif; background: ${bg}; color: ${text}; padding: 10px; }
        .hud { background: ${card}; border: 1px solid ${border}; border-radius: 12px; padding: 10px 12px; }
        .hud-top { display: flex; align-items: center; justify-content: space-between; margin-bottom: 10px; }
        .hud-brand { display: flex; align-items: center; gap: 8px; font-weight: 700; font-size: 0.92rem; }
        .hud-brand img { width: 28px; height: 28px; object-fit: contain; }
        .hud-btn { background: transparent; color: ${accent}; border: 1px solid ${accent}; border-radius: 8px; padding: 4px 8px; font-size: 0.72rem; cursor: pointer; }
        .hud-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
        .pip-box { background: rgba(255,255,255,0.03); border: 1px solid ${border}; border-radius: 8px; padding: 6px 8px; }
        .pip-lbl { font-size: 0.68rem; color: ${muted}; margin-bottom: 2px; }
        .pip-val { font-size: 0.98rem; font-weight: 700; }
        .pip-val.win { color: #2dd4bf; }
        .pip-val.loss { color: #f87171; }
      `;
      doc.head.appendChild(style);
      doc.body.innerHTML = `
        <div class="hud">
          <div class="hud-top">
            <div class="hud-brand">
              <img src="${window.location.origin}/assets/seraph_closed.webp" alt="YasFroRdz" />
              <span>YasFroRdz</span>
            </div>
            <button id="pipBackBtn" type="button" class="hud-btn">Volver</button>
          </div>
          <div class="hud-grid">
            <div class="pip-box"><div class="pip-lbl">P/L Hoy</div><div id="pipTodayNet" class="pip-val">—</div></div>
            <div class="pip-box"><div class="pip-lbl">P/L Total</div><div id="pipTotalNet" class="pip-val">—</div></div>
            <div class="pip-box"><div class="pip-lbl">Win Rate</div><div id="pipWinRate" class="pip-val">—</div></div>
            <div class="pip-box"><div class="pip-lbl">Ops (Hoy / Total)</div><div class="pip-val"><span id="pipTodayCount">0</span> / <span id="pipTotalCount">0</span></div></div>
          </div>
        </div>
      `;
      doc.getElementById("pipBackBtn")?.addEventListener("click", () => {
        try { window.focus(); } catch (_) { /* ignore */ }
        closePipHud();
      });
      pw.addEventListener("pagehide", () => {
        pipWindow = null;
        if (!compactActive) setCompactBtnState(false);
      });
      setCompactBtnState(true);
      updatePipHud();
      return true;
    } catch (_) {
      pipWindow = null;
      return false;
    }
  }

  async function toggleCompactMode() {
    if (pipWindow && !pipWindow.closed) {
      closePipHud();
      return;
    }
    if (compactActive) {
      compactActive = false;
      document.body.classList.remove("compact-window");
      setCompactBtnState(false);
      try { window.resizeTo(1280, 820); } catch (_) { /* ignore */ }
      return;
    }
    // Preferir ventana flotante siempre encima (Document Picture-in-Picture)
    if (window.documentPictureInPicture && typeof window.documentPictureInPicture.requestWindow === "function") {
      const ok = await openPipHud();
      if (ok) return;
    }
    // Respaldo: modo compacto en la propia ventana
    toast("Modo compacto local activado (este navegador no soporta ventana flotante PiP).");
    compactActive = true;
    document.body.classList.add("compact-window");
    setCompactBtnState(true);
    try {
      window.resizeTo(440, 620);
      const sx = Math.max(0, (window.screen?.availWidth || 1280) - 460);
      window.moveTo(sx, 20);
    } catch (_) { /* ignore */ }
  }

  function updateFullscreenBtnState() {
    const btn = $("topFullscreenBtn");
    const icon = $("topFullscreenIcon");
    const active = !!document.fullscreenElement;
    if (btn) {
      btn.classList.toggle("is-active", active);
      btn.title = active ? "Salir de pantalla completa" : "Pantalla completa";
    }
    if (icon) {
      icon.innerHTML = active
        ? '<path d="M9 3v3a2 2 0 01-2 2H4m16 0h-3a2 2 0 01-2-2V3m0 18v-3a2 2 0 012-2h3M4 16h3a2 2 0 012 2v3" stroke-linecap="round" stroke-linejoin="round"/>'
        : '<path d="M8 3H5a2 2 0 00-2 2v3m18 0V5a2 2 0 00-2-2h-3m0 18h3a2 2 0 002-2v-3M3 16v3a2 2 0 002 2h3" stroke-linecap="round" stroke-linejoin="round"/>';
    }
  }

  async function toggleFullscreen() {
    try {
      if (!document.fullscreenElement) {
        await document.documentElement.requestFullscreen();
      } else {
        await document.exitFullscreen();
      }
    } catch (err) {
      toast("No se pudo cambiar pantalla completa en este navegador.", true);
    }
    updateFullscreenBtnState();
  }

  function bindWindowControls() {
    $("topFullscreenBtn")?.addEventListener("click", () => toggleFullscreen());
    $("topCompactBtn")?.addEventListener("click", () => toggleCompactMode());
    document.addEventListener("fullscreenchange", () => updateFullscreenBtnState());
    updateFullscreenBtnState();
  }

  // ---------- Init ----------
  async function init() {
    $("opsClosedAt").value = nowLocalInput();
    $("refDate").value = todayISO();
    $("psDay").value = todayISO();
    bindEvents();
    bindWindowControls();

    // v0.18.4: Soft warning for extreme USD/punto (non-blocking)
    $("asContractSize")?.addEventListener("input", () => {
      const warn = $("asContractSizeWarn");
      const val = Number($("asContractSize").value);
      if (!warn) return;
      if (!isNaN(val) && val > 0 && (val > 1000000 || val < 0.0001)) {
        warn.textContent = "Aviso: valor inusualmente extremo; verifica que coincida con tu broker.";
        warn.style.display = "block";
      } else {
        warn.style.display = "none";
      }
    });
    // v0.18.4: Marcar operación como sin evaluar en Psicología (flags en NULL)
    $("opsClearPsyBtn")?.addEventListener("click", async () => {
      const id = Number($("opsEditId")?.value || 0);
      if (!id) {
        toast("Abre una operación guardada para marcarla como sin evaluar.", true);
        return;
      }
      if (!confirm("¿Marcar esta operación como «sin evaluar» en Psicología? Se excluirán sus flags de las métricas.")) return;
      try {
        await api(`/api/trades/${id}`, {
          method: "PUT",
          body: JSON.stringify({ clear_psychology: true }),
        });
        state.opsBehaviors.clear();
        renderBehaviorPills($("opsBehaviorPills"), state.behaviors.map((b) => b.key), state.opsBehaviors);
        toast("Operación marcada como sin evaluar en Psicología.");
        await refreshAll();
      } catch (err) {
        toast(err.message || "No se pudo actualizar la operación", true);
      }
    });
    $("cfgRefreshBackupsBtn")?.addEventListener("click", () => loadBackupsList());
    try {
      await refreshAll();
      startHeartbeat();
    } catch (err) {
      toast(`${err?.status ? "Error interno en la app" : "No se pudo conectar con el servidor local"}: ${err.message}`, true);
      showDiagnosticPanel(err);
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})();
