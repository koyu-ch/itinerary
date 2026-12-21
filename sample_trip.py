from copy import deepcopy
from datetime import date, timedelta

from travel_planner import trip_request, validate_plan


def activity(name, arrival, departure, detail):
    return {"name": name, "arrival": arrival, "departure": departure, "detail": detail}


def meal(time, food, location):
    return {"time": time, "food": food, "location": location}


def sydney_reference(trip=None):
    """Restore the four-day itinerary from the traveler's screenshot."""
    if trip is None:
        trip = trip_request(
            "台北", "雪梨", date(2027, 1, 20), 4, 2, "TWD", 65000,
            "", "適中", {},
        )

    def place(name, start, end, detail, image_title=""):
        return {**activity(name, start, end, detail), "image_title": image_title}

    plan = {
        "days": [
            {
                "day": 1, "area": "雪梨", "image_city": "Sydney",
                "morning": [place("搭機從台北前往雪梨", "08:00", "12:30", "國際航班，抵達雪梨金斯福德・史密斯機場。實際航班時間待確認。", "Sydney Airport")],
                "afternoon": [place("飯店辦理入住", "14:00", "15:00", "抵達住宿、辦理入住及放置行李。")],
                "evening": [place("夜景觀賞－雪梨歌劇院與海港大橋", "18:00", "20:30", "步行至歌劇院，欣賞夜景並拍照。", "Sydney Opera House")],
                "meals": {
                    "morning": meal("07:00", "機上餐（含素食選項）", "機上"),
                    "afternoon": meal("13:00", "義大利麵", "雪梨港附近咖啡廳（環形碼頭）"),
                    "evening": meal("19:00", "海鮮餐（龍蝦、牡蠣）", "岩石區海鮮餐廳"),
                },
            },
            {
                "day": 2, "area": "雪梨", "image_city": "Sydney",
                "morning": [place("邦迪海灘漫步", "09:00", "11:30", "沿海灘步行欣賞海岸風景。", "Bondi Beach")],
                "afternoon": [place("雪梨塔觀景台", "12:30", "14:00", "登上觀景台俯瞰城市風景。", "Sydney Tower")],
                "evening": [place("夜市探索－雪梨夜市", "18:00", "20:00", "依當日開放情況選擇市集，品嚐街頭小吃。")],
                "meals": {
                    "morning": meal("08:00", "炒蛋、吐司", "住宿附近"),
                    "afternoon": meal("11:45", "漢堡、薯條", "邦迪海灘周邊"),
                    "evening": meal("18:45", "市集小吃、烤肉", "雪梨市集"),
                },
            },
            {
                "day": 3, "area": "雪梨", "image_city": "Blue Mountains",
                "morning": [place("藍山國家公園一日遊", "08:00", "12:00", "前往藍山欣賞山谷與自然景色。", "Blue Mountains National Park")],
                "afternoon": [place("三藩市河谷酒莊參觀", "13:00", "15:30", "依原圖保留酒莊名稱，實際地點、營業及交通可行性待確認。")],
                "evening": [place("自由時間", "16:00", "20:00", "可依個人喜好安排休息或在附近散步。")],
                "meals": {
                    "morning": meal("07:00", "燕麥、優格、水果", "住宿附近"),
                    "afternoon": meal("12:00", "三明治、濃湯", "藍山或沿途"),
                    "evening": meal("18:30", "牛排或蔬食簡餐", "自由時間所在地"),
                },
            },
            {
                "day": 4, "area": "雪梨", "image_city": "Sydney",
                "morning": [place("自由活動", "09:00", "11:00", "依個人需要安排購物或休息。")],
                "afternoon": [place("前往機場", "12:00", "13:30", "前往機場並辦理登機相關手續。", "Sydney Airport")],
                "evening": [place("搭機從雪梨返回台北", "15:00", "19:30", "依原圖保留時段，實際航班及抵達時間待確認。", "Sydney Airport")],
                "meals": {
                    "morning": meal("08:30", "吐司、咖啡", "住宿附近"),
                    "afternoon": meal("13:30", "三明治或沙拉", "機場餐飲區"),
                    "evening": meal("17:00", "機上套餐", "機上"),
                },
            },
        ],
        "costs": {
            "intercity": _cost("estimate", 20000, 25000, "往返機票估算，含稅"),
            "lodging": _cost("estimate", 12000, 15000, "四晚市中心酒店"),
            "local_transport": _cost("estimate", 4000, 5000, "機場快線、公共交通"),
            "food": _cost("estimate", 8000, 10000, "三餐及小吃"),
            "tickets": _cost("estimate", 2000, 3000, "景點門票、導覽團"),
            "other": _cost("estimate", 2000, 3000, "備用與雜費"),
        },
    }
    plan = validate_plan(plan, trip)
    plan["notes"] = "已還原截圖的活動、起訖時間、第一天三餐及費用粗估。其餘三餐為補充建議；酒莊名稱、住宿晚數及航班時間請再確認。"
    return trip, plan


SYDNEY_REVISION = "安排一個輕鬆的觀光景點"


def sydney_reference_revision(trip, previous):
    """Replay the traveler's recorded first-day afternoon revision."""
    updated = deepcopy(previous)
    updated["days"][0]["afternoon"] = [{
        **activity("輕鬆觀光－雪梨皇家植物園", "14:00", "16:00",
                   "漫步於植物園內，欣賞多樣植物與城市景觀，適合放鬆與拍照。"),
        "image_title": "Royal Botanic Garden, Sydney",
    }]
    updated = validate_plan(updated, trip)
    updated["notes"] = "已還原截圖中的第一天下午修改結果，費用為原圖粗估，實際價格及交通待確認。"
    return updated


def kyoto_example():
    """Return a fixed example with illustrative prices for the website tour."""
    trip = trip_request(
        "台北", "京都", date.today() + timedelta(days=30), 3, 2, "TWD", 30000,
        "散步、歷史景點與咖啡", "適中", {"intercity": 14000, "lodging": 6800},
        must_visits="清水寺", dietary_preferences="想試京都湯豆腐和日式定食",
        restrictions="少換車，晚餐後回住宿", companions="同行者喜歡京都的歷史景點",
    )
    plan = {
        "days": [
            {
                "day": 1, "area": "京都車站",
                "morning": [activity("抵達關西機場", "11:00", "12:00", "預留入境與領取行李的時間。")],
                "afternoon": [activity("前往京都並寄放行李", "13:15", "15:00", "搭城際列車到京都車站。")],
                "evening": [activity("京都車站空中步道", "17:30", "18:15", "傍晚可在車站內散步。")],
                "meals": {
                    "morning": meal("07:30", "飯糰、味噌湯", "出發機場"),
                    "afternoon": meal("12:10", "烏龍麵、天婦羅", "關西機場餐飲區"),
                    "evening": meal("18:30", "豬排定食、高麗菜絲", "京都車站地下街"),
                },
            },
            {
                "day": 2, "area": "東山",
                "morning": [activity("清水寺", "09:00", "11:00", "從東山一帶入場，預留步行上坡時間。")],
                "afternoon": [activity("二年坂與三年坂散步", "13:30", "16:00", "沿街逛店並安排咖啡休息。")],
                "evening": [activity("祇園散步", "17:15", "18:15", "沿白川周邊步行。")],
                "meals": {
                    "morning": meal("07:45", "烤魚、白飯、味噌湯", "住宿附近的日式早餐店"),
                    "afternoon": meal("12:00", "湯豆腐、時蔬與白飯", "清水寺周邊"),
                    "evening": meal("18:30", "烤雞串、親子丼", "祇園周邊"),
                },
            },
            {
                "day": 3, "area": "京都車站至關西機場",
                "morning": [activity("京都車站採買", "09:30", "11:00", "退房後選購伴手禮。")],
                "afternoon": [activity("抵達關西機場並報到", "14:00", "16:30", "依航班時間調整機場報到。")],
                "evening": [],
                "meals": {
                    "morning": meal("08:00", "厚片吐司、水煮蛋、咖啡", "京都車站附近喫茶店"),
                    "afternoon": meal("11:30", "鯖魚便當、綠茶", "京都車站便當店"),
                    "evening": meal("17:30", "雞肉飯或機上套餐", "機場候機區或機上"),
                },
            },
        ],
        "costs": {
            "intercity": _cost("unknown", None, None, ""),
            "lodging": _cost("unknown", None, None, ""),
            "local_transport": _cost("estimate", 1200, 1800, "依市區巴士與短程電車粗估。"),
            "food": _cost("estimate", 4400, 5800, "兩人三天的簡餐、晚餐與咖啡。"),
            "tickets": _cost("estimate", 350, 550, "兩人的寺院門票。"),
            "other": _cost("unknown", None, None, "行李與旅遊保險依實際購買項目確認。"),
        },
        "notes": "示範資料。費用僅供操作預覽。",
    }
    return trip, plan


def indoor_example(plan):
    days = list(plan["days"])
    days[1] = {
        **days[1],
        "afternoon": [activity("京都國立博物館", "13:30", "16:00", "將戶外散步改為室內展覽。")],
    }
    costs = {**plan["costs"], "tickets": _cost("estimate", 720, 1100, "含兩人的寺院及展覽門票。")}
    return {**plan, "days": days, "costs": costs}


def _cost(status, low, high, note):
    return {"status": status, "low": low, "high": high, "note": note}
