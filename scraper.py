import time
import re
import requests
from bs4 import BeautifulSoup
import pandas as pd

# --------------------- CONFIG ---------------------

BASE_URL = "https://www.amazon.in/dp/{asin}"
REQUEST_TIMEOUT = 20
REQUEST_DELAY = 2  # seconds extra delay between ASINs

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "en-IN,en;q=0.9",
    "DNT": "1",
    "Connection": "keep-alive",
}

SESSION = requests.Session()
SESSION.headers.update(HEADERS)


# --------------------- HELPERS ---------------------

def fetch_page_html(asin: str):
    """Fetch HTML for a single ASIN."""
    url = BASE_URL.format(asin=asin)
    try:
        resp = SESSION.get(url, timeout=REQUEST_TIMEOUT)
        if resp.status_code == 200:
            return resp.text, url
        print(f"[WARN] HTTP {resp.status_code} for ASIN {asin}")
    except Exception as e:
        print(f"[ERROR] Exception for {asin}: {e}")
    return None, url


def parse_title(soup):
    el = soup.find(id="productTitle")
    if el:
        return el.get_text(strip=True)
    return ""


def parse_price(soup):
    el = soup.select_one("span.a-price span.a-offscreen")
    if el:
        return el.get_text(strip=True)
    return ""


def parse_seller(soup):
    seller_btn = soup.find(id="sellerProfileTriggerId")
    if seller_btn:
        return seller_btn.get_text(strip=True)

    merchant_info = soup.find(id="merchant-info")
    if merchant_info:
        return merchant_info.get_text(" ", strip=True)
    return ""


def parse_low_stock(soup):
    avail = soup.select_one("#availability span")
    if not avail:
        avail = soup.find(id="availability")
    if avail:
        return avail.get_text(" ", strip=True)
    return ""


def parse_best_seller_rank(soup):
    """
    Extract BSR from:
    <ul class='a-unordered-list a-nostyle a-vertical'>
        <li>#1,803 in Home & Kitchen</li>
        <li>#11 in Air Fryers</li>
    </ul>
    """
    bsr_entries = []

    uls = soup.select("ul.a-unordered-list.a-nostyle.a-vertical")
    for ul in uls:
        lis = ul.find_all("li")
        for li in lis:
            text = li.get_text(" ", strip=True)
            match = re.search(r'#\s*[\d,]+\s+in\s+.+', text)
            if match:
                bsr_entries.append(match.group(0).strip())

    return " | ".join(bsr_entries)


def scrape_asin(asin: str) -> dict:
    """Scrape all required data for a single ASIN."""
    html, url = fetch_page_html(asin)
    if html is None:
        return {
            "ASIN": asin,
            "Title": "",
            "Price": "",
            "Seller": "",
            "LowStockMessage": "",
            "BestSellerRank": "",
            "ProductURL": url,
            "Status": "Failed to fetch page",
        }

    soup = BeautifulSoup(html, "html.parser")

    title = parse_title(soup)
    price = parse_price(soup)
    seller = parse_seller(soup)
    low_stock = parse_low_stock(soup)
    bsr = parse_best_seller_rank(soup)

    status = "OK"
    if not title:
        status = "Title missing (blocked or different HTML)"
    if not bsr:
        status += " | BSR missing"

    return {
        "ASIN": asin,
        "Title": title,
        "Price": price,
        "Seller": seller,
        "LowStockMessage": low_stock,
        "BestSellerRank": bsr,
        "ProductURL": url,
        "Status": status,
    }


# --------------------- LIST SCRAPER ---------------------

def scrape_asin_list(asin_list):
    """Take a list of ASIN strings and return DataFrame."""
    results = []

    for asin in asin_list:
        asin = str(asin).strip()
        if not asin:
            continue

        print(f"[SCRAPER] Scraping ASIN {asin} ...")
        result = scrape_asin(asin)
        results.append(result)

        time.sleep(REQUEST_DELAY)

    return pd.DataFrame(results)
