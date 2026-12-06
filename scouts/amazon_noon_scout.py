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

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Accept-Language": "ar-SA,ar;q=0.9,en-US;q=0.8,en;q=0.7",
}

async def fetch_amazon_renewed(keywords: List[str] = None) -> List[Dict[str, Any]]:
    """Scout Amazon.sa Renewed section for deals."""
    deals = []
    # Amazon Renewed KSA search URL
    query = "+".join(keywords) if keywords else "renewed"
    url = f"https://www.amazon.sa/s?k={query}&rh=p_n_condition-type%3A15409647031"

    try:
        if hasattr(async_requests, 'AsyncSession'):
            async with async_requests.AsyncSession() as session:
                response = await session.get(url, headers=HEADERS, timeout=10)
                html = response.text
        else:
            async with async_requests.AsyncClient() as client:
                response = await client.get(url, headers=HEADERS, timeout=10)
                html = response.text

        soup = BeautifulSoup(html, "html.parser")
        items = soup.select("div[data-component-type='s-search-result']")

        for item in items:
            try:
                asin = item.get("data-asin", "")
                title_elem = item.select_one("h2 a span")
                if not title_elem:
                    continue
                title = title_elem.text.strip()

                # Price extraction
                price_whole = item.select_one(".a-price-whole")
                price_fraction = item.select_one(".a-price-fraction")
                if not price_whole:
                    continue
                current_price = float(price_whole.text.replace(",", "").strip() + "." + (price_fraction.text.strip() if price_fraction else "00"))

                # Original price extraction
                orig_price_elem = item.select_one(".a-price.a-text-price span.a-offscreen")
                if orig_price_elem:
                    orig_text = re.sub(r"[^\d.]", "", orig_price_elem.text.replace(",", ""))
                    original_price = float(orig_text) if orig_text else current_price
                else:
                    original_price = current_price

                link_elem = item.select_one("h2 a")
                product_url = f"https://www.amazon.sa{link_elem['href']}" if link_elem and link_elem.get('href') else f"https://www.amazon.sa/dp/{asin}"

                discount_pct = ((original_price - current_price) / original_price * 100) if original_price > current_price else 0

                deals.append({
                    "id": f"amazon_{asin}",
                    "title": title,
                    "platform": "أمازون السعودية",
                    "condition": "مجدد (Renewed)",
                    "current_price": current_price,
                    "original_price": original_price,
                    "discount_pct": round(discount_pct, 2),
                    "url": product_url
                })
            except Exception as e:
                logger.debug(f"Error parsing Amazon item: {e}")
                continue
    except Exception as e:
        logger.error(f"Amazon scout error: {e}")

    return deals

async def fetch_noon_renewed(keywords: List[str] = None) -> List[Dict[str, Any]]:
    """Scout Noon.com KSA Renewed section."""
    deals = []
    # Noon KSA Renewed endpoint/page
    url = "https://www.noon.com/saudi-ar/renewed/"

    try:
        if hasattr(async_requests, 'AsyncSession'):
            async with async_requests.AsyncSession() as session:
                response = await session.get(url, headers=HEADERS, timeout=10)
                html = response.text
        else:
            async with async_requests.AsyncClient() as client:
                response = await client.get(url, headers=HEADERS, timeout=10)
                html = response.text

        soup = BeautifulSoup(html, "html.parser")
        # Extract product cards from Noon
        cards = soup.select("span.productContainer, div[data-qa='product-name']")

        # Parse items...
        # Note: Noon uses heavy client-side JS rendering, so fallback parsing logic or API endpoint can be added.
    except Exception as e:
        logger.error(f"Noon scout error: {e}")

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
