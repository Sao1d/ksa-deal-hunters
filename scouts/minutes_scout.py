import asyncio
import json
import logging
from typing import List, Dict, Any
from bs4 import BeautifulSoup

try:
    from curl_cffi import requests as async_requests
    from curl_cffi.const import CurlHttpVersion
    HAS_CURL_CFFI = True
except ImportError:
    import httpx as async_requests
    HAS_CURL_CFFI = False

logger = logging.getLogger(__name__)

MINUTES_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "ar-SA,ar;q=0.9,en-US;q=0.8,en;q=0.7",
    "Referer": "https://www.noon.com/saudi-ar/",
    "x-locale": "ar-sa",
    "x-platform": "web",
}

async def _fetch_html(url: str) -> str:
    """Fetch HTML using HTTP/1.1 and browser impersonation to bypass HTTP/2 resets."""
    if HAS_CURL_CFFI:
        async with async_requests.AsyncSession(
            impersonate="chrome124",
            http_version=CurlHttpVersion.V1_1
        ) as session:
            response = await session.get(url, headers=MINUTES_HEADERS, timeout=20)
            response.raise_for_status()
            return response.text
    else:
        async with async_requests.AsyncClient(http2=False, follow_redirects=True) as client:
            response = await client.get(url, headers=MINUTES_HEADERS, timeout=20)
            response.raise_for_status()
            return response.text

async def fetch_noon_minutes_deals(keywords: List[str] = None) -> List[Dict[str, Any]]:
    """Scan Noon KSA for express flash deals and high-discount items."""
    deals = []
    urls = [
        "https://noon.com",
        "https://noon.com"
    ]

    for url in urls:
        try:
            html = await _fetch_html(url)
            soup = BeautifulSoup(html, "html.parser")
            next_data = soup.find("script", id="__NEXT_DATA__")
            if not next_data or not next_data.string:
                continue

            data = json.loads(next_data.string)
            hits = (
                data.get("props", {})
                .get("pageProps", {})
                .get("catalog", {})
                .get("hits", [])
            )

            for hit in hits:
                try:
                    sku = hit.get("sku", "")
                    if not sku or any(d["id"] == f"noon_min_{sku}" for d in deals):
                        continue

                    title = hit.get("name", "").strip()
                    current_price = float(hit.get("sale_price") or hit.get("price") or 0)
                    original_price = float(hit.get("price") or current_price)

                    if not title or current_price <= 0:
                        continue

                    discount_pct = ((original_price - current_price) / original_price * 100) if original_price > current_price else 0
                    item_url = hit.get("url", "")
                    link = f"https://www.noon.com/saudi-ar/{item_url}/{sku}/p/" if item_url else f"https://www.noon.com/saudi-ar/{sku}/p/"

                    deals.append({
                        "id": f"noon_min_{sku}",
                        "title": title,
                        "platform": "نون إكسبريس / مينتس",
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
            logger.error(f"Noon Minutes scout error for {url}: {e}")

    return deals

async def run_scout(keywords: List[str] = None) -> List[Dict[str, Any]]:
    return await fetch_noon_minutes_deals(keywords)

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    res = asyncio.run(run_scout())
    print(f"Found {len(res)} Noon Minutes deals")
