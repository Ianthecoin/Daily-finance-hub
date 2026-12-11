import re
import datetime
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ai_analyzer")

KEYWORDS = {
    "CRYPTO": ["SEC", "Gensler", "CFTC", "律動", "BlockBeats", "theblockbeats", "CoinDesk", "Cointelegraph", "Decrypt", "比特幣", "BTC", "乙太幣", "以太坊", "ETH", "加密貨幣", "加密資產", "ETF", "區塊鏈", "Binance", "Coinbase", "Solana", "SOL", "監管", "訴訟", "Kalshi", "穩定幣", "USDT", "USDC", "DeFi", "質押", "清算", "爆倉"],
    "SEMICON": ["台積電", "CoWoS", "先進封裝", "半導體", "晶片", "聯發科", "2330", "2454", "3奈米", "2奈米", "代工", "ASM", "ASML", "日月光", "鴻海", "2317", "台達電", "2308", "光寶科", "BBU", "散熱", "奇鋐", "雙鴻", "CPO", "矽光子", "BigGo", "BigGo財經"],
    "US_TECH": ["輝達", "NVIDIA", "NVDA", "蘋果", "Apple", "AAPL", "黃仁勳", "Microsoft", "微軟", "特斯拉", "Tesla", "超微", "AMD", "Google", "Amazon", "CSP", "GB200", "Blackwell", "AI伺服器", "甲骨文", "博通", "AVGO"],
    "MACRO": ["Fed", "聯準會", "降息", "升息", "通膨", "CPI", "PPI", "非農", "失業率", "鮑爾", "Powell", "殖利率", "美債", "經濟", "GDP", "VIX", "恐慌指數", "PCE", "FOMC", "關稅"],
    "FOREX": ["台幣", "新台幣", "外資", "三大法人", "投信", "匯率", "美元指數", "DXY", "央行", "買超", "賣超", "匯市", "日圓"],
    "COMMODITY": ["黃金", "Gold", "原油", "Crude", "WTI", "布蘭特", "貴金屬", "銅價", "天然氣", "能源"]
}

BULLISH_WORDS = ["大漲", "勁揚", "飆升", "買超", "新高", "爆滿", "滿載", "擴大", "升溫", "看好", "上修", "放量", "熱絡", "強勁", "追加", "優於預期", "成長", "利多", "突破", "淨流入", "大增", "強勢", "上揚", "獲利", "創高", "擴產", "加碼", "看旺", "gain", "soar", "surge", "approval", "bull", "rally", "record", "inflow", "beat"]
BEARISH_WORDS = ["大跌", "重挫", "賣超", "新低", "放緩", "下修", "衰退", "利空", "跌破", "流出", "大減", "弱勢", "重創", "下滑", "虧損", "警訊", "砍單", "通膨升溫", "清算", "爆倉", "drop", "plunge", "sued", "crackdown", "bear", "outflow", "miss", "crash", "hack"]
HIGH_IMPACT_WORDS = ["SEC", "CFTC", "Fed", "聯準會", "CPI", "非農", "降息", "台積電", "輝達", "黃仁勳", "GB200", "CoWoS", "BBU", "歷史新高", "外資", "暴漲", "重挫", "ETF", "工商時報", "經濟日報", "WSJ", "CoinDesk", "Cointelegraph", "律動", "BlockBeats", "BigGo"]


def translate_english_crypto_title(title):
    if not title:
        return ""
    if sum(1 for c in title if ord(c) < 128) > len(title) * 0.65:
        lower_t = title.lower()
        context = "【加密市場外電】"
        if "sec" in lower_t or "cftc" in lower_t or "regulation" in lower_t or "lawsuit" in lower_t:
            context = "【監管法規】"
        elif "etf" in lower_t or "blackrock" in lower_t or "inflow" in lower_t or "fidelity" in lower_t:
            context = "【ETF 資金流向】"
        elif "bitcoin" in lower_t or "btc" in lower_t:
            context = "【比特幣動態】"
        elif "ethereum" in lower_t or "eth" in lower_t or "solana" in lower_t or "sol" in lower_t:
            context = "【主流公鏈】"
        elif "fed" in lower_t or "rate" in lower_t or "cpi" in lower_t or "macro" in lower_t:
            context = "【總經動態】"

        replacements = [
            ("bitcoin", "比特幣"), ("btc", "BTC"), ("ethereum", "以太坊"), ("eth", "ETH"),
            ("solana", "Solana"), ("sec", "美 SEC"), ("cftc", "CFTC"), ("etf", "現貨 ETF"),
            ("surges", "突破上漲"), ("drops", "回落測試"), ("falls", "短線回調"),
            ("rallies", "放量上漲"), ("inflows", "資金淨流入"), ("outflows", "資金淨流出"),
            ("approval", "核准進展"), ("liquidations", "合約清算")
        ]
        zh_hint = []
        for eng, zh in replacements:
            if eng in lower_t and zh not in zh_hint:
                zh_hint.append(zh)
        hint_str = " • ".join(zh_hint[:3]) + "：" if zh_hint else ""
        return f"{context} {hint_str}{title}"
    return title


def _generate_3tier_analysis(title, content, category, sentiment):
    """
    清晰三段式重點整理：
    1. 📌 事件摘要 (What)
    2. 🔗 產業與市場影響 (So What)
    3. 🎯 觀察與對策 (Action)
    """
    combined = f"{title} {content}".lower()
    clean_content = re.sub(r"\s+", " ", content).strip()
    fact_snippet = clean_content[:85] + ("..." if len(clean_content) > 85 else "") if len(clean_content) > 20 else title[:85]
    tier1 = f"📌 【事件摘要】{fact_snippet}"

    if any(k in combined for k in ["cowos", "先進封裝", "台積電", "2330", "3奈米", "2奈米", "代工", "日月光"]):
        tier2 = "🔗 【產業影響】先進製程與 CoWoS 產能吃緊，連帶拉動晶圓代工毛利、封測委外（日月光）與檢測/設備供應鏈訂單能見度。"
        tier3 = "🎯 【觀察與對策】追蹤台積電 ADR 溢價率是否維持高檔，以及外資與三大法人買賣超連續性；留意美股費半指數與關鍵均線支撐。"
    elif any(k in combined for k in ["gb200", "blackwell", "輝達", "nvidia", "nvda", "黃仁勳", "ai伺服器", "csp", "bbu", "散熱", "光寶科", "台達電", "鴻海", "2317"]):
        tier2 = "🔗 【產業影響】北美雲端大廠 (CSP) 資本支出維持擴張，伺服器出貨帶動高瓦數電源、BBU 備援模組（台達電、光寶科）與散熱零組件需求。"
        tier3 = "🎯 【觀察與對策】比對相關供應鏈月營收年增率 (YoY) 與投信法人持股變化；盤中避開急拉追高，留意拉回支撐位時的承接力道。"
    elif any(k in combined for k in ["fed", "聯準會", "降息", "升息", "cpi", "ppi", "非農", "失業率", "pce", "鮑爾", "powell", "殖利率", "美債"]):
        tier2 = "🔗 【產業影響】總經通膨與就業數據影響降息路徑預期，直接帶動 10 年期美債殖利率 (^TNX) 與美元指數 (DXY)，影響科技股估值與市場流動性。"
        tier3 = "🎯 【觀察與對策】重大數據公布前後市場波動往往放大，建議待價格結構明朗再行評估，嚴格控制部位曝險。"
    elif any(k in combined for k in ["sec", "cftc", "gensler", "etf", "blackrock", "貝萊德", "監管", "合規", "訴訟"]):
        tier2 = "🔗 【產業影響】監管政策透明化與現貨 ETF 淨流入有助降低機構進場門檻，引導中長期資金配置主流幣種與相關生態。"
        tier3 = "🎯 【觀察與對策】持續追蹤美股盤中現貨 ETF 資金流向與合約資金費率，若費率平穩且現貨放量，屬相對健康之趨勢訊號。"
    elif category == "CRYPTO" or any(k in combined for k in ["btc", "比特幣", "eth", "以太坊", "solana", "sol", "清算", "爆倉", "加密", "區塊鏈", "blockbeats"]):
        if sentiment == "BEARISH":
            tier2 = "🔗 【產業影響】短線槓桿清洗引發合約清算，未平倉量 (OI) 與資金費率迅速降溫，有助浮額沉澱並回歸現貨支撐。"
            tier3 = "🎯 【觀察與對策】留意下方關鍵整數支撐與前期低點測試後的止跌信號，不宜盲目左側摸底，等待放量反彈確認。"
        else:
            tier2 = "🔗 【產業影響】主流幣種價格走強吸引場外資金回流，帶動主流公鏈生態與去中心化協議交易量擴大。"
            tier3 = "🎯 【觀察與對策】檢視當前永續合約資金費率是否過熱（基準 0.01%）；若費率溫和，可沿關鍵支撐與回調區間順勢分批布局。"
    elif category == "FOREX" or any(k in combined for k in ["外資", "台幣", "三大法人", "投信", "買超", "賣超"]):
        tier2 = "🔗 【產業影響】新台幣匯率與外資期現貨籌碼聯動，直接影響台股權值股（台積電、聯發科、鴻海）表現與大盤位階。"
        tier3 = "🎯 【觀察與對策】觀察外資在台指期未平倉淨部位與匯率升貶走向；若呈現股匯同步走強，有利權值股維持多方格局。"
    else:
        tier2 = f"🔗 【產業影響】此消息影響 {category} 板塊市場預期與資金輪動節奏，需留意後續跨市場資金偏好。"
        tier3 = "🎯 【觀察與對策】建議搭配大盤指標（美債殖利率、恐慌指數 VIX）確認整體市場風險偏好後再行決策。"

    return [tier1, tier2, tier3]


def analyze_single_news(item):
    text = f"{item.get('title', '')} {item.get('content', '')}"
    
    # 1. Classification
    cat_scores = {cat: 0 for cat in KEYWORDS}
    raw_cat = item.get("raw_category")
    if raw_cat in cat_scores:
        cat_scores[raw_cat] += 3

    for cat, kw_list in KEYWORDS.items():
        for kw in kw_list:
            if kw.lower() in text.lower():
                cat_scores[cat] += 1
                
    best_cat = max(cat_scores, key=cat_scores.get)
    if cat_scores[best_cat] == 0:
        best_cat = item.get("raw_category", "MACRO")
        
    # 2. Sentiment Analysis
    bull_count = sum(1 for w in BULLISH_WORDS if w.lower() in text.lower())
    bear_count = sum(1 for w in BEARISH_WORDS if w.lower() in text.lower())
    
    if bull_count > bear_count:
        sentiment = "BULLISH"
        score = min(0.90, 0.35 + (bull_count - bear_count) * 0.15)
    elif bear_count > bull_count:
        sentiment = "BEARISH"
        score = max(-0.90, -0.35 - (bear_count - bull_count) * 0.15)
    else:
        sentiment = "NEUTRAL"
        score = 0.05

    # 3. Impact Rating
    impact_count = sum(1 for w in HIGH_IMPACT_WORDS if w.lower() in text.lower())
    if impact_count >= 2 or any(k in text for k in ["SEC", "Fed", "聯準會", "CPI", "台積電", "輝達"]):
        impact = "HIGH"
    elif impact_count == 1:
        impact = "MEDIUM"
    else:
        impact = "LOW"
        
    # 4. Generate Structured 3-Tier Analysis
    raw_title = item.get("title", "")
    display_title = translate_english_crypto_title(raw_title)
    content = item.get("content", "")
    
    ai_summary = _generate_3tier_analysis(display_title, content, best_cat, sentiment)

    return {
        **item,
        "title": display_title,
        "raw_title": raw_title,
        "category": best_cat,
        "sentiment": sentiment,
        "sentiment_score": round(score, 2),
        "impact": impact,
        "ai_summary": ai_summary
    }


def analyze_news_list(news_items):
    logger.info("Analyzing news items with structured logic...")
    analyzed = [analyze_single_news(item) for item in news_items]
    impact_order = {"HIGH": 3, "MEDIUM": 2, "LOW": 1}
    analyzed.sort(key=lambda x: (x.get("timestamp", 0), impact_order.get(x.get("impact"), 1)), reverse=True)
    return analyzed


def generate_executive_briefing(analyzed_news, market_data, quant_data=None):
    logger.info("Synthesizing Executive Morning Briefing...")
    
    bull_news = sum(1 for n in analyzed_news if n.get("sentiment") == "BULLISH")
    bear_news = sum(1 for n in analyzed_news if n.get("sentiment") == "BEARISH")
    total_polar = max(1, bull_news + bear_news)
    nlp_ratio_score = int((bull_news / total_polar) * 100)

    up_markets = sum(1 for m in (market_data or []) if m.get("change", 0) >= 0)
    total_markets = max(1, len(market_data or []))
    market_breadth_score = int((up_markets / total_markets) * 100)

    fng_val = 65
    if quant_data and "fear_greed" in quant_data:
        fng_val = int(quant_data["fear_greed"].get("value", 65))

    gauge_val = int(nlp_ratio_score * 0.45 + market_breadth_score * 0.30 + fng_val * 0.25)
    gauge_val = max(15, min(92, gauge_val))
    
    if gauge_val >= 68:
        overall_sentiment = f"樂觀偏多 (多空比 {bull_news}:{bear_news})"
        sentiment_class = "bullish"
    elif gauge_val >= 52:
        overall_sentiment = f"溫和偏多 (多空比 {bull_news}:{bear_news})"
        sentiment_class = "bullish"
    elif gauge_val >= 42:
        overall_sentiment = f"中性觀望 (多空比 {bull_news}:{bear_news})"
        sentiment_class = "neutral"
    else:
        overall_sentiment = f"謹慎避險 (多空比 {bull_news}:{bear_news})"
        sentiment_class = "bearish"
        
    tw_tz = datetime.timezone(datetime.timedelta(hours=8))
    now_tw = datetime.datetime.now(tw_tz)
    date_str = now_tw.strftime("%Y 年 %m 月 %d 日")
    
    m_dict = {m.get("symbol"): m for m in (market_data or [])}
    btc_m = m_dict.get("BTC-USD") or m_dict.get("BTC") or {}
    eth_m = m_dict.get("ETH-USD") or {}
    tsmc_m = m_dict.get("2330.TW") or {}
    nvda_m = m_dict.get("NVDA") or {}
    us10y_m = m_dict.get("^TNX") or {}
    vix_m = m_dict.get("^VIX") or {}

    def fmt_m(m_item, prefix="", suffix=""):
        if not m_item or "price" not in m_item:
            return "即時連線中"
        p = m_item["price"]
        c = m_item.get("change_pct", 0.0)
        sign = "+" if c >= 0 else ""
        p_txt = f"{p:,.0f}" if p >= 1000 else f"{p:,.2f}"
        return f"{prefix}{p_txt}{suffix} ({sign}{c:.2f}%)"

    btc_info = f"BTC {fmt_m(btc_m, '$')}"
    eth_info = f"ETH {fmt_m(eth_m, '$')}"
    tsmc_info = f"台積電 {fmt_m(tsmc_m, '', '元')}"
    nvda_info = f"輝達 {fmt_m(nvda_m, '$')}"
    us10y_info = f"10Y美債 {us10y_m.get('price', 4.32):.2f}%"
    
    top_news = analyzed_news[:3] if analyzed_news else []
    headline_summaries = []
    for n in top_news:
        t = n.get("raw_title") or n.get("title") or ""
        t_clean = re.sub(r"^[【\[].*?[】\]]\s*", "", t).strip()
        if t_clean:
            headline_summaries.append(t_clean[:38])
            
    summary_connector = "；".join(headline_summaries[:2]) if headline_summaries else "市場重點事件與資金動態"
    adr_prem = quant_data.get("tsmc_adr", {}).get("premium_pct", 18.5) if quant_data else 18.5
    btc_fr = quant_data.get("funding_rates", {}).get("btc_rate_pct", 0.0100) if quant_data else 0.0100

    exec_summary = (
        f"【重點整理】今日市場焦點：「{summary_connector}」。\n"
        f"📊 即時行情聯動：{btc_info}、{eth_info}｜{tsmc_info}（ADR 溢價 {adr_prem:+.1f}%）、{nvda_info}｜{us10y_info}。\n"
        f"💡 市場觀察總結：BTC 永續合約資金費率為 {btc_fr:+.4f}%，情緒指數 {fng_val}/100；"
        f"短線留意關鍵價位與流動性區間，台股聚焦先進封裝與 AI 伺服器供應鏈營收動能。"
    )
    
    crypto_news = next((n for n in analyzed_news if n.get("category") == "CRYPTO"), None)
    tech_news = next((n for n in analyzed_news if n.get("category") in ("SEMICON", "US_TECH")), None)
    macro_news = next((n for n in analyzed_news if n.get("category") in ("MACRO", "FOREX")), None)

    c_what = crypto_news.get("title") if crypto_news else "比特幣與主流資產維持區間整理，現貨 ETF 資金流向主導情緒"
    t_what = tech_news.get("title") if tech_news else "AI 算力建設與台積電先進封裝需求明確，牽動科技權值股走勢"
    m_what = macro_news.get("title") if macro_news else "市場關注聯準會 (Fed) 政策談話與通膨數據，美債殖利率左右流動性"

    top_3_focus_themes = [
        {
            "theme": "1. 🪙 加密資產與衍生品資金動向",
            "desc": (
                f"• 【事件】{c_what[:75]}\n"
                f"• 【影響】現貨報價 {btc_info}、{eth_info}，資金費率 {btc_fr:+.4f}%，反映合約槓桿結構健康度。\n"
                f"• 【觀察】留意美股開盤前後波動與合約費率變化，等待關鍵支撐確立後再行操作。"
            )
        },
        {
            "theme": "2. 💻 AI 供應鏈與半導體權值股",
            "desc": (
                f"• 【事件】{t_what[:75]}\n"
                f"• 【影響】{nvda_info}、{tsmc_info}（ADR 溢價率 {adr_prem:+.1f}%），算力需求傳導至先進封裝、電源與散熱模組。\n"
                f"• 【觀察】觀察三大法人買賣超連續性，搭配 ADR 溢價與月營收年增率篩選具基本面支撐之標的。"
            )
        },
        {
            "theme": "3. 🏛️ 總經利率與市場流動性",
            "desc": (
                f"• 【事件】{m_what[:75]}\n"
                f"• 【影響】{us10y_info}、VIX 恐慌指數 {vix_m.get('price', 15.2):.1f}，直接牽動各類資產折現率與風險承受度。\n"
                f"• 【觀察】若殖利率回落有利成長股與風險資產表現；若突破區間高點則宜提高避險意識。"
            )
        }
    ]

    weekday = now_tw.weekday()
    weekday_catalysts = {
        0: "週一美股開盤機構部位重新定價、上週加密現貨 ETF 淨流入統計",
        1: "週二美股科技股法說與公債標售、亞洲盤外資籌碼動向",
        2: "週三晚間美國總經數據窗口、台指期週結算觀察",
        3: "週四晚間美國初領失業金人數、聯準會官員公開談話",
        4: "週五晚間美國非農/PCE/消費者信心數據、週末前市場部位調整",
        5: "週末市場流動性偏低，留意合約插針與極端流動性波動",
        6: "週日晚間 CME 比特幣期貨與美股期指開盤方向"
    }

    macro_calendar = [
        {
            "time": "09:00 - 13:30 (台股盤)",
            "event": f"台股開盤與外資籌碼觀察（台積電 ADR 溢價 {adr_prem:+.1f}% 傳導）",
            "focus": "留意台積電開盤缺口、權值股成交量與外資期現貨淨部位變化"
        },
        {
            "time": "16:00 & 00:00 (衍生品結算)",
            "event": f"永續合約資金費率結算（BTC 費率目前 {btc_fr:+.4f}%）",
            "focus": "觀察結算前後未平倉合約 (OI) 異動與資金費率是否過熱"
        },
        {
            "time": "21:30 - 23:00 (美股盤)",
            "event": weekday_catalysts.get(weekday, "美股開盤與美國總經數據窗口"),
            "focus": "美股開盤波動帶動全球資產連動，留意數據發布後之方向確認"
        }
    ]

    briefing = {
        "title": f"每日財經晨報 ({date_str})",
        "date": date_str,
        "overall_sentiment": overall_sentiment,
        "sentiment_class": sentiment_class,
        "sentiment_gauge": gauge_val,
        "nlp_stats": {
            "bull_count": bull_news,
            "bear_count": bear_news,
            "neutral_count": max(0, len(analyzed_news) - bull_news - bear_news),
            "fng_index": fng_val
        },
        "executive_summary": exec_summary,
        "macro_calendar": macro_calendar,
        "top_3_focus_themes": top_3_focus_themes,
        "key_takeaways": [
            f"【市場情緒】恐懼貪婪指數 {fng_val}/100，BTC 資金費率 {btc_fr:+.4f}%，整體結構尚屬平穩。",
            f"【半導體鏈】台積電 ADR 溢價率 {adr_prem:+.1f}%，持續關注先進封裝與 AI 電源/散熱供應鏈營收。",
            f"【總經風向】10Y 美債殖利率報 {us10y_m.get('price', 4.32):.2f}%，留意關鍵數據發布前後之資金流向。"
        ],
        "risk_warnings": [
            f"⚠️ 風險提示：今日留意美股開盤前後波動與 {us10y_info} 變化，重大數據發布前宜謹慎控制曝險。",
            "⚠️ 操作紀律：進場前確認價格結構與關鍵支撐阻力，切勿追高殺低，嚴格執行個人停損原則。"
        ]
    }
    
    return briefing
