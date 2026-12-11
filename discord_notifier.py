import requests
import json
import logging
import datetime

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("discord_notifier")

COLOR_EMERALD = 0x10B981
COLOR_RED = 0xE23636
COLOR_BLUE = 0x00D2FF

def send_discord_test(webhook_url):
    """Sends a clean verification message to the Discord channel."""
    if not webhook_url or not ("discord.com/api/webhooks" in webhook_url or "discordapp.com/api/webhooks" in webhook_url):
        return False, "Webhook 網址格式錯誤，必須包含 discord.com/api/webhooks"

    tw_tz = datetime.timezone(datetime.timedelta(hours=8))
    now_tw_str = datetime.datetime.now(tw_tz).strftime("%Y-%m-%d %H:%M:%S")
    payload = {
        "username": "每日財經晨報",
        "embeds": [
            {
                "title": "🎉 Discord 推播連線成功！",
                "description": "您的 Discord Webhook 已成功綁定【每日財經晨報】。\n系統將在每日預定時間自動推送最新市場情報與重點整理至此頻道。",
                "color": COLOR_BLUE,
                "fields": [
                    {"name": "⏰ 狀態", "value": "連線正常 / 排程推播就緒", "inline": True},
                    {"name": "📅 測試時間 (台灣)", "value": now_tw_str, "inline": True}
                ],
                "footer": {"text": "每日財經資訊與研究看板 • 自動推播"}
            }
        ]
    }

    try:
        resp = requests.post(webhook_url.strip(), json=payload, timeout=10)
        if resp.status_code in (200, 204):
            logger.info("Successfully sent test message to Discord!")
            return True, "測試訊息已成功推播至 Discord！請查看頻道。"
        elif resp.status_code == 401:
            err = "Discord 拒絕存取 (401 Unauthorized)：您的 Webhook 網址不完整。請在 Discord 點擊「複製 Webhook 網址」重新複製！"
            logger.error(f"Discord test failed: {err}")
            return False, err
        elif resp.status_code == 404:
            err = "找不到該 Webhook (404 Not Found)：該 Webhook 可能已被刪除，請重新建立。"
            logger.error(f"Discord test failed: {err}")
            return False, err
        else:
            err = f"Discord 回應錯誤 (HTTP {resp.status_code}): {resp.text}"
            logger.error(f"Discord test failed: {err}")
            return False, err
    except Exception as e:
        logger.error(f"Error sending Discord test: {e}")
        return False, f"連線至 Discord 失敗: {str(e)}"

def send_discord_briefing(webhook_url, briefing, market_data=None):
    """Formats the executive briefing into a Discord Embed and posts it."""
    if not webhook_url or not ("discord.com/api/webhooks" in webhook_url or "discordapp.com/api/webhooks" in webhook_url):
        return False, "Discord Webhook 網址無效"

    title = briefing.get("title", "每日財經晨報")
    tw_tz = datetime.timezone(datetime.timedelta(hours=8))
    date_str = briefing.get("date", datetime.datetime.now(tw_tz).strftime("%Y-%m-%d"))
    sentiment = briefing.get("overall_sentiment", "中性觀望")
    gauge = briefing.get("sentiment_gauge", 50)
    exec_summary = briefing.get("executive_summary", "")

    if "多" in sentiment or "Bullish" in sentiment:
        color = COLOR_EMERALD
    elif "空" in sentiment or "Risk-Off" in sentiment:
        color = COLOR_RED
    else:
        color = COLOR_BLUE

    fields = [
        {
            "name": "📊 市場情緒指標",
            "value": f"**{sentiment}** (情緒分數: `{gauge}/100`)",
            "inline": False
        },
        {
            "name": "📝 重點速覽與跨資產動態",
            "value": (exec_summary.replace("$--", "即時連線中")[:1000]) if exec_summary else "今日市場焦點整理中...",
            "inline": False
        }
    ]

    cal = briefing.get("macro_calendar", [])
    if cal:
        cal_lines = [f"⏰ **{c.get('time')}**：{c.get('event')}\n  ↳ *觀察：{c.get('focus')}*" for c in cal]
        fields.append({
            "name": "📅 今日重點時段與行事曆",
            "value": "\n".join(cal_lines)[:1020],
            "inline": False
        })

    themes = briefing.get("top_3_focus_themes", [])
    if themes:
        theme_texts = []
        for t in themes:
            theme_texts.append(f"**{t.get('theme', '')}**\n{t.get('desc', '')}")
        fields.append({
            "name": "🔍 焦點議題整理",
            "value": "\n\n".join(theme_texts).replace("$--", "")[:1020],
            "inline": False
        })

    risks = briefing.get("risk_warnings", [])
    if risks:
        fields.append({
            "name": "⚠️ 風險提示",
            "value": "\n".join(risks)[:1020],
            "inline": False
        })

    payload = {
        "username": "每日財經晨報",
        "embeds": [
            {
                "title": f"📰 {title}",
                "color": color,
                "fields": fields,
                "footer": {"text": "每日財經資訊與研究看板 • 自動晨報"},
                "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat()
            }
        ]
    }

    try:
        resp = requests.post(webhook_url.strip(), json=payload, timeout=12)
        if resp.status_code in (200, 204):
            logger.info("Successfully sent Morning Briefing to Discord!")
            return True, "晨報已成功推送至 Discord！"
        elif resp.status_code == 401:
            err = "Discord 拒絕存取 (401 Unauthorized)：您的 Webhook 網址不完整。"
            logger.error(f"Discord push briefing failed: {err}")
            return False, err
        else:
            err = f"Discord 回應錯誤 (HTTP {resp.status_code}): {resp.text}"
            logger.error(f"Discord push briefing failed: {err}")
            return False, err
    except Exception as e:
        logger.error(f"Error sending briefing to Discord: {e}")
        return False, f"連線至 Discord 失敗: {str(e)}"
