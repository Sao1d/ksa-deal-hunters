import asyncio
import logging
from typing import List, Dict, Any
from bs4 import BeautifulSoup

try:
    from curl_cffi import requests as async_requests
except ImportError:
    import httpx as async_requests

logger = logging.getLogger(__name__)

# Riyadh geolocation and headers for Noon Minutes KSA
MINUTES_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Accept-Language": "ar-SA,ar;q=0.9",
    "x-cms-caps": "express",
    "x-locale": "ar-sa",
    "x-platform": "web",
}

async def fetch_noon_minutes_deals(keywords: List[str] = None) -> List[Dict[str, Any]]:
    """Scan Noon Minutes KSA for express flash deals and open-box items."""
    deals = []
    url = "https://www.noon.com/saudi-ar/express-deals/"

    try:
        if hasattr(async_requests, 'AsyncSession'):
            async with async_requests.AsyncSession() as session:
                response = await session.get(url, headers=MINUTES_HEADERS, timeout=10)
                html = response.text
        else:
            async with async_requests.AsyncClient() as client:
                response = await client.get(url, headers=MINUTES_HEADERS, timeout=10)
                html = response.text

        soup = BeautifulSoup(html, "html.parser")

        # Select items from Noon Minutes structure
        items = soup.select("div[class*='productContainer']")
        for item in items:
            try:
                title_elem = item.select_one("div[data-qa='product-name']")
                if not title_elem:
                    continue
                title = title_elem.text.strip()

                price_elem = item.select_one("strong[class*='price']")
                if not price_elem:
                    continue
                current_price = float(price_elem.text.replace("SAR", "").replace(",", "").strip())

                old_price_elem = item.select_one("span[class*='oldPrice']")
                if old_price_elem:
                    original_price = float(old_price_elem.text.replace("SAR", "").replace(",", "").strip())
                else:
                    original_price = current_price

                link_elem = item.select_one("a")
                link = f"https://www.noon.com{link_elem['href']}" if link_elem and link_elem.get('href') else url

                sku = link.split("/")[-2] if "/" in link else title[:15]
                discount_pct = ((original_price - current_price) / original_price * 100) if original_price > current_price else 0

                deals.append({
                    "id": f"noon_min_{sku}",
                    "title": title,
                    "platform": "نون مينتس (Noon Minutes)",
                    "condition": "توصيل سريع / صفقة سريعة",
                    "current_price": current_price,
                    "original_price": original_price,
                    "discount_pct": round(discount_pct, 2),
                    "url": link
                })
            except Exception as e:
                logger.debug(f"Error parsing Noon Minutes item: {e}")
                continue

    except Exception as e:
        logger.error(f"Noon Minutes scout error: {e}")

    return deals

async def run_scout(keywords: List[str] = None) -> List[Dict[str, Any]]:
    return await fetch_noon_minutes_deals(keywords)

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    res = asyncio.run(run_scout())
    print(f"Found {len(res)} Noon Minutes deals")
