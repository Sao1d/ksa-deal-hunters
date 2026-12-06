import json
import os
import asyncio
import logging
from typing import List, Dict, Any
import httpx

logger = logging.getLogger(__name__)

STATE_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "posted_deals.json")

# Keywords for cheap accessories/cables to filter out if necessary
IGNORED_KEYWORDS = [
    "cable", "كابل", "سلك", "جراب", "case", "cover", "غلاف", "حامي شاشة",
    "screen protector", "adapter", "محول", "شاحن ديو", "ملصق", "sticker"
]

def load_posted_deals() -> set:
    """Load previously posted deal IDs from JSON file."""
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return set(data.get("posted_ids", []))
        except Exception as e:
            logger.error(f"Failed to load state file: {e}")
    return set()

def save_posted_deals(posted_ids: set):
    """Save posted deal IDs to state file."""
    os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
    try:
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump({"posted_ids": list(posted_ids)}, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"Failed to save state file: {e}")

def is_cheap_accessory(title: str, price: float) -> bool:
    """Identify and filter out low-value cheap accessories or fake listings."""
    title_lower = title.lower()
    if price < 15.0:  # SAR price threshold for cheap items
        return True
    for kw in IGNORED_KEYWORDS:
        if kw in title_lower and price < 50.0:
            return True
    return False

def format_telegram_html(deal: Dict[str, Any]) -> str:
    """Format deal into clean, attractive Arabic HTML message for Telegram."""
    platform = deal.get("platform", "متجر الكتروني")
    title = deal.get("title", "منتج")
    condition = deal.get("condition", "مجدد")
    current_price = deal.get("current_price", 0.0)
    original_price = deal.get("original_price", 0.0)
    discount_pct = deal.get("discount_pct", 0.0)
    url = deal.get("url", "#")

    message = (
        f"🔥 <b>صفقة قوية - {platform}</b> 🔥\n\n"
        f"📦 <b>المنتج:</b> {title}\n"
        f"🏷 <b>الحالة:</b> {condition}\n\n"
        f"💰 <b>السعر الحالي:</b> {current_price:,.2f} ر.س\n"
        f"❌ <b>السعر السابق:</b> <s>{original_price:,.2f} ر.س</s>\n"
        f"💥 <b>نسبة الخصم:</b> <b>{discount_pct:.1f}% OFF</b>\n\n"
        f"🛒 <a href=\"{url}\"><b>اضغط هنا للشراء المباشر</b></a>"
    )
    return message

async def send_telegram_message(bot_token: str, channel_id: str, text: str) -> bool:
    """Send HTML message via Telegram Bot API."""
    api_url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = {
        "chat_id": channel_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": False
    }

    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(api_url, json=payload, timeout=10)
            res_data = response.json()
            if response.status_code == 200 and res_data.get("ok"):
                logger.info("Successfully sent deal to Telegram.")
                return True
            else:
                logger.error(f"Telegram API Error: {res_data}")
                return False
        except Exception as e:
            logger.error(f"Failed to post to Telegram: {e}")
            return False

async def audit_and_broadcast(
    deals: List[Dict[str, Any]],
    bot_token: str = None,
    channel_id: str = None,
    bypass_filter: bool = False,
    min_discount: float = 50.0
) -> int:
    """Audit deals against strict filter rules and broadcast new verified deals."""
    bot_token = bot_token or os.getenv("TELEGRAM_BOT_TOKEN")
    channel_id = channel_id or os.getenv("TELEGRAM_CHANNEL_ID")

    posted_ids = load_posted_deals()
    new_posted_count = 0

    valid_deals = []
    for deal in deals:
        deal_id = deal.get("id")
        if deal_id in posted_ids:
            continue

        orig_price = deal.get("original_price", 0.0)
        curr_price = deal.get("current_price", 0.0)

        if orig_price <= 0 or curr_price >= orig_price:
            calc_discount = 0.0
        else:
            calc_discount = ((orig_price - curr_price) / orig_price) * 100.0

        deal["discount_pct"] = calc_discount

        # Strict Discount Filter Rule: Must be > 50%
        if not bypass_filter:
            if calc_discount <= min_discount:
                logger.debug(f"Discarding deal '{deal.get('title')}': discount {calc_discount:.1f}% <= {min_discount}%")
                continue

            if is_cheap_accessory(deal.get("title", ""), curr_price):
                logger.debug(f"Discarding deal '{deal.get('title')}': identified as cheap accessory/cable")
                continue

        valid_deals.append(deal)

    if not bot_token or not channel_id:
        logger.warning("TELEGRAM_BOT_TOKEN or TELEGRAM_CHANNEL_ID not configured. Skipping Telegram post.")
        return 0

    for deal in valid_deals:
        formatted_msg = format_telegram_html(deal)
        success = await send_telegram_message(bot_token, channel_id, formatted_msg)
        if success:
            posted_ids.add(deal.get("id"))
            new_posted_count += 1
            # Rate limit delay between posts
            await asyncio.sleep(2.0)

    if new_posted_count > 0:
        save_posted_deals(posted_ids)

    return new_posted_count
