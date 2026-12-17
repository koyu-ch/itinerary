"""Retrieve reference accommodation rates through Agoda Affiliate Lite."""

import gzip
import json
import math
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class LodgingPriceError(Exception):
    pass


AGODA_CITY_IDS = {
    **dict.fromkeys(("首爾", "首尔", "서울", "seoul", "韓國首爾", "韓國 首爾", "seoul, south korea"), 14690),
    **dict.fromkeys(("東京", "东京", "tokyo"), 5085),
    **dict.fromkeys(("大阪", "osaka"), 9590),
    **dict.fromkeys(("曼谷", "bangkok"), 9395),
    **dict.fromkeys(("新加坡", "singapore"), 4064),
}


def resolve_agoda_city(destination, overrides=""):
    try:
        configured = json.loads(overrides) if overrides else {}
    except ValueError:
        configured = {}
    cities = dict(AGODA_CITY_IDS)
    if isinstance(configured, dict):
        cities.update({
            name.strip().casefold(): city_id for name, city_id in configured.items()
            if type(city_id) is int and city_id > 0
        })
    return cities.get(destination.strip().casefold())


def agoda_search_link(destination, city_id, check_in, check_out, adults, currency):
    params = {
        "textToSearch": destination,
        "checkIn": check_in.isoformat(),
        "checkOut": check_out.isoformat(),
        "los": (check_out - check_in).days,
        "adults": adults,
        "children": 0,
        "rooms": 1,
        "currencyCode": currency,
        "priceCur": currency,
    }
    if city_id:
        params["city"] = city_id
        return "https://www.agoda.com/search?" + urlencode(params)
    return "https://www.agoda.com/?" + urlencode(params)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def agoda_https_url(url):
    if not isinstance(url, str):
        return False
    try:
        parts = urlsplit(url)
        host = parts.hostname or ""
        return (
            parts.scheme == "https" and not parts.username and not parts.password
            and (host == "agoda.com" or host.endswith(".agoda.com"))
        )
    except ValueError:
        return False


def search_agoda_rates(endpoint, site_id, api_key, *, city_id, check_in, check_out, adults, currency):
    if not agoda_https_url(endpoint) or not site_id or not api_key:
        raise LodgingPriceError("請設定 Agoda 合作夥伴提供的 HTTPS 端點與憑證。")
    if city_id < 1 or adults < 1 or check_out <= check_in:
        raise LodgingPriceError("請確認城市代碼、人數及入住與退房日期。")
    currency = currency.strip().upper()
    if len(currency) != 3 or not currency.isascii() or not currency.isalpha():
        raise LodgingPriceError("請填三碼幣別，例如 TWD。")

    payload = {
        "criteria": {
            "cityId": city_id,
            "checkInDate": check_in.isoformat(),
            "checkOutDate": check_out.isoformat(),
            "additional": {
                "currency": currency,
                "language": "en-us",
                "occupancy": {"numberOfAdult": adults, "numberOfChildren": 0},
                "sortBy": "PriceAsc",
                "maxResult": 5,
            },
        },
    }
    request = Request(endpoint, data=json.dumps(payload).encode("utf-8"), headers={
        "Authorization": f"{site_id}:{api_key}",
        "Content-Type": "application/json",
        "Accept-Encoding": "gzip",
    })
    try:
        with build_opener(NoRedirect()).open(request, timeout=12) as response:
            if response.status == 204:
                return []
            body = response.read()
            if response.headers.get("Content-Encoding", "").lower() == "gzip":
                body = gzip.decompress(body)
            result = json.loads(body)
    except HTTPError as error:
        raise LodgingPriceError(f"Agoda 查價暫時無法完成（HTTP {error.code}）。") from None
    except (URLError, OSError, ValueError, EOFError):
        raise LodgingPriceError("Agoda 查價連線或回應發生問題，請稍後再試。") from None

    if not isinstance(result, dict) or not isinstance(result.get("results"), list):
        error = result.get("error") if isinstance(result, dict) else None
        if isinstance(error, dict) and str(error.get("id")) == "911":
            return []
        raise LodgingPriceError("Agoda 未回傳可用的報價資料。")

    rows = []
    for item in result["results"]:
        if not isinstance(item, dict) or item.get("currency") != currency:
            continue
        name, rate = item.get("hotelName"), item.get("dailyRate")
        if not isinstance(name, str) or not name.strip():
            continue
        if type(rate) not in (float, int) or not math.isfinite(rate) or rate < 0:
            continue
        link = item.get("landingURL")
        rows.append({
            "飯店": name.strip(),
            "幣別": currency,
            "每晚參考房價": rate,
            "Agoda": link if agoda_https_url(link) else None,
        })
    return sorted(rows, key=lambda row: row["每晚參考房價"])
