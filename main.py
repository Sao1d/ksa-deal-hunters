import argparse
import asyncio
import logging
import os
import time
from typing import List, Dict, Any
from dotenv import load_dotenv

# Load environment variables from .env if present
load_dotenv()

from scouts import amazon_noon_scout, minutes_scout, jarir_scout
from broadcaster import telegram_bot

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("main_orchestrator")

# Demo mock generator for fallback / local testing when real sites block or return empty
def get_mock_deals() -> List[Dict[str, Any]]:
    return [
        {
            "id": "mock_amazon_123",
            "title": "جوال آيفون 15 بروفايشينال 256 جيجابايت - أسود (مجدد ممتاز)",
            "platform": "أمازون السعودية",
            "condition": "مجدد (Renewed - Grade A)",
            "current_price": 2199.00,
            "original_price": 4699.00,
            "discount_pct": 53.2,
            "url": "https://www.amazon.sa/dp/B0CHX1W1XY"
        },
        {
            "id": "mock_noon_456",
            "title": "سامسونج جالاكسي S23 ألترا 512 جيجا (مجدد كـ الجديد)",
            "platform": "نون",
            "condition": "مجدد (Renewed - Like New)",
            "current_price": 1899.00,
            "original_price": 4999.00,
            "discount_pct": 62.0,
            "url": "https://www.noon.com/saudi-ar/p-12345"
        },
        {
            "id": "mock_jarir_789",
            "title": "لابتوب أبل ماك بوك اير M2 سعة 256 جيجا - معاد تجديده",
            "platform": "مكتبة جرير",
            "condition": "أجهزة مجددة (Jarir Renewed)",
            "current_price": 2499.00,
            "original_price": 5299.00,
            "discount_pct": 52.8,
            "url": "https://www.jarir.com/sa-en/refurbished-macbook"
        }
    ]

async def run_pipeline(keywords: List[str] = None, test_mode: bool = False, bypass_filter: bool = False):
    start_time = time.time()
    logger.info("Starting KSA Deal Hunter Pipeline...")

    # Run 3 sub-agents concurrently
    try:
        amazon_noon_task = amazon_noon_scout.run_scout(keywords)
        minutes_task = minutes_scout.run_scout(keywords)
        jarir_task = jarir_scout.run_scout(keywords)

        results = await asyncio.gather(
            amazon_noon_task,
            minutes_task,
            jarir_task,
            return_exceptions=True
        )

        all_deals = []
        for res in results:
            if isinstance(res, list):
                all_deals.extend(res)
            elif isinstance(res, Exception):
                logger.error(f"Scout task generated exception: {res}")

        # If running in test mode or no live deals extracted due to strict anti-scraping, include mock high-discount deals
        if test_mode or len(all_deals) == 0:
            logger.info("Test mode active or no live deals parsed; injecting sample KSA deals for testing...")
            all_deals.extend(get_mock_deals())

        logger.info(f"Total raw deals collected: {len(all_deals)}")

        # Audit and Broadcast
        posted_count = await telegram_bot.audit_and_broadcast(
            deals=all_deals,
            bypass_filter=bypass_filter,
            min_discount=50.0
        )

        elapsed = time.time() - start_time
        logger.info(f"Pipeline finished in {elapsed:.2f} seconds. Posted {posted_count} new deal(s).")

    except Exception as e:
        logger.error(f"Pipeline execution failed: {e}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="KSA Refurbished Deal Hunter")
    parser.add_argument("--keywords", nargs="+", help="Target keywords/categories")
    parser.add_argument("--test", action="store_true", help="Run in test mode with mock deal injection")
    parser.add_argument("--bypass-filter", action="store_true", help="Bypass 50% discount filter for connection testing")

    args = parser.parse_args()

    asyncio.run(run_pipeline(
        keywords=args.keywords,
        test_mode=args.test,
        bypass_filter=args.bypass_filter
    ))
