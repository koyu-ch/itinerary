import json
import os
import re
import subprocess
from dataclasses import dataclass, replace
from functools import lru_cache
from html import unescape
from pathlib import Path
from urllib.parse import urlencode, urlsplit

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


def activity_titles(name):
    titles = []
    for part in re.split(r"[（）()／｜]", name):
        part = part.strip()
        if not 3 <= len(part) <= 80 or re.search(r"[\r\n|{}?!！？]", part):
            continue
        trimmed = re.sub(r"^(前往|抵達|參觀|参观|遊覽|游览|造訪|走訪|探訪|漫步於)", "", part).strip()
        trimmed = re.sub(r"(參觀|散步|漫步|打卡|逛街|巡禮|夜景|觀光|拍照|導覽|購物|周邊)$", "", trimmed).strip()
        titles.extend(candidate for candidate in (part, trimmed) if len(candidate) >= 3)
    return list(dict.fromkeys(titles))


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
    user_agent = f"AITravelGuide/1.0 ({contact or 'school itinerary photo export'})"
    try:
        completed = subprocess.run(
            ["curl", "--fail", "--silent", "--max-time", "6", "--max-filesize", str(limit),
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


def commons_info(files):
    if not files:
        return {}
    try:
        query = api_query(
            COMMONS, titles="|".join(f"File:{filename}" for filename in files),
            prop="imageinfo", iiprop="url|extmetadata|mime", iiurlwidth=960, redirects=1,
            iiextmetadatafilter="Artist|LicenseShortName|LicenseUrl",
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
    if parts.scheme != "https" or parts.netloc != "upload.wikimedia.org" or not parts.path.startswith("/wikipedia/commons/"):
        return b""
    data = fetch(url, MAX_PHOTO_BYTES)
    return data if data.startswith((b"\xff\xd8", b"\x89PNG")) or data[8:12] == b"WEBP" else b""


def wikimedia_photo(entry):
    page_id, info = entry
    metadata = info.get("extmetadata", {})
    license_name = metadata.get("LicenseShortName", {}).get("value", "")
    author = " ".join(unescape(re.sub(r"<[^>]*>", " ", metadata.get("Artist", {}).get("value", ""))).split())
    if not re.fullmatch(r"(?:CC BY(?:-SA)? [234]\.\d|CC0(?: 1\.0)?|Public domain)", license_name, re.I):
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
    activities = [(day["day"], activity["name"], day["area"]) for day in plan["days"]
                  for slot in SLOTS for activity in day[slot] if activity["name"] not in skip_names]
    names = {name: activity_titles(name) for _, name, _ in activities}
    local = {name: local_photo(name, f"{trip['destination']} {area}") for _, name, area in activities}
    titles = sorted({title for name in names if not local[name] for title in names[name]})
    by_language = {"zh": [], "en": [], "ko": []}
    for title in titles:
        if re.search(r"[\uac00-\ud7a3]", title):
            by_language["ko"].append(title)
        elif re.search(r"[\u3400-\u9fff]", title):
            by_language["zh"].append(title)
        else:
            by_language["en"].append(title)
    images = {}
    for language, query_titles in by_language.items():
        images.update(wikipedia_images(language, query_titles[:50]))
    info = commons_info(list(dict.fromkeys(images.values()))[:40])
    matches = {
        name: next(((title, images[title]) for title in candidates if title in images and images[title] in info), None)
        for name, candidates in names.items() if not local[name]
    }
    selected_files = list(dict.fromkeys(match[1] for match in matches.values() if match))[:8]
    fetched = {file: wikimedia_photo(info[file]) for file in selected_files}

    by_day = {}
    used = set()
    inventories = [(day, name, local[name]) for day, name, _ in activities]
    for day, name, photo in inventories:
        if not photo and matches.get(name):
            title, filename = matches[name]
            if photo := fetched.get(filename):
                photo = replace(photo, name=title)
        if photo and photo.source not in used and len(by_day.get(day, [])) < 2:
            by_day.setdefault(day, []).append(replace(photo, activity=name))
            used.add(photo.source)
    return by_day
