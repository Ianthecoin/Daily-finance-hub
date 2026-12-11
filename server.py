import http.server
import socketserver
import json
import os
import urllib.parse
import threading
import time
import datetime
import logging

try:
    from market_fetcher import fetch_all_market_data, fetch_quant_derivatives_data
except ImportError:
    try:
        from services.market_fetcher import fetch_all_market_data, fetch_quant_derivatives_data
    except ImportError:
        from services.market_fetcher import fetch_all_market_data
        def fetch_quant_derivatives_data(market_data=None):
            return {}

try:
    from rss_fetcher import fetch_all_rss_news
except ImportError:
    from services.rss_fetcher import fetch_all_rss_news

try:
    from ai_analyzer import analyze_news_list, generate_executive_briefing
except ImportError:
    from services.ai_analyzer import analyze_news_list, generate_executive_briefing

try:
    from line_notifier import send_line_message
except ImportError:
    try:
        from services.line_notifier import send_line_message
    except ImportError:
        def send_line_message(*args, **kwargs):
            return False, "LINE Notifier unavailable"

try:
    from discord_notifier import send_discord_test, send_discord_briefing
except ImportError:
    try:
        from services.discord_notifier import send_discord_test, send_discord_briefing
    except ImportError:
        import requests as _req
        def send_discord_test(webhook_url):
            if not webhook_url or "api/webhooks" not in webhook_url:
                return False, "Webhook 網址格式錯誤"
            payload = {
                "username": "每日財經晨報",
                "embeds": [{
                    "title": "✅ Discord 晨報推播連線成功！",
                    "description": "恭喜！您的 Discord Webhook 已成功綁定【每日財經資訊與研究看板】。",
                    "color": 0x2563eb
                }]
            }
            try:
                r = _req.post(webhook_url.strip(), json=payload, timeout=10)
                return (True, "測試成功") if r.status_code in (200, 204) else (False, f"HTTP {r.status_code}")
            except Exception as e:
                return False, str(e)

        def send_discord_briefing(webhook_url, briefing, market_data=None):
            if not webhook_url or "api/webhooks" not in webhook_url:
                return False, "Webhook 網址無效"
            payload = {
                "username": "每日財經晨報",
                "embeds": [{
                    "title": briefing.get("title", "每日財經晨報"),
                    "description": briefing.get("executive_summary", ""),
                    "color": 0x2563eb
                }]
            }
            try:
                r = _req.post(webhook_url.strip(), json=payload, timeout=12)
                return (True, "推播成功") if r.status_code in (200, 204) else (False, f"HTTP {r.status_code}")
            except Exception as e:
                return False, str(e)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("server")

PORT = int(os.environ.get("PORT", 8080))
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
DATA_DIR = os.path.join(BASE_DIR, "data")
CONFIG_FILE = os.path.join(DATA_DIR, "config.json")

os.makedirs(DATA_DIR, exist_ok=True)

DEFAULT_JOURNAL = [
    {
        "id": "j_1",
        "date": "2026-11-10",
        "category": "TRADING",
        "tag": "交易覆盤",
        "title": "BTC / ETH 紐約盤關鍵支撐與回調進場觀察",
        "content": "【盤勢結構】美股開盤後市場震盪加劇，短線跌破亞歐盤低點引發部分合約停損後迅速拉回，15 分鐘線出現長下影線止跌訊號。\n【進出場依據】於 Fibonacci 0.618 支撐區間介入多單，停損設於前低下方，盈虧比抓 1:3。\n【操作檢討】永續合約資金費率維持在 0.01% 正常區間，未見過度槓桿；後續嚴格遵守右側訊號確認後再行建倉。"
    },
    {
        "id": "j_2",
        "date": "2026-11-10",
        "category": "INDUSTRY",
        "tag": "產業研究",
        "title": "AI 伺服器與半導體供應鏈：CoWoS 與電源/散熱模組訂單追蹤",
        "content": "【產業影響】北美雲端大廠 (CSP) 資本支出維持雙位數成長，台積電 CoWoS 產能吃緊持續推升封測與設備委外需求；GB200 高瓦數機櫃標配 BBU 備援電池，帶動台達電 (2308)、光寶科 (2301) 產品單價與獲利表現。\n【數據驗證】後續追蹤台積電 ADR 溢價率是否持續維持高檔，以及供應鏈月營收 YoY 成長斜率。"
    }
]

# In-memory store
DATA_CACHE = {
    "market": [],
    "quant": {},
    "news": [],
    "briefing": {},
    "watchlist": ["台積電", "CoWoS", "BBU", "輝達", "Fed 降息", "ETF", "VIX"],
    "journal": list(DEFAULT_JOURNAL),
    "discord_config": {
        "webhook_url": os.environ.get("DISCORD_WEBHOOK_URL", ""),
        "enabled": True,
        "push_time": "08:30",
        "last_pushed_date": ""
    },
    "line_config": {
        "token": os.environ.get("LINE_CHANNEL_ACCESS_TOKEN", ""),
        "user_id": os.environ.get("LINE_USER_ID", ""),
        "enabled": True,
        "push_time": "08:30",
        "last_pushed_date": ""
    },
    "last_updated": ""
}

def load_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
                if "discord_config" in saved:
                    DATA_CACHE["discord_config"].update(saved["discord_config"])
                if "line_config" in saved:
                    DATA_CACHE["line_config"].update(saved["line_config"])
                if "watchlist" in saved:
                    DATA_CACHE["watchlist"] = saved["watchlist"]
                if "journal" in saved and isinstance(saved["journal"], list) and len(saved["journal"]) > 0:
                    DATA_CACHE["journal"] = saved["journal"]
        except Exception as e:
            logger.warning(f"Failed to load config file: {e}")

def save_config():
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump({
                "discord_config": DATA_CACHE["discord_config"],
                "line_config": DATA_CACHE["line_config"],
                "watchlist": DATA_CACHE["watchlist"],
                "journal": DATA_CACHE["journal"]
            }, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"Failed to save config file: {e}")

load_config()

def refresh_all_data():
    logger.info("--- Refreshing all market intelligence & quant derivatives data ---")
    market = fetch_all_market_data()
    quant = fetch_quant_derivatives_data(market)
    raw_news = fetch_all_rss_news()
    analyzed_news = analyze_news_list(raw_news)
    try:
        briefing = generate_executive_briefing(analyzed_news, market, quant)
    except TypeError:
        briefing = generate_executive_briefing(analyzed_news, market)
    
    DATA_CACHE["market"] = market
    DATA_CACHE["quant"] = quant
    DATA_CACHE["news"] = analyzed_news
    DATA_CACHE["briefing"] = briefing
    tw_tz = datetime.timezone(datetime.timedelta(hours=8))
    DATA_CACHE["last_updated"] = datetime.datetime.now(tw_tz).strftime("%Y-%m-%d %H:%M:%S")
    logger.info("--- Data refresh completed ---")

refresh_all_data()

class FinanceHubHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        target_dir = BASE_DIR if os.path.exists(os.path.join(BASE_DIR, "index.html")) else STATIC_DIR
        super().__init__(*args, directory=target_dir, **kwargs)

    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Cache-Control", "no-cache, no-store, must-revalidate, max-age=0")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(200)
        self.end_headers()

    def do_GET(self):
        parsed_path = urllib.parse.urlparse(self.path)
        path = parsed_path.path

        if path == "/":
            self.path = "/index.html"
            return super().do_GET()

        if path == "/api/market":
            self.send_json_response({"status": "success", "data": DATA_CACHE["market"], "quant": DATA_CACHE["quant"], "last_updated": DATA_CACHE["last_updated"]})
            return

        if path == "/api/quant":
            self.send_json_response({"status": "success", "data": DATA_CACHE["quant"], "last_updated": DATA_CACHE["last_updated"]})
            return

        if path == "/api/journal":
            self.send_json_response({"status": "success", "data": DATA_CACHE["journal"]})
            return

        if path == "/api/news":
            query = urllib.parse.parse_qs(parsed_path.query)
            cat = query.get("category", [None])[0]
            news_list = DATA_CACHE["news"]
            if cat and cat != "ALL":
                news_list = [n for n in news_list if n.get("category") == cat]
            self.send_json_response({"status": "success", "count": len(news_list), "data": news_list, "last_updated": DATA_CACHE["last_updated"]})
            return

        if path == "/api/briefing":
            self.send_json_response({"status": "success", "data": DATA_CACHE["briefing"], "last_updated": DATA_CACHE["last_updated"]})
            return

        if path == "/api/watchlist":
            self.send_json_response({"status": "success", "data": DATA_CACHE["watchlist"]})
            return

        if path == "/api/discord/config":
            self.send_json_response({"status": "success", "data": DATA_CACHE["discord_config"]})
            return

        if path == "/api/line/config":
            # Mask token for security
            cfg = dict(DATA_CACHE["line_config"])
            if cfg.get("token"):
                cfg["token_masked"] = cfg["token"][:6] + "..." + cfg["token"][-4:]
            self.send_json_response({"status": "success", "data": cfg})
            return

        return super().do_GET()

    def do_POST(self):
        parsed_path = urllib.parse.urlparse(self.path)
        path = parsed_path.path

        content_length = int(self.headers.get("Content-Length", 0))
        body_bytes = self.rfile.read(content_length) if content_length > 0 else b""
        body_json = {}
        if body_bytes:
            try:
                body_json = json.loads(body_bytes.decode("utf-8"))
            except Exception:
                pass

        if path == "/api/refresh":
            refresh_all_data()
            self.send_json_response({"status": "success", "message": "資料重新抓取與分析完成", "last_updated": DATA_CACHE["last_updated"]})
            return

        if path == "/api/watchlist":
            keywords = body_json.get("keywords", [])
            if isinstance(keywords, list):
                DATA_CACHE["watchlist"] = keywords
                save_config()
            self.send_json_response({"status": "success", "data": DATA_CACHE["watchlist"]})
            return

        if path == "/api/journal":
            entries = body_json.get("entries")
            if isinstance(entries, list):
                DATA_CACHE["journal"] = entries
                save_config()
            self.send_json_response({"status": "success", "data": DATA_CACHE["journal"]})
            return

        if path == "/api/discord/config":
            webhook_url = body_json.get("webhook_url")
            enabled = body_json.get("enabled", True)
            push_time = body_json.get("push_time", "08:30")
            last_pushed_date = body_json.get("last_pushed_date")
            
            tw_tz = datetime.timezone(datetime.timedelta(hours=8))
            now_tw_str = datetime.datetime.now(tw_tz).strftime("%H:%M")

            if webhook_url is not None and webhook_url.strip():
                DATA_CACHE["discord_config"]["webhook_url"] = webhook_url.strip()
            DATA_CACHE["discord_config"]["enabled"] = bool(enabled)
            if push_time:
                # If user sets a new push_time in the future today, allow it to trigger today
                if push_time != DATA_CACHE["discord_config"].get("push_time") and push_time > now_tw_str:
                    DATA_CACHE["discord_config"]["last_pushed_date"] = ""
                DATA_CACHE["discord_config"]["push_time"] = push_time
            if last_pushed_date is not None:
                DATA_CACHE["discord_config"]["last_pushed_date"] = last_pushed_date
            save_config()

            self.send_json_response({"status": "success", "message": "Discord Webhook 設定已儲存", "data": DATA_CACHE["discord_config"]})
            return

        if path == "/api/discord/test":
            webhook_url = body_json.get("webhook_url") or DATA_CACHE["discord_config"]["webhook_url"]
            if webhook_url and webhook_url.strip():
                DATA_CACHE["discord_config"]["webhook_url"] = webhook_url.strip()
                save_config()
            ok, msg = send_discord_test(webhook_url)
            self.send_json_response({"status": "success" if ok else "error", "message": msg})
            return

        if path == "/api/discord/push_now":
            webhook_url = body_json.get("webhook_url") or DATA_CACHE["discord_config"]["webhook_url"]
            if webhook_url and webhook_url.strip():
                DATA_CACHE["discord_config"]["webhook_url"] = webhook_url.strip()
                save_config()
            ok, msg = send_discord_briefing(webhook_url, DATA_CACHE["briefing"], DATA_CACHE["market"])
            if ok:
                tw_tz = datetime.timezone(datetime.timedelta(hours=8))
                DATA_CACHE["discord_config"]["last_pushed_date"] = datetime.datetime.now(tw_tz).strftime("%Y-%m-%d")
                save_config()
            self.send_json_response({"status": "success" if ok else "error", "message": msg})
            return

        if path == "/api/line/config":
            token = body_json.get("token")
            user_id = body_json.get("user_id")
            enabled = body_json.get("enabled", True)
            push_time = body_json.get("push_time", "08:30")
            
            if token is not None:
                DATA_CACHE["line_config"]["token"] = token.strip()
            if user_id is not None:
                DATA_CACHE["line_config"]["user_id"] = user_id.strip()
            DATA_CACHE["line_config"]["enabled"] = bool(enabled)
            DATA_CACHE["line_config"]["push_time"] = push_time
            save_config()

            self.send_json_response({"status": "success", "message": "LINE 設定已儲存"})
            return

        if path == "/api/line/test":
            token = body_json.get("token") or DATA_CACHE["line_config"]["token"]
            user_id = body_json.get("user_id") or DATA_CACHE["line_config"]["user_id"]
            
            test_msg = "🟢【每日財經晨報 - LINE 推播測試】\n連線測試成功！當前財經晨報自動推播功能已就緒。"
            ok, msg = send_line_message(token, test_msg, user_id)
            self.send_json_response({"status": "success" if ok else "error", "message": msg})
            return

        if path == "/api/line/push_now":
            token = DATA_CACHE["line_config"]["token"]
            user_id = DATA_CACHE["line_config"]["user_id"]
            line_msg = self.generate_export_format("line")
            ok, msg = send_line_message(token, line_msg, user_id)
            self.send_json_response({"status": "success" if ok else "error", "message": msg})
            return

        if path == "/api/export":
            export_type = body_json.get("format", "markdown")
            content = self.generate_export_format(export_type)
            self.send_json_response({"status": "success", "format": export_type, "content": content})
            return

        self.send_error(404, "Endpoint Not Found")

    def generate_export_format(self, export_type):
        briefing = DATA_CACHE["briefing"]
        news = DATA_CACHE["news"][:5]
        date_str = briefing.get("date", "")

        if export_type == "telegram":
            msg = f"📊 *【每日財經晨報】* ({date_str})\n"
            msg += f"🔥 *市場情緒*：{briefing.get('overall_sentiment', '')}\n\n"
            msg += f"📝 *摘要速覽*：\n{briefing.get('executive_summary', '')}\n\n"
            msg += "📌 *三大核心議題*：\n"
            for t in briefing.get("top_3_focus_themes", []):
                msg += f"• *{t['theme']}*\n  _{t['desc']}_\n"
            msg += "\n⚡ *重點新聞快訊*：\n"
            for n in news:
                icon = "📈" if n["sentiment"] == "BULLISH" else ("📉" if n["sentiment"] == "BEARISH" else "⚖️")
                msg += f"{icon} [{n['title']}]({n['link']})\n"
            return msg

        if export_type == "line":
            msg = f"🟢【每日財經晨報】({date_str})\n"
            msg += f"情緒：{briefing.get('overall_sentiment', '')}\n\n"
            msg += f"重點簡述：\n{briefing.get('executive_summary', '')}\n\n"
            msg += "三大焦點議題：\n"
            for t in briefing.get("top_3_focus_themes", []):
                msg += f"▸ {t['theme']}\n  {t['desc']}\n"
            msg += "\n熱門新聞頭條：\n"
            for n in news:
                icon = "📈" if n["sentiment"] == "BULLISH" else ("📉" if n["sentiment"] == "BEARISH" else "⚖️")
                msg += f"{icon} {n['title']}\n"
            msg += f"\n👉 查看看板完整圖表：\nhttps://daily-finance-hub.onrender.com"
            return msg

        # Default Markdown
        md = f"# 📊 每日財經晨報 ({date_str})\n\n"
        md += f"**整體市場情緒**：`{briefing.get('overall_sentiment', '')}` (指標分數: {briefing.get('sentiment_gauge', 50)}/100)\n\n"
        md += f"## 💡 執行摘要\n{briefing.get('executive_summary', '')}\n\n"
        md += "## 🔥 當日三大焦點議題\n"
        for t in briefing.get("top_3_focus_themes", []):
            md += f"### {t['theme']}\n{t['desc']}\n\n"
        md += "## ⚡ 高影響力財經新聞與 AI 摘要\n"
        for n in news:
            icon = "🟢 利多" if n["sentiment"] == "BULLISH" else ("🔴 利空" if n["sentiment"] == "BEARISH" else "⚪ 中立")
            md += f"### [{n['title']}]({n['link']}) ({icon})\n"
            md += f"- **來源**：{n['source']} | **時間**：{n['pubDate']}\n"
            for sum_line in n.get("ai_summary", []):
                md += f"- {sum_line}\n"
            md += "\n"
        return md

    def send_json_response(self, data_dict):
        content = json.dumps(data_dict, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

def start_background_scheduler(interval_seconds=900):
    def scheduler_loop():
        tw_tz = datetime.timezone(datetime.timedelta(hours=8))
        tick_count = 0
        while True:
            time.sleep(30) # Check every 30 seconds
            tick_count += 1
            now_tw = datetime.datetime.now(tw_tz)
            now_str = now_tw.strftime("%H:%M")
            today_date = now_tw.strftime("%Y-%m-%d")
            
            # Check Discord Daily Push (supports exact time & catch-up if server woke up after push_time)
            d_cfg = DATA_CACHE["discord_config"]
            target_time = d_cfg.get("push_time") or "08:30"
            if d_cfg.get("enabled") and d_cfg.get("webhook_url") and now_str >= target_time:
                if d_cfg.get("last_pushed_date") != today_date:
                    logger.info(f"Executing scheduled/catch-up daily Discord push notification (target: {target_time}, now: {now_str})...")
                    refresh_all_data()
                    ok, msg = send_discord_briefing(d_cfg["webhook_url"], DATA_CACHE["briefing"], DATA_CACHE["market"])
                    if ok:
                        d_cfg["last_pushed_date"] = today_date
                        save_config()
                        logger.info("Daily Discord push completed successfully!")

            # Check LINE Daily Push
            cfg = DATA_CACHE["line_config"]
            line_target_time = cfg.get("push_time") or "08:30"
            if cfg.get("enabled") and cfg.get("token") and now_str >= line_target_time:
                if cfg.get("last_pushed_date") != today_date:
                    logger.info("Executing scheduled daily LINE push notification...")
                    refresh_all_data()
                    msg_text = FinanceHubHandler.generate_export_format(None, "line")
                    ok, msg = send_line_message(cfg["token"], msg_text, cfg.get("user_id"))
                    if ok:
                        cfg["last_pushed_date"] = today_date
                        save_config()
                        logger.info("Daily LINE push completed successfully!")

            # Periodic data refresh every 15 minutes (30 ticks of 30s)
            if tick_count % 30 == 0:
                try:
                    refresh_all_data()
                except Exception as e:
                    logger.warning(f"Periodic refresh error: {e}")

            # Self-keep-alive ping every 10 minutes (20 ticks of 30s) to help keep Render instance awake
            if tick_count % 20 == 0:
                try:
                    import urllib.request
                    ping_url = os.environ.get("RENDER_EXTERNAL_URL", "https://daily-finance-hub.onrender.com") + "/api/discord/config"
                    with urllib.request.urlopen(ping_url, timeout=8) as _:
                        pass
                except Exception:
                    pass

    t = threading.Thread(target=scheduler_loop, daemon=True)
    t.start()
    logger.info("Background auto-refresh & Discord/LINE daily scheduler (UTC+8 Taiwan Time) started")

def run_server():
    import sys
    import webbrowser
    start_background_scheduler()
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    with socketserver.ThreadingTCPServer(("0.0.0.0", PORT), FinanceHubHandler) as httpd:
        logger.info(f"Server starting on http://0.0.0.0:{PORT}")
        if "--open-browser" in sys.argv:
            threading.Timer(0.8, lambda: webbrowser.open(f"http://localhost:{PORT}")).start()
        httpd.serve_forever()

if __name__ == "__main__":
    run_server()
