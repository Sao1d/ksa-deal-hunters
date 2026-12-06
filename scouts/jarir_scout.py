import asyncio
import logging
import re
from typing import List, Dict, Any
from bs4 import BeautifulSoup

try:
    from curl_cffi import requests as async_requests
except ImportError:
    import httpx as async_requests

logger = logging.getLogger(__name__)

JARIR_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Accept-Language": "ar-SA,ar;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

async def fetch_jarir_refurbished(keywords: List[str] = None) -> List[Dict[str, Any]]:
    """Scout Jarir Bookstore KSA for refurbished and open-box products."""
    deals = []
    # Jarir refurbished category URL
    url = "https://www.jarir.com/sa-en/refurbished-electronics.html"

    try:
        if hasattr(async_requests, 'AsyncSession'):
            async with async_requests.AsyncSession() as session:
                response = await session.get(url, headers=JARIR_HEADERS, timeout=10)
                html = response.text
        else:
            async with async_requests.AsyncClient() as client:
                response = await client.get(url, headers=JARIR_HEADERS, timeout=10)
                html = response.text

        soup = BeautifulSoup(html, "html.parser")
        items = soup.select(".product-tile, .product-item")

        for item in items:
            try:
                title_elem = item.select_one(".product-tile__title, .product-name")
                if not title_elem:
                    continue
                title = title_elem.text.strip()

                price_elem = item.select_one(".price, .price-box .price")
                if not price_elem:
                    continue
                price_text = re.sub(r"[^\d.]", "", price_elem.text.replace(",", ""))
                current_price = float(price_text) if price_text else 0.0

                old_price_elem = item.select_one(".was-price, .old-price")
                if old_price_elem:
                    old_price_text = re.sub(r"[^\d.]", "", old_price_elem.text.replace(",", ""))
                    original_price = float(old_price_text) if old_price_text else current_price
                else:
                    original_price = current_price

                link_elem = item.select_one("a.product-tile__link, a")
                product_url = f"https://www.jarir.com{link_elem['href']}" if link_elem and link_elem.get('href') else url

                sku = item.get("data-sku") or link_elem['href'].split("/")[-1].replace(".html", "") if link_elem else title[:15]
                discount_pct = ((original_price - current_price) / original_price * 100) if original_price > current_price else 0

                deals.append({
                    "id": f"jarir_{sku}",
                    "title": title,
                    "platform": "مكتبة جرير",
                    "condition": "أجهزة مجددة (Refurbished / Open Box)",
                    "current_price": current_price,
                    "original_price": original_price,
                    "discount_pct": round(discount_pct, 2),
                    "url": product_url
                })
            except Exception as e:
                logger.debug(f"Error parsing Jarir item: {e}")
                continue

    except Exception as e:
        logger.error(f"Jarir scout error: {e}")

    return deals

async def run_scout(keywords: List[str] = None) -> List[Dict[str, Any]]:
    return await fetch_jarir_refurbished(keywords)

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    res = asyncio.run(run_scout())
    print(f"Found {len(res)} Jarir deals")
