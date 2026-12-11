// Daily Finance Hub - Clean Financial Terminal Logic
let currentCategory = "ALL";
let currentSentiment = "ALL";
let currentImpact = "ALL";
let searchQuery = "";
let activeWatchlistTag = "";

let rawNewsData = [];
let marketData = [];
let quantData = {};
let briefingData = {};
let watchlist = [];
let journalEntries = [];

const DEFAULT_JOURNAL_ENTRIES = [
  {
    id: "j_1",
    date: "2026-11-10 10:15",
    category: "TRADING",
    tag: "交易覆盤",
    title: "BTC / ETH 紐約盤關鍵支撐與回調進場觀察",
    content: "【盤勢結構】美股開盤後市場震盪加劇，短線跌破亞歐盤低點引發部分合約停損後迅速拉回，15 分鐘線出現長下影線止跌訊號。\n【進出場依據】於 Fibonacci 0.618 支撐區間介入多單，停損設於前低下方，盈虧比抓 1:3。\n【操作檢討】永續合約資金費率維持在 0.01% 正常區間，未見過度槓桿；後續嚴格遵守右側訊號確認後再行建倉。"
  },
  {
    id: "j_2",
    date: "2026-11-10 09:30",
    category: "INDUSTRY",
    tag: "產業研究",
    title: "AI 伺服器與半導體供應鏈：CoWoS 與電源/散熱模組訂單追蹤",
    content: "【產業影響】北美雲端大廠 (CSP) 資本支出維持雙位數成長，台積電 CoWoS 產能吃緊持續推升封測與設備委外需求；GB200 高瓦數機櫃標配 BBU 備援電池，帶動台達電 (2308)、光寶科 (2301) 產品單價與獲利表現。\n【數據驗證】後續追蹤台積電 ADR 溢價率是否持續維持高檔，以及供應鏈月營收 YoY 成長斜率。"
  }
];

document.addEventListener("DOMContentLoaded", async () => {
  lucide.createIcons();
  initEventListeners();
  loadLocalJournal();
  await loadDiscordConfig();
  await loadAllData();
  fetchBrowserLiveQuantSupplement();
  checkBrowserAutoDiscordPush();

  // Check auto-push every 30 seconds while tab is open
  setInterval(() => {
    checkBrowserAutoDiscordPush();
  }, 30 * 1000);

  // Auto refresh every 5 minutes
  setInterval(() => {
    loadAllData(false);
    fetchBrowserLiveQuantSupplement();
  }, 5 * 60 * 1000);
});

function initEventListeners() {
  // Refresh Button
  document.getElementById("btn-refresh-data").addEventListener("click", () => {
    triggerManualRefresh();
  });

  // Portal Bar Collapse Toggle (方案二)
  const portalBar = document.getElementById("portal-bar");
  const portalToggleBtn = document.getElementById("btn-portal-toggle");
  const portalToggleText = document.getElementById("portal-toggle-text");
  if (portalBar && portalToggleBtn) {
    const isCollapsed = localStorage.getItem("spidey_portal_collapsed") === "true";
    if (isCollapsed) {
      portalBar.classList.add("collapsed");
      if (portalToggleText) portalToggleText.innerText = "展開 ▾";
    }

    portalToggleBtn.addEventListener("click", () => {
      const nowCollapsed = portalBar.classList.toggle("collapsed");
      if (portalToggleText) {
        portalToggleText.innerText = nowCollapsed ? "展開 ▾" : "收合 ▴";
      }
      localStorage.setItem("spidey_portal_collapsed", nowCollapsed);
    });
  }

  // Toolbox Dropdown Toggle
  const toolboxBtn = document.getElementById("btn-toolbox-toggle");
  const toolboxMenu = document.getElementById("toolbox-menu");
  if (toolboxBtn && toolboxMenu) {
    toolboxBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      toolboxMenu.classList.toggle("open");
    });
    document.addEventListener("click", (e) => {
      if (!toolboxMenu.contains(e.target) && e.target !== toolboxBtn) {
        toolboxMenu.classList.remove("open");
      }
    });
  }

  // Workspace Mode Switcher (News vs Trading Journal)
  const modeNewsBtn = document.getElementById("mode-btn-news");
  const modeJournalBtn = document.getElementById("mode-btn-journal");
  const jumpJournalBtn = document.getElementById("btn-jump-journal");
  if (modeNewsBtn && modeJournalBtn) {
    modeNewsBtn.addEventListener("click", () => switchWorkspaceMode("NEWS"));
    modeJournalBtn.addEventListener("click", () => switchWorkspaceMode("JOURNAL"));
  }
  if (jumpJournalBtn) {
    jumpJournalBtn.addEventListener("click", () => {
      switchWorkspaceMode("JOURNAL");
      document.getElementById("mode-btn-journal").scrollIntoView({ behavior: "smooth", block: "center" });
    });
  }

  // Simple Journal Add Button
  const addJournalBtn = document.getElementById("btn-journal-add");
  if (addJournalBtn) addJournalBtn.addEventListener("click", addJournalEntry);

  // Export Modal Buttons
  document.getElementById("btn-export-modal").addEventListener("click", openExportModal);
  document.getElementById("close-modal-btn").addEventListener("click", closeExportModal);
  document.getElementById("close-modal-footer").addEventListener("click", closeExportModal);
  document.getElementById("copy-export-btn").addEventListener("click", copyExportContent);

  // Discord Modal Buttons
  document.getElementById("btn-discord-modal").addEventListener("click", openDiscordModal);
  document.getElementById("close-discord-modal-btn").addEventListener("click", closeDiscordModal);
  document.getElementById("btn-discord-save").addEventListener("click", saveDiscordConfig);
  document.getElementById("btn-discord-test").addEventListener("click", testDiscordConnection);
  document.getElementById("btn-discord-push-now").addEventListener("click", () => pushDiscordBriefingNow(false));
  const previewRefreshBtn = document.getElementById("btn-discord-refresh-preview");
  if (previewRefreshBtn) {
    previewRefreshBtn.addEventListener("click", renderDiscordPreview);
  }

  // Export Format Tabs
  document.getElementById("tab-fmt-markdown").addEventListener("click", (e) => switchExportFormat(e, "markdown"));
  document.getElementById("tab-fmt-telegram").addEventListener("click", (e) => switchExportFormat(e, "telegram"));
  document.getElementById("tab-fmt-line").addEventListener("click", (e) => switchExportFormat(e, "line"));

  // Category Tabs
  document.querySelectorAll("#category-tabs .tab-btn").forEach(btn => {
    btn.addEventListener("click", (e) => {
      document.querySelectorAll("#category-tabs .tab-btn").forEach(b => b.classList.remove("active"));
      e.target.classList.add("active");
      currentCategory = e.target.getAttribute("data-cat");
      renderNewsFeed();
    });
  });

  // Search Input
  document.getElementById("news-search-input").addEventListener("input", (e) => {
    searchQuery = e.target.value.toLowerCase().trim();
    renderNewsFeed();
  });

  // Sentiment Filter
  document.getElementById("sentiment-select").addEventListener("change", (e) => {
    currentSentiment = e.target.value;
    renderNewsFeed();
  });

  // Impact Filter
  document.getElementById("impact-select").addEventListener("change", (e) => {
    currentImpact = e.target.value;
    renderNewsFeed();
  });
}

function switchWorkspaceMode(mode) {
  const newsView = document.getElementById("workspace-news-view");
  const journalView = document.getElementById("workspace-journal-view");
  const newsBtn = document.getElementById("mode-btn-news");
  const journalBtn = document.getElementById("mode-btn-journal");

  if (mode === "JOURNAL") {
    newsView.style.display = "none";
    journalView.style.display = "block";
    newsBtn.classList.remove("active");
    journalBtn.classList.add("active");
    renderJournalList();
  } else {
    newsView.style.display = "block";
    journalView.style.display = "none";
    newsBtn.classList.add("active");
    journalBtn.classList.remove("active");
  }
}

async function loadAllData(showSpin = true) {
  if (showSpin) {
    document.getElementById("spin-icon").classList.add("spinning");
  }
  try {
    const t = Date.now();
    const [mRes, nRes, bRes, wRes, jRes] = await Promise.all([
      fetch(`/api/market?t=${t}`).then(r => r.json()).catch(() => ({})),
      fetch(`/api/news?t=${t}`).then(r => r.json()).catch(() => ({})),
      fetch(`/api/briefing?t=${t}`).then(r => r.json()).catch(() => ({})),
      fetch(`/api/watchlist?t=${t}`).then(r => r.json()).catch(() => ({})),
      fetch(`/api/journal?t=${t}`).then(r => r.json()).catch(() => ({}))
    ]);

    if (mRes.status === "success") {
      marketData = mRes.data || [];
      if (mRes.quant) quantData = mRes.quant;
    }
    if (nRes.status === "success") rawNewsData = nRes.data || [];
    if (bRes.status === "success") briefingData = bRes.data || {};
    if (wRes.status === "success") watchlist = wRes.data || [];
    if (jRes.status === "success" && Array.isArray(jRes.data) && jRes.data.length > 0) {
      if (!localStorage.getItem("spidey_trading_journal")) {
        journalEntries = jRes.data;
        localStorage.setItem("spidey_trading_journal", JSON.stringify(journalEntries));
      }
    }

    document.getElementById("last-updated-time").innerText = `最後更新：${nRes.last_updated || new Date().toLocaleTimeString()}`;

    renderQuantDashboard();
    renderMarketCards();
    renderBriefingPanel();
    renderWatchlistTags();
    renderNewsFeed();
    renderJournalList();
  } catch (err) {
    console.error("Error loading data:", err);
  } finally {
    if (showSpin) {
      setTimeout(() => {
        document.getElementById("spin-icon").classList.remove("spinning");
      }, 500);
    }
  }
}

async function fetchBrowserLiveQuantSupplement() {
  try {
    const resp = await fetch("https://api.alternative.me/fng/?limit=2");
    if (resp.ok) {
      const data = await resp.json();
      if (data.data && data.data.length > 0) {
        const val = parseInt(data.data[0].value, 10);
        const prev = data.data.length > 1 ? parseInt(data.data[1].value, 10) : val;
        const cls = data.data[0].value_classification;
        const clsMap = {
          "Extreme Greed": "極度貪婪 (80-100)",
          "Greed": "貪婪偏多 (55-79)",
          "Neutral": "中性觀望 (45-54)",
          "Fear": "恐慌偏空 (25-44)",
          "Extreme Fear": "極度恐慌 (0-24)"
        };
        if (!quantData) quantData = {};
        quantData.fear_greed = {
          value: val,
          classification: clsMap[cls] || cls,
          prev_value: prev,
          change: val - prev
        };
        renderQuantDashboard();
      }
    }
  } catch (e) {
    // Fallback handled by backend
  }
}

async function triggerManualRefresh() {
  document.getElementById("spin-icon").classList.add("spinning");
  try {
    await fetch("/api/refresh", { method: "POST" });
    await loadAllData(false);
    await fetchBrowserLiveQuantSupplement();
  } catch (e) {
    console.error("Manual refresh failed:", e);
  } finally {
    document.getElementById("spin-icon").classList.remove("spinning");
  }
}

/* Render Quant & Derivatives Dashboard */
function renderQuantDashboard() {
  const container = document.getElementById("quant-dashboard-container");
  if (!container) return;

  const fg = (quantData && quantData.fear_greed) || { value: 68, classification: "貪婪偏多 (55-79)", prev_value: 64 };
  const fr = (quantData && quantData.funding_rates) || {
    btc_rate_pct: 0.0105,
    btc_annualized_pct: 11.49,
    eth_rate_pct: 0.0098,
    crowding_signal: "費率平穩中性 (0.01% 基準附近)",
    action_hint: "槓桿結構正常，留意關鍵支撐位表現。"
  };

  const mMap = {};
  (marketData || []).forEach(m => { mMap[m.symbol] = m; });
  const tsmPrice = mMap["TSM"] ? mMap["TSM"].price : ((quantData && quantData.tsmc_adr && quantData.tsmc_adr.adr_price) || 198.5);
  const tw2330Price = mMap["2330.TW"] ? mMap["2330.TW"].price : ((quantData && quantData.tsmc_adr && quantData.tsmc_adr.tw_price) || 1065);
  const usdTwd = mMap["TWD=X"] ? mMap["TWD=X"].price : ((quantData && quantData.tsmc_adr && quantData.tsmc_adr.usd_twd) || 32.18);
  const impliedTw = ((tsmPrice * usdTwd) / 5.0).toFixed(1);
  const adrPrem = (((impliedTw - tw2330Price) / tw2330Price) * 100).toFixed(2);

  const us10y = mMap["^TNX"] ? mMap["^TNX"].price : ((quantData && quantData.macro_liquidity && quantData.macro_liquidity.us10y) || 4.32);
  const dxy = mMap["DX-Y.NYB"] ? mMap["DX-Y.NYB"].price : ((quantData && quantData.macro_liquidity && quantData.macro_liquidity.dxy) || 104.85);
  const vix = mMap["^VIX"] ? mMap["^VIX"].price : ((quantData && quantData.macro_liquidity && quantData.macro_liquidity.vix) || 15.20);

  const fgColor = fg.value >= 55 ? "#10b981" : (fg.value <= 40 ? "#ef4444" : "#f59e0b");
  const frSign = fr.btc_rate_pct >= 0 ? "+" : "";
  const adrSign = adrPrem >= 0 ? "+" : "";

  container.innerHTML = `
    <!-- Card 1: Crypto Fear & Greed Index -->
    <div class="quant-card">
      <div class="quant-card-header">
        <span>恐懼與貪婪指數 (Fear & Greed)</span>
        <a href="https://alternative.me/crypto/fear-and-greed-index/" target="_blank" style="color:#60a5fa; text-decoration:none; font-size:11px;">來源 ↗</a>
      </div>
      <div class="quant-card-main">
        <span class="quant-big-val" style="color:${fgColor};">${fg.value}<span style="font-size:13px; color:#94a3b8;"> / 100</span></span>
        <span class="quant-sub-pill" style="color:${fgColor}; border-color:${fgColor}44; background:${fgColor}14;">昨日: ${fg.prev_value}</span>
      </div>
      <div class="gauge-bar-bg" style="height:5px; margin-bottom:8px;">
        <div class="gauge-bar-fill" style="width:${fg.value}%;"></div>
      </div>
      <div class="quant-card-desc">
        <strong>目前狀態：</strong>${fg.classification}<br>
        <span style="color:#94a3b8;">指數高於 75 宜留意追高風險；低於 30 為市場偏度恐慌區間。</span>
      </div>
    </div>

    <!-- Card 2: Funding Rate -->
    <div class="quant-card">
      <div class="quant-card-header">
        <span>永續合約資金費率 (Funding Rate)</span>
        <a href="https://www.coinglass.com/zh-TW/LiquidationData" target="_blank" style="color:#f59e0b; text-decoration:none; font-size:11px;">爆倉數據 ↗</a>
      </div>
      <div class="quant-card-main">
        <span class="quant-big-val">${frSign}${fr.btc_rate_pct}%</span>
        <span class="quant-sub-pill">ETH: ${fr.eth_rate_pct >= 0 ? "+" : ""}${fr.eth_rate_pct}% ｜ 年化約 ${fr.btc_annualized_pct}%</span>
      </div>
      <div class="quant-card-desc">
        <strong>籌碼訊號：</strong>${fr.crowding_signal}<br>
        <span style="color:#94a3b8;">${fr.action_hint}</span>
      </div>
    </div>

    <!-- Card 3: TSMC ADR Premium -->
    <div class="quant-card">
      <div class="quant-card-header">
        <span>台積電 ADR 溢價率 (TSM)</span>
        <a href="https://www.cmoney.tw/forum/stock/2330" target="_blank" style="color:#60a5fa; text-decoration:none; font-size:11px;">籌碼分析 ↗</a>
      </div>
      <div class="quant-card-main">
        <span class="quant-big-val" style="color:#10b981;">${adrSign}${adrPrem}%</span>
        <span class="quant-sub-pill">折合台股: ${impliedTw} 元 (現股 ${tw2330Price} 元)</span>
      </div>
      <div class="quant-card-desc">
        <strong>換算基礎：</strong>美股 TSM $${tsmPrice}，匯率 ${usdTwd}。<br>
        <span style="color:#94a3b8;">ADR 溢價反映外資對半導體先進製程之整體偏好。</span>
      </div>
    </div>

    <!-- Card 4: Macro Liquidity -->
    <div class="quant-card">
      <div class="quant-card-header">
        <span>總體經濟流動性指標</span>
        <a href="https://www.tradingview.com/symbols/US10Y/" target="_blank" style="color:#60a5fa; text-decoration:none; font-size:11px;">10Y 殖利率 ↗</a>
      </div>
      <div class="quant-card-main">
        <span class="quant-big-val">${us10y}%</span>
        <span class="quant-sub-pill">美元 DXY: ${dxy} ｜ 恐慌 VIX: ${vix}</span>
      </div>
      <div class="quant-card-desc">
        <strong>市場環境：</strong>${vix < 18 ? "波動率溫和，資金偏好平穩" : "市場波動加劇，注意風險控制"}<br>
        <span style="color:#94a3b8;">美債殖利率走勢為全球成長股與資產折現率之重要依據。</span>
      </div>
    </div>
  `;
}

/* Render Market Cards */
function renderMarketCards() {
  const container = document.getElementById("market-cards-container");
  if (!marketData || marketData.length === 0) {
    container.innerHTML = `<div style="color:var(--text-muted);">載入中...</div>`;
    return;
  }

  container.innerHTML = marketData.map(item => {
    const isUp = item.status === "UP";
    const sign = isUp ? "+" : "";
    const changeClass = isUp ? "UP" : "DOWN";
    const detailUrl = item.detail_url || "#";
    const links = item.platform_links || [];

    const platformBadgesHtml = links.map(p => `
      <a href="${p.url}" target="_blank" class="platform-badge-link" title="開啟 ${p.label}">
        ${p.label} ↗
      </a>
    `).join("");

    return `
      <div class="market-card">
        <div class="market-head">
          <a href="${detailUrl}" target="_blank" class="market-name-link">
            ${item.name}
          </a>
        </div>

        <a href="${detailUrl}" target="_blank" class="market-price-link">
          <div class="market-price-row">
            <span class="market-price">${Number(item.price || 0).toLocaleString()}</span>
            <span class="market-change ${changeClass}">${sign}${item.change_pct}%</span>
          </div>
        </a>

        <div class="platform-links-row">
          ${platformBadgesHtml}
        </div>
      </div>
    `;
  }).join("");
}

function cleanLegacyText(text) {
  if (!text) return "";
  return text
    .replace(/\$--/g, "即時連線中")
    .replace(/【腦哥\s*Chill\s*塊[練鏈]式重點整理】/g, "【重點整理】")
    .replace(/腦哥\s*Chill\s*塊[練鏈]式/g, "")
    .replace(/腦哥式風險提示/g, "風險提示")
    .replace(/腦哥/g, "")
    .replace(/Chill\s*塊[練鏈]/g, "")
    .replace(/蜘蛛感應/g, "每日財經晨報")
    .replace(/戰情室/g, "研究看板");
}

/* Render Briefing Panel */
function renderBriefingPanel() {
  if (!briefingData || !briefingData.title) return;

  document.getElementById("briefing-date").innerText = briefingData.date || "";

  const badgeEl = document.getElementById("sentiment-badge-tag");
  badgeEl.innerText = cleanLegacyText(briefingData.overall_sentiment || "中性觀望");
  badgeEl.className = `sentiment-badge ${briefingData.sentiment_class || "neutral"}`;

  const gaugeFill = document.getElementById("gauge-bar-fill");
  gaugeFill.style.width = `${briefingData.sentiment_gauge || 55}%`;

  const subMetricsEl = document.getElementById("gauge-sub-metrics");
  if (subMetricsEl && briefingData.nlp_stats) {
    const st = briefingData.nlp_stats;
    subMetricsEl.innerHTML = `
      <span style="color:#10b981;">利多新聞: ${st.bull_count} 則</span>
      <span style="color:#ef4444;">利空新聞: ${st.bear_count} 則</span>
      <span style="color:#60a5fa;">情緒指數: ${st.fng_index}/100</span>
    `;
  }

  // Render Calendar
  const calContainer = document.getElementById("macro-calendar-container");
  if (calContainer) {
    const calList = briefingData.macro_calendar || [];
    calContainer.innerHTML = calList.map(c => `
      <div class="macro-cal-item">
        <div class="macro-cal-time">${cleanLegacyText(c.time)}</div>
        <div class="macro-cal-event">${cleanLegacyText(c.event)}</div>
        <div class="macro-cal-focus">觀察焦點：${cleanLegacyText(c.focus)}</div>
      </div>
    `).join("");
  }

  document.getElementById("exec-summary-text").innerText = cleanLegacyText(briefingData.executive_summary || "");

  const themesContainer = document.getElementById("focus-themes-container");
  themesContainer.innerHTML = (briefingData.top_3_focus_themes || []).map(t => {
    const formattedDesc = cleanLegacyText(t.desc || "")
      .replace(/\n/g, "<br>")
      .replace(/【事件】/g, "<strong style='color:#f8fafc;'>📌 【事件】</strong>")
      .replace(/【影響】/g, "<strong style='color:#60a5fa;'>🔗 【影響】</strong>")
      .replace(/【觀察】/g, "<strong style='color:#f59e0b;'>🎯 【觀察】</strong>");
    return `
      <div class="focus-theme-item">
        <div class="focus-theme-title">${cleanLegacyText(t.theme)}</div>
        <div class="focus-theme-desc" style="line-height:1.55;">${formattedDesc}</div>
      </div>
    `;
  }).join("");

  const riskContainer = document.getElementById("risk-warnings-container");
  riskContainer.innerHTML = (briefingData.risk_warnings || []).map(r => `
    <div style="margin-bottom:4px;">${cleanLegacyText(r)}</div>
  `).join("");
}

/* Render Watchlist Tags */
function renderWatchlistTags() {
  const container = document.getElementById("watchlist-tags-container");
  if (!watchlist || watchlist.length === 0) return;

  container.innerHTML = watchlist.map(tag => {
    const isActive = activeWatchlistTag === tag;
    return `
      <span class="tag-pill ${isActive ? 'active' : ''}" onclick="toggleWatchlistTag('${tag}')">
        ${tag}
      </span>
    `;
  }).join("");
}

function toggleWatchlistTag(tag) {
  if (activeWatchlistTag === tag) {
    activeWatchlistTag = "";
  } else {
    activeWatchlistTag = tag;
  }
  renderWatchlistTags();
  renderNewsFeed();
}

/* Render News Feed */
function renderNewsFeed() {
  const container = document.getElementById("news-feed-container");
  const countBadge = document.getElementById("news-count-badge");
  if (countBadge) countBadge.innerText = rawNewsData.length;

  let filtered = rawNewsData.filter(item => {
    if (currentCategory !== "ALL" && item.category !== currentCategory) return false;
    if (currentSentiment !== "ALL" && item.sentiment !== currentSentiment) return false;
    if (currentImpact !== "ALL" && item.impact !== currentImpact) return false;

    if (activeWatchlistTag) {
      const text = `${item.title} ${item.content} ${(item.ai_summary || []).join(" ")}`.toLowerCase();
      if (!text.includes(activeWatchlistTag.toLowerCase())) return false;
    }

    if (searchQuery) {
      const text = `${item.title} ${item.content} ${item.source} ${(item.ai_summary || []).join(" ")}`.toLowerCase();
      if (!text.includes(searchQuery)) return false;
    }

    return true;
  });

  filtered.sort((a, b) => (b.timestamp || 0) - (a.timestamp || 0));

  if (filtered.length === 0) {
    container.innerHTML = `
      <div class="news-card" style="text-align:center; padding:36px; color:var(--text-muted);">
        找不到符合篩選條件的新聞資料
      </div>
    `;
    return;
  }

  container.innerHTML = filtered.map(item => {
    const isLatest = (Date.now() / 1000 - (item.timestamp || 0)) < 86400;
    const latestBadge = isLatest 
      ? `<span style="background:rgba(239, 68, 68, 0.15); color:#f87171; border:1px solid rgba(239, 68, 68, 0.35); padding:2px 6px; border-radius:4px; font-size:11px; font-weight:700; margin-left:8px;">最新</span>` 
      : "";

    const sentimentPill = item.sentiment === "BULLISH" 
      ? `<span class="sentiment-badge bullish">利多</span>`
      : item.sentiment === "BEARISH"
      ? `<span class="sentiment-badge bearish">利空</span>`
      : `<span class="sentiment-badge neutral">中立</span>`;

    const impactPill = item.impact === "HIGH" 
      ? `<span class="pill-impact HIGH">高影響</span>`
      : `<span class="pill-impact">中影響</span>`;

    const bullets = (item.ai_summary || []).map(b => {
      let styled = cleanLegacyText(b)
        .replace("📌 【事件摘要】", "<strong style='color:#f8fafc;'>📌 【事件摘要】</strong>")
        .replace("🔗 【產業影響】", "<strong style='color:#60a5fa;'>🔗 【產業影響】</strong>")
        .replace("🎯 【觀察與對策】", "<strong style='color:#f59e0b;'>🎯 【觀察與對策】</strong>");
      return `<div class="bullet-item" style="margin-bottom:5px; line-height:1.5;">${styled}</div>`;
    }).join("");

    return `
      <article class="news-card">
        <div class="news-meta-row">
          <div class="news-source-time">
            <span style="font-weight:700; color:#38bdf8;">${item.source}</span>
            <span>•</span>
            <span>${item.pubDate}</span>
            ${latestBadge}
          </div>
          <div class="news-tags">
            <span class="pill-cat">${item.category}</span>
            ${impactPill}
            ${sentimentPill}
          </div>
        </div>

        <a href="${item.link}" target="_blank" class="news-title-link">
          ${item.title}
        </a>

        <div class="ai-bullets">
          ${bullets}
        </div>
      </article>
    `;
  }).join("");
}

/* =========================================================
   Personal Trading & Research Notes Hub Functions
   ========================================================= */
function loadLocalJournal() {
  try {
    const saved = localStorage.getItem("spidey_trading_journal");
    if (saved) {
      journalEntries = JSON.parse(saved);
    } else {
      journalEntries = [...DEFAULT_JOURNAL_ENTRIES];
      localStorage.setItem("spidey_trading_journal", JSON.stringify(journalEntries));
    }
  } catch (e) {
    journalEntries = [...DEFAULT_JOURNAL_ENTRIES];
  }
  renderJournalList();
}

function saveJournalEverywhere() {
  localStorage.setItem("spidey_trading_journal", JSON.stringify(journalEntries));
  fetch("/api/journal", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ entries: journalEntries })
  }).catch(() => {});
  renderJournalList();
}

function addJournalEntry() {
  const catSelect = document.getElementById("journal-cat-select");
  const titleInput = document.getElementById("journal-title-input");
  const contentInput = document.getElementById("journal-content-input");

  const title = titleInput.value.trim();
  const content = contentInput.value.trim();
  if (!title || !content) {
    alert("請輸入筆記標題與內容！");
    return;
  }

  const catMap = {
    "TRADING": "交易覆盤",
    "INDUSTRY": "產業研究",
    "MACRO": "總經觀察"
  };

  const newEntry = {
    id: "j_" + Date.now(),
    date: `${getTodayDateString()} ${getCurrentHHMM()}`,
    category: catSelect.value,
    tag: catMap[catSelect.value] || "筆記",
    title: title,
    content: content
  };

  journalEntries.unshift(newEntry);
  titleInput.value = "";
  contentInput.value = "";
  saveJournalEverywhere();
}

function deleteJournalEntry(id) {
  if (confirm("確定要刪除這筆筆記嗎？")) {
    journalEntries = journalEntries.filter(e => e.id !== id);
    saveJournalEverywhere();
  }
}

async function pushJournalEntryToDiscord(id) {
  const entry = journalEntries.find(e => e.id === id);
  if (!entry) return;

  const webhookUrl = (document.getElementById("discord-webhook-input").value || localStorage.getItem("spidey_discord_webhook") || "").trim();
  if (!webhookUrl) {
    openDiscordModal();
    return;
  }

  const payload = {
    username: "每日財經筆記",
    embeds: [
      {
        title: `📓 ${entry.title}`,
        description: entry.content.slice(0, 1800),
        color: 0xF59E0B,
        fields: [
          { name: "分類", value: entry.tag, inline: true },
          { name: "記錄時間", value: entry.date, inline: true }
        ],
        footer: { text: "每日財經資訊與研究看板 • 個人筆記" },
        timestamp: new Date().toISOString()
      }
    ]
  };

  const res = await sendToDiscordDirect(webhookUrl, payload);
  if (res.status === "success") {
    alert("已成功將筆記推送至 Discord 頻道！");
  } else {
    alert("推送失敗：" + res.message);
  }
}

function renderJournalList() {
  const container = document.getElementById("journal-list-container");
  const badge = document.getElementById("journal-count-badge");
  if (badge) badge.innerText = journalEntries.length;
  if (!container) return;

  if (journalEntries.length === 0) {
    container.innerHTML = `<div class="news-card" style="text-align:center; padding:30px; color:var(--text-muted);">目前尚無筆記記錄，請由上方表單新增。</div>`;
    return;
  }

  container.innerHTML = journalEntries.map(item => `
    <div class="journal-card">
      <div class="journal-card-header">
        <div>
          <span class="journal-tag">${item.tag}</span>
          <span style="font-size:12px; color:var(--text-muted); margin-left:8px;">${item.date}</span>
        </div>
        <div style="display:flex; gap:8px;">
          <button class="btn btn-outline" style="padding:3px 8px; font-size:12px;" onclick="pushJournalEntryToDiscord('${item.id}')">
            推播至 Discord
          </button>
          <button class="btn btn-outline" style="padding:3px 8px; font-size:12px; border-color:#f43f5e; color:#fda4af;" onclick="deleteJournalEntry('${item.id}')">
            刪除
          </button>
        </div>
      </div>
      <div class="journal-title">${item.title}</div>
      <div class="journal-body">${item.content}</div>
    </div>
  `).join("");
}

/* Export Modal Logic */
let currentFormat = "markdown";

function openExportModal() {
  document.getElementById("export-modal").classList.add("active");
  fetchExportFormat("markdown");
}

function closeExportModal() {
  document.getElementById("export-modal").classList.remove("active");
}

function switchExportFormat(e, format) {
  document.querySelectorAll("#export-modal .category-tabs .tab-btn").forEach(b => b.classList.remove("active"));
  e.target.classList.add("active");
  currentFormat = format;
  fetchExportFormat(format);
}

async function fetchExportFormat(format) {
  const codeBox = document.getElementById("export-code-content");
  codeBox.innerText = "生成格式中...";
  try {
    const res = await fetch("/api/export", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ format: format })
    }).then(r => r.json());

    if (res.status === "success") {
      codeBox.innerText = cleanLegacyText(res.content);
    }
  } catch (err) {
    codeBox.innerText = "無法生成推播內容";
  }
}

function copyExportContent() {
  const content = document.getElementById("export-code-content").innerText;
  navigator.clipboard.writeText(content).then(() => {
    const copyBtn = document.getElementById("copy-export-btn");
    const origText = copyBtn.innerHTML;
    copyBtn.innerHTML = `✓ 已複製至剪貼簿！`;
    setTimeout(() => {
      copyBtn.innerHTML = origText;
    }, 2000);
  });
}

/* Discord Webhook Modal & Live Preview Functions */
function openDiscordModal() {
  document.getElementById("discord-modal").classList.add("active");
  const msgEl = document.getElementById("discord-status-msg");
  const todayStr = getTodayDateString();
  if (localStorage.getItem("spidey_discord_last_push_date") === todayStr) {
    msgEl.innerText = `✓ 今日 (${todayStr}) 晨報已完成推播`;
    msgEl.style.color = "#10b981";
  } else {
    msgEl.innerText = "";
  }
  loadDiscordConfig();
  renderDiscordPreview();
}

function closeDiscordModal() {
  document.getElementById("discord-modal").classList.remove("active");
}

function renderDiscordPreview() {
  const box = document.getElementById("discord-preview-box");
  if (!box) return;

  const b = briefingData || {};
  const dateStr = b.date || new Date().toLocaleDateString();
  const sentiment = cleanLegacyText(b.overall_sentiment || "中性觀望");
  const gauge = b.sentiment_gauge || 55;
  const execSummary = cleanLegacyText(b.executive_summary || "載入中...");
  const cal = (b.macro_calendar || []).map(c => `  ${c.time}：${c.event}`).join("\n");
  const themes = (b.top_3_focus_themes || []).map(t => `${cleanLegacyText(t.theme)}\n${cleanLegacyText(t.desc)}`).join("\n\n");

  box.innerText =
    `【Discord 卡片預覽】\n` +
    `標題：📰 每日財經晨報 (${dateStr})\n` +
    `市場情緒：${sentiment} (分數: ${gauge}/100)\n\n` +
    `重點速覽：\n${execSummary}\n\n` +
    (cal ? `時段行事曆：\n${cal}\n\n` : "") +
    `焦點整理：\n${themes}`;
}

function getTodayDateString() {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, "0");
  const d = String(now.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

function getCurrentHHMM() {
  const now = new Date();
  const hh = String(now.getHours()).padStart(2, "0");
  const mm = String(now.getMinutes()).padStart(2, "0");
  return `${hh}:${mm}`;
}

async function loadDiscordConfig() {
  const savedLocalUrl = localStorage.getItem("spidey_discord_webhook") || "";
  const savedLocalTime = localStorage.getItem("spidey_discord_time") || "08:30";
  if (savedLocalUrl) {
    document.getElementById("discord-webhook-input").value = savedLocalUrl;
    document.getElementById("discord-time-input").value = savedLocalTime;
  }

  try {
    const t = Date.now();
    const res = await fetch(`/api/discord/config?t=${t}`).then(r => r.json());
    if (res.status === "success" && res.data) {
      if (res.data.webhook_url) {
        document.getElementById("discord-webhook-input").value = res.data.webhook_url;
        localStorage.setItem("spidey_discord_webhook", res.data.webhook_url);
      } else if (savedLocalUrl) {
        fetch("/api/discord/config", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            webhook_url: savedLocalUrl,
            push_time: savedLocalTime,
            enabled: true
          })
        }).catch(() => {});
      }
      if (res.data.last_pushed_date) {
        localStorage.setItem("spidey_discord_last_push_date", res.data.last_pushed_date);
      }
      document.getElementById("discord-time-input").value = res.data.push_time || savedLocalTime;
      document.getElementById("discord-enable-check").checked = res.data.enabled !== false;
    }
  } catch (e) {
    console.error("Failed to load discord config:", e);
  }
}

async function saveDiscordConfig() {
  const webhookUrl = document.getElementById("discord-webhook-input").value.trim();
  const pushTime = document.getElementById("discord-time-input").value.trim() || "08:30";
  const enabled = document.getElementById("discord-enable-check").checked;
  const msgEl = document.getElementById("discord-status-msg");

  const prevTime = localStorage.getItem("spidey_discord_time") || "";
  if (webhookUrl) {
    localStorage.setItem("spidey_discord_webhook", webhookUrl);
    localStorage.setItem("spidey_discord_time", pushTime);
  }

  if (pushTime !== prevTime && pushTime > getCurrentHHMM()) {
    localStorage.removeItem("spidey_discord_last_push_date");
  }

  msgEl.innerText = "正在儲存設定...";
  msgEl.style.color = "var(--text-muted)";

  try {
    const res = await fetch("/api/discord/config", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        webhook_url: webhookUrl,
        push_time: pushTime,
        enabled: enabled
      })
    }).then(r => r.json());

    if (res.status === "success") {
      msgEl.innerText = "✓ Discord 設定已成功儲存！";
      msgEl.style.color = "#10b981";
    } else {
      msgEl.innerText = "✓ 已儲存於本地設定！";
      msgEl.style.color = "#10b981";
    }
  } catch (e) {
    msgEl.innerText = "✓ 已成功儲存於瀏覽器設定！";
    msgEl.style.color = "#10b981";
  }

  checkBrowserAutoDiscordPush();
}

async function sendToDiscordDirect(webhookUrl, payload) {
  if (!webhookUrl || (!webhookUrl.includes("discord.com/api/webhooks") && !webhookUrl.includes("discordapp.com/api/webhooks"))) {
    return { status: "error", message: "Webhook 網址格式無效，必須包含 discord.com/api/webhooks" };
  }
  if (webhookUrl.length < 80) {
    return { 
      status: "error", 
      message: "Webhook 網址未複製完整！長度不足（正常約 120 字元）。請在 Discord 設定中點擊【複製 Webhook 網址】紫色按鈕，不要手動用滑鼠反白框選。" 
    };
  }
  try {
    const resp = await fetch(webhookUrl, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    if (resp.status === 200 || resp.status === 204) {
      return { status: "success" };
    }
    const errData = await resp.json().catch(() => ({}));
    const msg = errData.message || (resp.status === 401 ? "401 Unauthorized: Webhook 權杖不正確或失效，請在 Discord 點擊「複製 Webhook 網址」重新貼上" : `HTTP ${resp.status}`);
    return { status: "error", message: msg };
  } catch (err) {
    return { status: "error", message: err.message || "瀏覽器連線至 Discord 失敗" };
  }
}

async function testDiscordConnection() {
  const webhookUrl = document.getElementById("discord-webhook-input").value.trim();
  const msgEl = document.getElementById("discord-status-msg");
  const testBtn = document.getElementById("btn-discord-test");

  if (!webhookUrl) {
    msgEl.innerText = "請先貼上 Discord Webhook 網址！";
    msgEl.style.color = "#ef4444";
    return;
  }

  testBtn.disabled = true;
  msgEl.innerText = "正在發送連線測試至 Discord...";
  msgEl.style.color = "#60a5fa";

  const testPayload = {
    username: "每日財經晨報",
    embeds: [
      {
        title: "🎉 Discord 晨報連線測試成功！",
        description: "您的 Discord Webhook 已成功綁定【每日財經晨報】。\n每日預定時間將自動推送市場晨報與重點整理至此頻道。",
        color: 0x00D2FF,
        fields: [
          { name: "狀態", value: "連線正常", inline: true },
          { name: "測試時間", value: new Date().toLocaleString(), inline: true }
        ],
        footer: { text: "每日財經資訊與研究看板 • 自動推播" }
      }
    ]
  };

  let res = await sendToDiscordDirect(webhookUrl, testPayload);

  if (res.status !== "success") {
    try {
      const resp = await fetch("/api/discord/test", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ webhook_url: webhookUrl })
      });
      const contentType = resp.headers.get("content-type") || "";
      if (contentType.includes("application/json")) {
        const bRes = await resp.json();
        if (bRes.status === "success") res = bRes;
        else if (res.message && res.message.includes("連線至 Discord 失敗")) res = bRes;
      }
    } catch (e) {
      console.warn("Backend test fallback failed:", e);
    }
  }

  const pushTimeVal = document.getElementById("discord-time-input").value.trim() || "08:30";
  localStorage.setItem("spidey_discord_webhook", webhookUrl);
  localStorage.setItem("spidey_discord_time", pushTimeVal);

  fetch("/api/discord/config", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      webhook_url: webhookUrl,
      push_time: pushTimeVal,
      enabled: document.getElementById("discord-enable-check").checked
    })
  }).catch(() => {});

  testBtn.disabled = false;

  if (res.status === "success") {
    msgEl.innerText = "✓ 連線成功！請前往您的 Discord 頻道查看測試訊息。";
    msgEl.style.color = "#10b981";
  } else {
    msgEl.innerText = `✕ 測試失敗: ${res.message}`;
    msgEl.style.color = "#ef4444";
  }
}

async function pushDiscordBriefingNow(isAuto = false) {
  const webhookUrl = (document.getElementById("discord-webhook-input").value || localStorage.getItem("spidey_discord_webhook") || "").trim();
  const msgEl = document.getElementById("discord-status-msg");
  const pushBtn = document.getElementById("btn-discord-push-now");

  if (!webhookUrl) {
    if (!isAuto && msgEl) {
      msgEl.innerText = "請先貼上 Discord Webhook 網址！";
      msgEl.style.color = "#ef4444";
    }
    return;
  }

  localStorage.setItem("spidey_discord_webhook", webhookUrl);

  if (!isAuto && pushBtn && msgEl) {
    pushBtn.disabled = true;
    msgEl.innerText = "正在推送今日晨報至 Discord...";
    msgEl.style.color = "#60a5fa";
  }

  const b = briefingData || {};
  const sentiment = cleanLegacyText(b.overall_sentiment || "中性觀望");
  const gauge = b.sentiment_gauge || 55;
  const execSummary = cleanLegacyText(b.executive_summary || "今日市場焦點整理中...");
  const dateStr = b.date || new Date().toLocaleDateString();

  let color = 0x00D2FF;
  if (sentiment.includes("多") || sentiment.includes("Bullish")) color = 0x10B981;
  else if (sentiment.includes("空") || sentiment.includes("Risk-Off")) color = 0xEF4444;

  const fields = [
    {
      name: "📊 市場情緒指標",
      value: `**${sentiment}** (綜合分數: \`${gauge}/100\`)`,
      inline: false
    },
    {
      name: "📝 重點速覽與跨資產動態",
      value: execSummary.slice(0, 1000),
      inline: false
    }
  ];

  const cal = b.macro_calendar || [];
  if (cal.length > 0) {
    const calTxt = cal.map(c => `⏰ **${cleanLegacyText(c.time)}**：${cleanLegacyText(c.event)}\n↳ *觀察：${cleanLegacyText(c.focus)}*`).join("\n");
    fields.push({
      name: "📅 今日重點時段與行事曆",
      value: calTxt.slice(0, 1020),
      inline: false
    });
  }

  const themes = b.top_3_focus_themes || [];
  if (themes.length > 0) {
    const themeTexts = themes.map(t => `**${cleanLegacyText(t.theme)}**\n${cleanLegacyText(t.desc)}`).join("\n\n");
    fields.push({
      name: "🔍 焦點議題整理",
      value: themeTexts.slice(0, 1020),
      inline: false
    });
  }

  const risks = b.risk_warnings || [];
  if (risks.length > 0) {
    fields.push({
      name: "⚠️ 風險提示",
      value: cleanLegacyText(risks.join("\n")).slice(0, 1020),
      inline: false
    });
  }

  const briefingPayload = {
    username: "每日財經晨報",
    embeds: [
      {
        title: `📰 每日財經晨報 (${dateStr})`,
        color: color,
        fields: fields,
        footer: { text: isAuto ? "每日財經資訊與研究看板 • 定時推播" : "每日財經資訊與研究看板 • 即時推播" },
        timestamp: new Date().toISOString()
      }
    ]
  };

  let res = await sendToDiscordDirect(webhookUrl, briefingPayload);

  if (res.status !== "success") {
    try {
      const resp = await fetch("/api/discord/push_now", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ webhook_url: webhookUrl })
      });
      const contentType = resp.headers.get("content-type") || "";
      if (contentType.includes("application/json")) {
        const bRes = await resp.json();
        if (bRes.status === "success") res = bRes;
        else if (res.message && res.message.includes("連線至 Discord 失敗")) res = bRes;
      }
    } catch (e) {
      console.warn("Backend push fallback failed:", e);
    }
  }

  if (!isAuto && pushBtn) {
    pushBtn.disabled = false;
  }

  if (res.status === "success") {
    const todayStr = getTodayDateString();
    localStorage.setItem("spidey_discord_last_push_date", todayStr);
    fetch("/api/discord/config", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        webhook_url: webhookUrl,
        push_time: document.getElementById("discord-time-input").value.trim() || localStorage.getItem("spidey_discord_time") || "08:30",
        enabled: document.getElementById("discord-enable-check").checked,
        last_pushed_date: todayStr
      })
    }).catch(() => {});

    if (!isAuto && msgEl) {
      msgEl.innerText = "✓ 今日晨報已成功發送至您的 Discord 頻道！";
      msgEl.style.color = "#10b981";
    }
  } else if (!isAuto && msgEl) {
    msgEl.innerText = `✕ 推送失敗: ${res.message}`;
    msgEl.style.color = "#ef4444";
  }
}

async function checkBrowserAutoDiscordPush() {
  const enabledEl = document.getElementById("discord-enable-check");
  if (enabledEl && !enabledEl.checked) return;

  const webhookUrl = (document.getElementById("discord-webhook-input").value || localStorage.getItem("spidey_discord_webhook") || "").trim();
  if (!webhookUrl) return;

  const pushTime = (document.getElementById("discord-time-input").value || localStorage.getItem("spidey_discord_time") || "08:30").trim();
  const todayStr = getTodayDateString();
  const lastPushDate = localStorage.getItem("spidey_discord_last_push_date") || "";
  const nowHHMM = getCurrentHHMM();

  if (lastPushDate !== todayStr && nowHHMM >= pushTime && briefingData && briefingData.executive_summary) {
    localStorage.setItem("spidey_discord_last_push_date", todayStr);
    await pushDiscordBriefingNow(true);
  }
}
