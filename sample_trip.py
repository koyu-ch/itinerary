from datetime import date, timedelta

from travel_planner import trip_request


def activity(name, arrival, departure, detail):
    return {"name": name, "arrival": arrival, "departure": departure, "detail": detail}


def meal(time, food, location):
    return {"time": time, "food": food, "location": location}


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
