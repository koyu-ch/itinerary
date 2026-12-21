import os
import re
from datetime import date, timedelta
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from urllib.parse import unquote

from PIL import Image, ImageDraw, ImageFont, ImageOps

from travel_planner import MEALS, SLOTS, budget_summary, meal_label


@lru_cache(maxsize=12)
def guide_font(size, bold=False):
    windows = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    noto = Path("/usr/share/fonts/opentype/noto")
    linux_face = "NotoSansCJK-Bold.ttc" if bold else "NotoSansCJK-Regular.ttc"
    microsoft_face = "msjhbd.ttc" if bold else "msjh.ttc"
    for path, index, variable in (
        (windows / "NotoSansTC-VF.ttf", 0, True),
        (noto / linux_face, 3, False),
        (windows / microsoft_face, 0, False),
        (Path("/System/Library/Fonts/PingFang.ttc"), 0, False),
    ):
        if path.is_file():
            font = ImageFont.truetype(str(path), size=size, index=index)
            if variable:
                font.set_variation_by_axes([700 if bold else 400])
            return font
    raise OSError("找不到繁體中文字型。請安裝 Noto Sans CJK。")


def wrap(text, font, width):
    lines = []
    for paragraph in str(text).splitlines():
        current = ""
        for token in re.findall(r"[A-Za-z0-9][A-Za-z0-9./:’+-]*|.", paragraph):
            if font.getlength(token) > width:
                pieces = token
            else:
                pieces = (token,)
            for piece in pieces:
                candidate = current + piece
                if current and font.getlength(candidate) > width:
                    lines.append(current.rstrip())
                    current = piece.lstrip()
                else:
                    current = candidate.lstrip()
        lines.append(current.rstrip())
    return lines


def draw_lines(draw, x, y, lines, font, color, step):
    for line in lines:
        draw.text((x, y), line, fill=color, font=font, anchor="lt")
        y += step
    return y


COLUMN = 280
GUTTER = 18
MARGIN = 35
PAPER = "#FFF3D7"
CARD = "#FFFCF0"
INK = "#4A2B20"
MUTED = "#76513D"
BORDER = "#A37151"
TERRACOTTA = "#C66542"
FILLS = ("#FFD974", "#FFB087", "#F9C95E", "#CADD9D", "#FFB4A1")
ATLAS = Path(__file__).with_name("assets") / "landmark-stickers.png"
TRAVEL_ATLAS = ATLAS.with_name("travel-stickers.png")
SEOUL_ATLAS = ATLAS.with_name("seoul-stickers.png")
SYDNEY_ATLAS = ATLAS.with_name("sydney-stickers.png")
ACTIVITY_ATLAS = ATLAS.with_name("activity-stickers.png")
LANDMARKS = (
    ("東京鐵塔", "东京铁塔", "東京タワー", "tokyo tower"),
    ("淺草寺", "浅草寺", "淺草觀音寺", "雷門", "senso-ji", "sensō-ji", "kaminarimon"),
    ("東京晴空塔", "晴空塔", "東京スカイツリー", "skytree"),
    ("澀谷十字路口", "涩谷十字路口", "涉谷十字路口", "忠犬八公", "八公銅像", "shibuya crossing"),
    ("清水寺", "kiyomizu-dera", "kiyomizudera"),
    ("大阪城", "osaka castle"),
    ("機場", "机场", "空港", "airport", "搭機", "搭机", "飛往", "飞往", "飛返", "班機", "航班"),
    ("銀座", "ginza"),
    ("仲見世通", "仲見世商店街", "nakamise"),
    ("隅田川", "sumida river"),
    ("芝公園", "shiba park"),
    ("辦理入住", "办理入住", "飯店入住", "酒店入住", "寄放行李", "退房",
     "check-in", "check in", "check-out", "check out"),
    ("景福宮", "景福宫", "gyeongbokgung", "경복궁"),
    ("北村韓屋", "北村韩屋", "bukchon", "북촌한옥마을", "북촌"),
    ("南山塔", "南山首爾塔", "南山首尔塔", "首爾塔", "首尔塔", "n seoul tower", "namsan tower", "n서울타워", "남산서울타워"),
    ("明洞", "myeongdong", "myeong-dong", "명동"),
    ("東大門設計廣場", "东大门设计广场", "dongdaemun design plaza", "동대문디자인플라자", "ddp"),
    ("清溪川", "cheonggyecheon", "청계천"),
    ("雪梨歌劇院", "悉尼歌劇院", "悉尼歌剧院", "sydney opera house"),
    ("藍山", "蓝山", "三姐妹峰", "三姊妹峰", "blue mountains", "three sisters", "echo point"),
    ("岩石區", "岩石区", "岩石地區", "the rocks"),
    ("雪梨塔", "悉尼塔", "sydney tower", "centrepoint tower"),
    ("邦迪海灘", "邦迪海滩", "邦代海灘", "邦代海滩", "bondi beach", "bondi"),
    ("雪梨港", "悉尼港", "海港大橋", "海港大桥", "海港夜景", "海港遊船", "海港游船",
     "sydney harbour", "sydney harbor"),
)


def atlas_for(index):
    return (ATLAS, TRAVEL_ATLAS, SEOUL_ATLAS, SYDNEY_ATLAS)[index // 6]


def landmark_index(name, location, detail="", image_title=""):
    sydney = re.search(r"雪梨|悉尼|sydney|藍山|蓝山|blue mountains", location, re.I)
    for text in (name, image_title):
        for index, aliases in enumerate(LANDMARKS):
            if not atlas_for(index).is_file():
                continue
            if index == 4 and not re.search(r"京都|kyoto|東山", location, re.I):
                continue
            if index >= 18 and not sydney:
                continue
            if any(alias in text.casefold() for alias in aliases):
                return index
    if sydney and SYDNEY_ATLAS.is_file():
        for index, aliases in enumerate(LANDMARKS[18:], start=18):
            if any(alias in detail.casefold() for alias in aliases):
                return index
    return None


def illustrated_activity_names(trip, plan):
    return {
        item["name"] for day in plan["days"] for slot in SLOTS for item in day[slot]
        if landmark_index(item["name"], f"{trip['destination']} {day['area']}",
                          item.get("detail", ""), item.get("image_title", "")) not in (None, 6, 11)
    }


@lru_cache(maxsize=24)
def sticker(index):
    asset = atlas_for(index)
    if not asset.is_file():
        return None
    with Image.open(asset) as sheet:
        cell_w, cell_h = sheet.width // 3, sheet.height // 2
        cell = index % 6
        x, y = (cell % 3) * cell_w, (cell // 3) * cell_h
        bounds = (x, y, x + cell_w, y + cell_h)
        if asset == SYDNEY_ATLAS:
            # This atlas has a slightly higher row and offset lower-row gaps.
            columns = (0, 512, 1024, 1536) if cell < 3 else (0, 490, 1012, 1536)
            row = (0, 495) if cell < 3 else (495, 1024)
            bounds = (columns[cell % 3], row[0], columns[cell % 3 + 1], row[1])
        cell = sheet.crop(bounds).convert("RGBA")
    bounds = cell.getchannel("A").getbbox()
    return ImageOps.contain(cell.crop(bounds), (COLUMN - 28, 140)) if bounds else None


ACTIVITY_TYPES = (
    (r"博物館|博物馆|美術館|美术馆|展覽|展览|藝廊|艺术|寺|廟|教堂|宮殿|古蹟|城堡|museum|gallery|temple|church|palace|castle|cathedral", 0),
    (r"公園|公园|山|森林|花園|花园|動物園|动物园|徒步|步道|park|mountain|garden|hike|trail|nature|hill|zoo", 1),
    (r"海灘|海滩|海邊|海边|海港|港口|湖|瀑布|船遊|遊船|河畔|beach|ocean|lake|ferry|harbou?r|coast|river|waterfront|bridge", 2),
    (r"購物|购物|商場|商场|市場|市场|夜市|逛街|百貨|百货|shopping|market|mall", 3),
    (r"咖啡|美食|早餐|午餐|晚餐|餐廳|餐厅|餐飲|cafe|coffee|food|restaurant|meal", 4),
    (r"車站|车站|搭乘|搭車|搭车|地鐵|地铁|火車|火车|巴士|高鐵|高铁|前往|返回|回到|train|bus|station|transit", 5),
    (r"自由|休息|休閒|休闲|放鬆|放松|free time|relax|leisure", 6),
)


@lru_cache(maxsize=8)
def activity_sticker(index):
    if not ACTIVITY_ATLAS.is_file():
        return sticker(11)
    with Image.open(ACTIVITY_ATLAS) as sheet:
        # The generated stickers are separated by wide horizontal gaps.
        columns = (0, 393, 764, 1124, 1536) if index < 4 else (0, 382, 750, 1118, 1536)
        row = (0, 512) if index < 4 else (512, 1024)
        crop = sheet.crop((columns[index % 4], row[0], columns[index % 4 + 1], row[1])).convert("RGBA")
    bounds = crop.getchannel("A").getbbox()
    return ImageOps.contain(crop.crop(bounds), (COLUMN - 48, 110)) if bounds else sticker(11)


def generic_activity_art(item):
    for text in (item["name"], item.get("detail", "")):
        for pattern, index in ACTIVITY_TYPES:
            if re.search(pattern, text, re.I):
                return activity_sticker(index)
    return activity_sticker(7)


def text_centered(draw, y, lines, font, color, step, width):
    for line in lines:
        draw.text((width // 2, y), line, font=font, fill=color, anchor="mt")
        y += step
    return y


def arrow(draw, x, y, horizontal=False):
    if horizontal:
        draw.line((x - 7, y, x + 5, y), fill=TERRACOTTA, width=2)
        draw.polygon([(x + 8, y), (x + 2, y - 5), (x + 2, y + 5)], fill=TERRACOTTA)
        return
    for offset in (0, 5, 10):
        draw.ellipse((x - 1, y + offset, x + 1, y + offset + 2), fill=TERRACOTTA)
    draw.polygon([(x, y + 20), (x - 4, y + 14), (x + 4, y + 14)], fill=TERRACOTTA)


def small_photo(photo):
    if not photo:
        return None
    try:
        with Image.open(BytesIO(photo.data)) as source:
            if source.width * source.height <= 30_000_000:
                return ImageOps.contain(ImageOps.exif_transpose(source).convert("RGB"), (COLUMN - 38, 130))
    except (OSError, ValueError, Image.DecompressionBombError):
        pass
    return None


def day_card(trip, day, start, photos):
    text_font, body_font, tiny_font = guide_font(22, True), guide_font(17), guide_font(14)
    text_width = COLUMN - 30
    location = f"{trip['destination']} {day['area']}"
    photos_by_activity = {photo.activity or photo.name: photo for photo in photos if not photo.region}
    region_photo = next((photo for photo in photos if photo.region), None)
    region_art = small_photo(region_photo)
    region_label = wrap(f"地區參考照｜{region_photo.name}", body_font, text_width) if region_art else []
    region_credit = wrap(f"{region_photo.author or region_photo.name} · {region_photo.license}", tiny_font, text_width) if region_art else []
    steps = []
    for period in SLOTS:
        for item in day[period]:
            index = landmark_index(item["name"], location, item.get("detail", ""), item.get("image_title", ""))
            artwork = sticker(index) if index not in (None, 6, 11) else None
            photo = photos_by_activity.get(item["name"]) if artwork is None else None
            photo_art = small_photo(photo)
            if artwork is None:
                artwork = photo_art
            generic = artwork is None
            if generic:
                artwork = sticker(index) if index in (6, 11) else generic_activity_art(item)
            caption = wrap(item["name"], text_font, text_width)
            detail = wrap(item.get("detail", ""), body_font, text_width)
            time = f"{item['arrival']}–{item['departure']}" if item.get("arrival") and item.get("departure") else SLOTS[period]
            if generic:
                credit = ["活動示意圖"]
            elif photo and photo_art is not None:
                credit = wrap(f"{photo.author or photo.name} · {photo.license}", tiny_font, text_width)
            else:
                credit = []
            steps.append((artwork, caption, time, detail, credit))
    meals = [
        (label, wrap(meal_label(day["meals"][slot]), body_font, text_width - 32))
        for slot, label in MEALS.items() if day.get("meals", {}).get(slot)
    ]
    area = wrap(day["area"], body_font, text_width)
    header_end = 87 + len(area) * 24
    if region_art:
        header_end += region_art.height + 14 + len(region_label) * 24 + len(region_credit) * 19
    step_height = sum((art.height + 10 if art else 0) + len(caption) * 28 + 22
                      + len(detail) * 24 + len(credit) * 19 + 10
                      for art, caption, _, detail, credit in steps)
    meals_height = sum(max(24, len(lines) * 24) + 7 for _, lines in meals)
    height = header_end + max(35, step_height + max(0, len(steps) - 1) * 24) + meals_height + (65 if meals else 23)

    canvas = Image.new("RGBA", (COLUMN, height))
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle((1, 24, COLUMN - 2, height - 2), radius=19, fill=CARD, outline=BORDER, width=2)
    draw.rounded_rectangle((68, 6, COLUMN - 68, 52), radius=21, fill=FILLS[(day["day"] - 1) % len(FILLS)],
                           outline=BORDER, width=2)
    draw.text((COLUMN // 2, 16), f"DAY {day['day']}", font=guide_font(25, True), fill=INK, anchor="mt")
    formatted_date = start + timedelta(days=day["day"] - 1)
    draw.text((COLUMN // 2, 62), f"{formatted_date:%m/%d}", font=guide_font(17, True), fill=TERRACOTTA, anchor="mt")
    text_centered(draw, 85, area, body_font, MUTED, 24, COLUMN)
    if region_art:
        region_y = 87 + len(area) * 24
        canvas.paste(region_art, ((COLUMN - region_art.width) // 2, region_y))
        region_y += region_art.height + 6
        region_y = text_centered(draw, region_y, region_label, body_font, INK, 24, COLUMN)
        text_centered(draw, region_y, region_credit, tiny_font, MUTED, 19, COLUMN)
    y = header_end
    for step_index, (artwork, caption, time, detail, credit) in enumerate(steps):
        if step_index:
            arrow(draw, COLUMN // 2, y)
            y += 24
        if artwork:
            origin = ((COLUMN - artwork.width) // 2, y)
            if artwork.mode == "RGBA":
                canvas.alpha_composite(artwork, origin)
            else:
                canvas.paste(artwork, origin)
            y += artwork.height + 10
        y = text_centered(draw, y, caption, text_font, INK, 28, COLUMN)
        y = text_centered(draw, y, [time], body_font, TERRACOTTA, 22, COLUMN)
        y = draw_lines(draw, 15, y, detail, body_font, MUTED, 24)
        y = text_centered(draw, y, credit, tiny_font, MUTED, 19, COLUMN) + 10
    if not steps:
        y = text_centered(draw, y, ["自由時間"], text_font, INK, 32, COLUMN)
    if meals:
        draw.line((16, y + 6, COLUMN - 16, y + 6), fill="#E3C4A4", width=2)
        draw.text((15, y + 17), "三餐", font=guide_font(18, True), fill=TERRACOTTA, anchor="lt")
        y += 45
        for label, lines in meals:
            draw.text((15, y), label, font=guide_font(16, True), fill=INK, anchor="lt")
            y = draw_lines(draw, 52, y, lines, body_font, MUTED, 24) + 7
    return canvas


def header(trip, start, end, width):
    title = f"{trip['destination']} {trip['days']} 天旅遊行程"
    title_font = guide_font(46 if len(title) < 24 else 36, True)
    titles = wrap(title, title_font, width - (350 if width > 900 else 170))
    title_step = title_font.size + 12
    ribbon_height = title_step * len(titles) + 26
    meta_font = guide_font(20)
    dates = f"{start:%Y/%m/%d}" if start == end else f"{start:%Y/%m/%d} — {end:%Y/%m/%d}"
    byline = wrap(f"{dates} · 從 {trip['origin']} 出發 · {trip['people']} 人", meta_font, width - 60)
    height = 67 + ribbon_height + len(byline) * 28
    canvas = Image.new("RGB", (width, height), PAPER)
    draw = ImageDraw.Draw(canvas)
    half = min((width - 90) // 2, max(205, int(max(title_font.getlength(line) for line in titles) / 2) + 30))
    left, right, bottom = width // 2 - half, width // 2 + half, 18 + ribbon_height
    for edge, direction in ((left, -1), (right, 1)):
        draw.polygon([(edge, 32), (edge + 36 * direction, 32), (edge + 23 * direction, 52),
                      (edge + 36 * direction, 72), (edge, 72)], fill="#F39669", outline=BORDER)
    draw.rounded_rectangle((left, 18, right, bottom), radius=16, fill="#FFB18B", outline=BORDER, width=2)
    text_centered(draw, 32, titles, title_font, INK, title_step, width)
    text_centered(draw, bottom + 14, byline, meta_font, MUTED, 28, width)
    for x, y, color in [(27, 32, "#D67350"), (46, 81, "#DFAB51"), (width - 37, 28, "#79A267"), (width - 30, 78, "#E39775")]:
        draw.polygon([(x, y - 8), (x + 4, y - 3), (x + 9, y), (x + 4, y + 3),
                      (x, y + 8), (x - 4, y + 3), (x - 9, y), (x - 4, y - 3)], fill=color)
    if width > 900 and (luggage := sticker(11)):
        luggage = ImageOps.contain(luggage, (104, 104))
        canvas.paste(luggage, (width - 156, 15), luggage)
        for index, color in enumerate(FILLS):
            x = 32 + index * 25
            draw.polygon([(x, 9 + index * 4), (x + 21, 13 + index * 4), (x + 7, 31 + index * 4)],
                         fill=color, outline=BORDER)
    return canvas


def footer(trip, plan, photos_by_day, width):
    summary = budget_summary(trip, plan)
    currency = trip["currency"]
    totals = f"{summary['low']:,.0f}" if summary["low"] == summary["high"] else f"{summary['low']:,.0f}–{summary['high']:,.0f}"
    known_total = f"{currency} {totals}" if any(row[2] is not None for row in summary["rows"]) else "待確認"
    regular = guide_font(16)
    lines = wrap(f"全團預算 {currency} {trip['budget']:,.0f} · 已知與粗估 {known_total} · {summary['status']}", regular, width - 38)
    if summary["pending"]:
        lines.extend(wrap("待確認費用：" + "、".join(summary["pending"]), regular, width - 38))
    reminder = "時間為當地預計安排，營業時間、班次與費用請在出發前確認。地標與活動插畫為示意，地區參考照已標示。"
    lines.extend(wrap(reminder, regular, width - 38))
    credited = set()
    for photos in photos_by_day.values():
        for photo in photos:
            if photo.source in credited:
                continue
            credited.add(photo.source)
            lines.extend(wrap(f"{photo.name} · {photo.author or 'Wikimedia Commons'} · {photo.license} · "
                              f"{unquote(photo.source.removeprefix('https://'))}", regular, width - 38))
    panel = Image.new("RGB", (width, 24 + len(lines) * 25), PAPER)
    draw = ImageDraw.Draw(panel)
    draw.line((14, 0, width - 14, 0), fill="#D7AA7D", width=2)
    draw_lines(draw, 19, 15, lines, regular, MUTED, 25)
    return panel


def render_travel_guide(trip, plan, photos_by_day=None):
    photos_by_day = photos_by_day or {}
    start = date.fromisoformat(trip["departure"])
    end = start + timedelta(days=trip["days"] - 1)
    cards = [day_card(trip, day, start, photos_by_day.get(day["day"], [])) for day in plan["days"]]
    rows = [cards[index:index + 5] for index in range(0, len(cards), 5)]
    row_heights = [max(card.height for card in row) for row in rows]
    width = max(2, min(len(cards), 5)) * (COLUMN + GUTTER) - GUTTER
    top, bottom = header(trip, start, end, width), footer(trip, plan, photos_by_day, width)
    height = 2 * MARGIN + top.height + sum(row_heights) + GUTTER * len(rows) + bottom.height
    poster = Image.new("RGB", (width + 2 * MARGIN, height), PAPER)
    draw = ImageDraw.Draw(poster)
    draw.rounded_rectangle((13, 13, poster.width - 14, poster.height - 14), radius=20, outline=BORDER, width=2)
    poster.paste(top, (MARGIN, MARGIN))
    y = MARGIN + top.height
    for row, row_height in zip(rows, row_heights):
        x = (poster.width - (len(row) * (COLUMN + GUTTER) - GUTTER)) // 2
        for index, card in enumerate(row):
            poster.paste(card, (x, y), card)
            x += COLUMN + GUTTER
            if index + 1 < len(row):
                arrow(draw, x - GUTTER // 2, y + min(row_height // 2, 230), horizontal=True)
        y += row_height + GUTTER
    poster.paste(bottom, (MARGIN, y))
    output = BytesIO()
    poster.save(output, "PNG")
    return output.getvalue()
