import json
import os
import re
import subprocess
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from functools import lru_cache
from html import unescape
from itertools import zip_longest
from pathlib import Path
from urllib.parse import unquote, urlencode, urlsplit

from travel_planner import SLOTS


COMMONS = "https://commons.wikimedia.org"
ASSETS = Path(__file__).with_name("assets")
MAX_PHOTO_BYTES = 4_000_000

# Verified CC0 photos provide coverage for the app's demonstration destinations.
LOCAL_PHOTOS = (
    (("東京鐵塔", "东京铁塔", "東京タワー", "tokyo tower"), "東京鐵塔", "tokyo-tower.jpg",
     "Harry Wang", "Tokyo_Tower_at_nighttime.jpg"),
    (("清水寺", "kiyomizu-dera", "kiyomizudera"), "清水寺", "kiyomizu-dera.jpg",
     "Bernard Spragg. NZ", "Kiyomizu-dera_Temple.Kyoto._Japan_(50361443956).jpg"),
    (("大阪城", "osaka castle"), "大阪城", "osaka-castle.jpg",
     "くるくるすうがく", "日本庭園から望む大阪城.jpg"),
)


@dataclass(frozen=True)
class LandmarkPhoto:
    name: str
    data: bytes
    author: str
    license: str
    source: str
    activity: str = ""
    region: bool = False


def activity_titles(name, image_title="", detail=""):
    titles = []
    parts = re.split(r"[（）()／｜]", image_title) + re.split(r"[（）()／｜]", name)
    for clause in re.split(r"[，。；、]", detail):
        if re.search(r"(博物館|美術館|國家公園|購物中心|海灘|海灘公園|廣場|觀景台|老街|古城|市場|寺廟)$", clause.strip()):
            parts.append(clause)
    for part in parts:
        part = part.strip()
        minimum = 2 if re.search(r"[\u3400-\u9fff\uac00-\ud7a3]", part) else 3
        if not minimum <= len(part) <= 80 or re.search(r"[\r\n|{}?!！？]", part):
            continue
        trimmed = re.sub(r"^(?:(?:前往|抵達|返回|回到|參觀|参观|遊覽|游览|造訪|走訪|探訪|漫步於|逛逛|逛)\s*)+", "", part).strip()
        trimmed = re.sub(r"(?:(?:一日遊|一日游|參觀|散步|漫步|徒步|打卡|逛街|巡禮|夜景|觀光|拍照|導覽|購物|周邊|夜遊)\s*)+$", "", trimmed).strip()
        titles.extend(candidate for candidate in (trimmed, part) if len(candidate) >= minimum)
    # Traditional Chinese names used by older Sydney itinerary results.
    if any("皮特街購物中心" in title or "皮特街購物商場" in title for title in titles):
        titles.append("Pitt Street Mall")
    if any(title in ("雪梨市區", "悉尼市區", "悉尼市区", "雪梨") for title in titles):
        titles.append("Sydney")
    return list(dict.fromkeys(titles))


def wiki_language(title):
    for pattern, language in (
        (r"[\uac00-\ud7a3]", "ko"), (r"[\u3040-\u30ff]", "ja"),
        (r"[\u3400-\u9fff]", "zh"), (r"[\u0e00-\u0e7f]", "th"),
        (r"[\u0400-\u04ff]", "ru"), (r"[\u0600-\u06ff]", "ar"),
        (r"[\u0900-\u097f]", "hi"),
    ):
        if re.search(pattern, title):
            return language
    return "en"


def local_photo(name, location):
    for aliases, title, filename, author, source in LOCAL_PHOTOS:
        if title == "清水寺" and not re.search(r"京都|kyoto|東山", location, re.I):
            continue
        if any(alias in name.casefold() for alias in aliases):
            file = ASSETS / filename
            if file.is_file():
                return LandmarkPhoto(title, file.read_bytes(), author, "CC0 1.0", f"{COMMONS}/wiki/File:{source}")
    return None


def fetch(url, limit):
    contact = os.environ.get("WIKIMEDIA_CONTACT", "").strip()
    user_agent = f"AITravelGuide/1.1 ({contact or 'https://github.com/koyu-ch/itinerary'})"
    try:
        completed = subprocess.run(
            ["curl", "--fail", "--silent", "--location", "--max-redirs", "2", "--proto-redir", "=https",
             "--max-time", "6", "--max-filesize", str(limit),
             "--user-agent", user_agent, "--", url],
            capture_output=True, check=True, timeout=8,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (subprocess.SubprocessError, OSError):
        return b""
    return completed.stdout if len(completed.stdout) <= limit else b""


@lru_cache(maxsize=48)
def api_query(base, **params):
    url = f"{base}/w/api.php?" + urlencode({"action": "query", "format": "json", "formatversion": 2, **params})
    return json.loads(fetch(url, 1_200_000)).get("query", {})


def wikipedia_images(language, titles):
    if not titles:
        return {}
    try:
        query = api_query(
            f"https://{language}.wikipedia.org", titles="|".join(titles), redirects=1,
            converttitles=1, prop="pageimages|pageprops|coordinates", piprop="name", pilicense="free",
        )
    except (OSError, ValueError):
        return {}
    aliases = {item["from"]: item["to"] for group in ("normalized", "converted", "redirects")
               for item in query.get(group, [])}
    pages = {
        page["title"]: page["pageimage"] for page in query.get("pages", [])
        if page.get("pageimage") and page.get("coordinates") and "disambiguation" not in page.get("pageprops", {})
        and page["pageimage"].lower().endswith((".jpg", ".jpeg", ".png", ".webp"))
    }
    matches = {}
    for title in titles:
        resolved = title
        for _ in range(5):
            if resolved not in aliases:
                break
            resolved = aliases[resolved]
        if resolved in pages:
            matches[title] = pages[resolved]
    return matches


def compact_text(value):
    value = unescape(re.sub(r"<[^>]*>", " ", value))
    return "".join(char for char in unicodedata.normalize("NFKD", value.casefold()) if char.isalnum())


def commons_search_photo(title, city):
    """Find a named landmark in context when its encyclopedia page has no usable image."""
    target = compact_text(title)
    if len(target) < 2 or not city:
        return None
    # Quoted search phrases prevent broad matches to unrelated file descriptions.
    title = title.replace('"', " ").strip()
    city = city.replace('"', " ").strip()
    try:
        query = api_query(
            COMMONS, generator="search", gsrnamespace=6, gsrlimit=6,
            gsrsearch=f'"{title}" "{city}" filetype:bitmap',
            prop="imageinfo", iiprop="url|extmetadata|mime", iiurlwidth=640,
            iiextmetadatafilter="Artist|LicenseShortName|LicenseUrl|ImageDescription",
        )
    except (OSError, ValueError):
        query = {}
    pages = sorted(query.get("pages", []), key=lambda page: page.get("index", 999))
    for page in pages:
        filename = page.get("title", "")
        if not filename.lower().endswith((".jpg", ".jpeg", ".png", ".webp")) or not page.get("imageinfo"):
            continue
        if re.search(r"\b(map|flag|logo|diagram|floor plan|coat of arms)\b", filename, re.I):
            continue
        image_info = page["imageinfo"][0]
        description = image_info.get("extmetadata", {}).get("ImageDescription", {}).get("value", "")
        if target not in compact_text(filename + " " + description):
            continue
        photo = wikimedia_photo((page["pageid"], image_info))
        if photo:
            return replace(photo, name=title)
    # Commons categories provide alternative photos even when the main article image
    # has a license outside the ones the guide can display.
    category_names = (f"{title} ({city})", title) if city.casefold() not in title.casefold() else (title,)
    for category in category_names:
        try:
            members = api_query(
                COMMONS, list="categorymembers", cmtitle=f"Category:{category}",
                cmtype="file", cmlimit=16,
            ).get("categorymembers", [])
        except (OSError, ValueError):
            continue
        files = [member["title"].removeprefix("File:") for member in members
                 if member.get("title", "").lower().endswith((".jpg", ".jpeg"))]
        if not files:
            continue
        info = commons_info(files)
        for filename in files:
            if filename not in info:
                continue
            entry = info[filename]
            description = entry[1].get("extmetadata", {}).get("ImageDescription", {}).get("value", "")
            if category == title and compact_text(city) not in compact_text(title + " " + filename + " " + description):
                continue
            if photo := wikimedia_photo(entry):
                return replace(photo, name=title)
    return None


def commons_info(files):
    if not files:
        return {}
    try:
        query = api_query(
            COMMONS, titles="|".join(f"File:{filename}" for filename in files),
            prop="imageinfo", iiprop="url|extmetadata|mime", iiurlwidth=960, redirects=1,
            iiextmetadatafilter="Artist|LicenseShortName|LicenseUrl|ImageDescription",
        )
    except (OSError, ValueError):
        return {}
    records = {
        page["title"]: (page["pageid"], page["imageinfo"][0]) for page in query.get("pages", [])
        if page.get("pageid") and page.get("imageinfo")
    }
    for item in query.get("redirects", []) + query.get("normalized", []):
        if item["to"] in records:
            records[item["from"]] = records[item["to"]]
    return {key.removeprefix("File:"): value for key, value in records.items()}


@lru_cache(maxsize=32)
def image_bytes(url):
    parts = urlsplit(url)
    if (parts.scheme != "https" or parts.netloc not in ("upload.wikimedia.org", "thumb.wikimedia.org")
            or not parts.path.startswith("/wikipedia/commons/")):
        return b""
    data = fetch(url, MAX_PHOTO_BYTES)
    return data if data.startswith((b"\xff\xd8", b"\x89PNG")) or data[8:12] == b"WEBP" else b""


def wikimedia_photo(entry):
    page_id, info = entry
    filename = unquote(urlsplit(info.get("url", "")).path.rsplit("/", 1)[-1]).replace("_", " ")
    if re.search(r"\b(map|flag|logo|diagram|floor plan|illustration|abstract|coat of arms|icon|poster|postcard|painting|engraving)\b", filename, re.I):
        return None
    metadata = info.get("extmetadata", {})
    license_name = metadata.get("LicenseShortName", {}).get("value", "")
    author = " ".join(unescape(re.sub(r"<[^>]*>", " ", metadata.get("Artist", {}).get("value", ""))).split())
    if not re.fullmatch(r"(?:CC BY(?:-SA)? [1234]\.\d|CC0(?: 1\.0)?|Public domain)", license_name, re.I):
        return None
    if license_name.upper().startswith("CC BY") and not author:
        return None
    for url in dict.fromkeys((info.get("thumburl"), info.get("url"))):
        if not url:
            continue
        try:
            data = image_bytes(url)
        except (OSError, ValueError):
            continue
        if data:
            return LandmarkPhoto("", data, author, license_name, f"{COMMONS}/?curid={page_id}")
    return None


def find_landmark_photos(trip, plan, skip_names=()):
    activities = [(day["day"], activity, day["area"]) for day in plan["days"]
                  for slot in SLOTS for activity in day[slot] if activity["name"] not in skip_names
                  and not re.match(r"\s*(自由時間|自由活动|自由活動|自由时间|free time)", activity["name"], re.I)]
    names = {(day, item["name"]): activity_titles(item["name"], item.get("image_title", ""), item.get("detail", ""))
             for day, item, _ in activities}
    local = {(day, item["name"]): local_photo(item["name"], f"{trip['destination']} {area}")
             for day, item, area in activities}
    titles = sorted({title for key in names if not local[key] for title in names[key]})
    by_language = {}
    for title in titles:
        by_language.setdefault(wiki_language(title), []).append(title)
    images = {}
    for language, query_titles in by_language.items():
        for start in range(0, len(query_titles), 25):
            images.update(wikipedia_images(language, query_titles[start:start + 25]))
    files = list(dict.fromkeys(images.values()))
    info = {}
    for start in range(0, len(files), 25):
        info.update(commons_info(files[start:start + 25]))
    matches = {
        key: [(title, images[title]) for title in candidates if title in images and images[title] in info]
        for key, candidates in names.items() if not local[key]
    }
    selected_files = list(dict.fromkeys(match[0][1] for match in matches.values() if match))
    with ThreadPoolExecutor(max_workers=3) as pool:
        fetched = dict(zip(selected_files, pool.map(wikimedia_photo, (info[file] for file in selected_files))))

    by_day = {}
    unresolved = {}
    day_cities = {day["day"]: day.get("image_city") or day["area"] or trip["destination"] for day in plan["days"]}
    for day, item, _ in activities:
        name = item["name"]
        key = (day, name)
        photo = local[key]
        if not photo:
            for title, filename in matches.get(key, []):
                if filename not in fetched:
                    fetched[filename] = wikimedia_photo(info[filename])
                if photo := fetched[filename]:
                    photo = replace(photo, name=title)
                    break
        if photo:
            by_day.setdefault(day, []).append(replace(photo, activity=name))
        else:
            hint = item.get("image_title", "").strip()
            if not hint and names[key]:
                hint = names[key][0]
                if re.search(r"自由|入住|退房|回程|休息|早餐|午餐|晚餐|飛往|返回|回到|市區|購物|free time|check.?in|check.?out", hint, re.I):
                    hint = ""
            if hint:
                unresolved[key] = (hint, day_cities[day])

    # Search missing named places with their city context, covering each day before extra activities.
    daily_searches = [[key for key in unresolved if key[0] == day["day"]] for day in plan["days"]]
    pending = [key for round_of_searches in zip_longest(*daily_searches)
               for key in round_of_searches if key is not None]
    searches = list(dict.fromkeys(unresolved[key] for key in pending))[:24]
    with ThreadPoolExecutor(max_workers=3) as pool:
        discovered = dict(zip(searches, pool.map(lambda query: commons_search_photo(*query), searches)))
    for key, query in unresolved.items():
        if photo := discovered.get(query):
            by_day.setdefault(key[0], []).append(replace(photo, activity=key[1]))

    # An explicitly labeled city/area image gives context when the day has no named-place photo.
    for day in plan["days"]:
        number = day["day"]
        if by_day.get(number) or any(item["name"] in skip_names for slot in SLOTS for item in day[slot]):
            continue
        for region in dict.fromkeys((day_cities[number], day["area"], trip["destination"])):
            if not region:
                continue
            match = wikipedia_images(wiki_language(region), [region]).get(region)
            if match and (entry := commons_info([match]).get(match)):
                if photo := wikimedia_photo(entry):
                    by_day.setdefault(number, []).append(replace(photo, name=region, region=True))
                    break
    return by_day
