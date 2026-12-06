import asyncio
import json
import logging
import re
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

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "ar-SA,ar;q=0.9,en-US;q=0.8,en;q=0.7",
    "Referer": "https://google.com.sa",
}

async def _fetch_html(url: str) -> str:
    """Fetch HTML using HTTP/1.1 and browser impersonation to bypass HTTP/2 resets."""
    if HAS_CURL_CFFI:
        async with async_requests.AsyncSession(
            impersonate="chrome124",
            http_version=CurlHttpVersion.V1_1
        ) as session:
            response = await session.get(url, headers=HEADERS, timeout=20)
            response.raise_for_status()
            return response.text
    else:
        async with async_requests.AsyncClient(http2=False, follow_redirects=True) as client:
            response = await client.get(url, headers=HEADERS, timeout=20)
            response.raise_for_status()
            return response.text

async def fetch_amazon_renewed(keywords: List[str] = None) -> List[Dict[str, Any]]:
    """Scout Amazon.sa Renewed & Warehouse deals."""
    deals = []
    query = "+".join(keywords) if keywords else "مجدد"
    urls = [
        f"https://www.amazon.sa/s?k={query}",
        "https://amazon.sa"
    ]

    for url in urls:
        try:
            html = await _fetch_html(url)
            soup = BeautifulSoup(html, "html.parser")
            items = soup.select("div[data-component-type='s-search-result']")

            for item in items:
                try:
                    asin = item.get("data-asin", "")
                    if not asin or any(d["id"] == f"amazon_{asin}" for d in deals):
                        continue

                    title_elem = item.select_one("h2 span") or item.select_one("h2 a span")
                    if not title_elem:
                        continue
                    title = title_elem.text.strip()

                    price_whole = item.select_one(".a-price-whole")
                    price_fraction = item.select_one(".a-price-fraction")
                    if not price_whole:
                        continue

                    whole_clean = re.sub(r"[^\d]", "", price_whole.text)
                    frac_clean = re.sub(r"[^\d]", "", price_fraction.text) if price_fraction else "00"
                    if not whole_clean:
                        continue
                    current_price = float(f"{whole_clean}.{frac_clean}")

                    orig_price_elem = item.select_one(".a-price.a-text-price span.a-offscreen")
                    if orig_price_elem:
                        orig_text = re.sub(r"[^\d.]", "", orig_price_elem.text.replace(",", ""))
                        original_price = float(orig_text) if orig_text else current_price
                    else:
                        original_price = current_price

                    link_elem = item.select_one("h2 a")
                    href = link_elem["href"] if link_elem and link_elem.get("href") else f"/dp/{asin}"
                    product_url = href if href.startswith("http") else f"https://www.amazon.sa{href.split('?')[0]}"

                    discount_pct = ((original_price - current_price) / original_price * 100) if original_price > current_price else 0

                    deals.append({
                        "id": f"amazon_{asin}",
                        "title": title,
                        "platform": "أمازون السعودية",
                        "condition": "مجدد / عرض خاص",
                        "current_price": current_price,
                        "original_price": original_price,
                        "discount_pct": round(discount_pct, 2),
                        "url": product_url
                    })
                except Exception as e:
                    logger.debug(f"Error parsing Amazon item: {e}")
                    continue
        except Exception as e:
            logger.error(f"Amazon scout error for {url}: {e}")

    return deals

async def fetch_noon_renewed(keywords: List[str] = None) -> List[Dict[str, Any]]:
    """Scout Noon.com KSA deals by parsing Next.js embedded JSON data."""
    deals = []
    query = "%20".join(keywords) if keywords else "renewed"
    urls = [
        f"https://noon.com{query}",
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
                    if not sku or any(d["id"] == f"noon_{sku}" for d in deals):
                        continue

                    title = hit.get("name", "").strip()
                    current_price = float(hit.get("sale_price") or hit.get("price") or 0)
                    original_price = float(hit.get("price") or current_price)

                    if not title or current_price <= 0:
                        continue

                    discount_pct = ((original_price - current_price) / original_price * 100) if original_price > current_price else 0
                    item_url = hit.get("url", "")
                    product_url = f"https://www.noon.com/saudi-ar/{item_url}/{sku}/p/" if item_url else f"https://www.noon.com/saudi-ar/{sku}/p/"

                    deals.append({
                        "id": f"noon_{sku}",
                        "title": title,
                        "platform": "نون السعودية",
                        "condition": "مجدد / تصفية",
                        "current_price": current_price,
                        "original_price": original_price,
                        "discount_pct": round(discount_pct, 2),
                        "url": product_url
                    })
                except Exception as e:
                    logger.debug(f"Error parsing Noon item: {e}")
                    continue
        except Exception as e:
            logger.error(f"Noon scout error for {url}: {e}")

    return deals

async def run_scout(keywords: List[str] = None) -> List[Dict[str, Any]]:
    amazon_deals, noon_deals = await asyncio.gather(
        fetch_amazon_renewed(keywords),
        fetch_noon_renewed(keywords)
    )
    return amazon_deals + noon_deals

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    res = asyncio.run(run_scout())
    print(f"Found {len(res)} Amazon/Noon deals")
    logging.basicConfig(level=logging.INFO)
    res = asyncio.run(run_scout())
    print(f"Found {len(res)} Amazon/Noon deals")
