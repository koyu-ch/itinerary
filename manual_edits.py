from copy import deepcopy

from travel_planner import LOCAL_TIME, MEALS, SLOTS, PlannerError, validate_plan


def edit_itinerary(trip, previous, day_number, slot, activities, meal):
    """Save a traveler's edits without a model request."""
    updated = deepcopy(previous)
    day = updated["days"][day_number - 1]
    original_activities = day[slot]
    original_meal = day.get("meals", {}).get(slot)
    cleaned_activities = []
    for activity in activities:
        item = {key: value.strip() for key, value in activity.items()}
        if not any(item.values()):
            continue
        if not item["name"]:
            raise PlannerError("請填寫活動名稱。移除既有活動時，請勾選「移除」。")
        if not all(LOCAL_TIME.fullmatch(item[key]) for key in ("arrival", "departure")):
            raise PlannerError(f"「{item['name']}」的抵達和離開時間請用 24 小時制，例如 09:30。")
        for original in original_activities:
            if (item["name"], item.get("detail", "")) == (original["name"], original.get("detail", "")):
                if original.get("image_title"):
                    item["image_title"] = original["image_title"]
                break
        cleaned_activities.append(item)

    cleaned_meal = {key: value.strip() for key, value in meal.items()}
    if any(cleaned_meal.values()):
        if not (LOCAL_TIME.fullmatch(cleaned_meal["time"]) and cleaned_meal["food"] and cleaned_meal["location"]):
            raise PlannerError(f"請填寫{MEALS[slot]}的時間、菜色與地點。若不安排，可留空或勾選移除。")
    else:
        cleaned_meal = None

    day[slot] = cleaned_activities
    meals = day.setdefault("meals", {})
    if cleaned_meal:
        meals[slot] = cleaned_meal
    else:
        meals.pop(slot, None)

    limit = trip["daily_activity_limit"]
    if sum(len(day[period]) for period in SLOTS) > limit:
        raise PlannerError(f"這一天超過目前步調的 {limit} 項活動上限。請先移除一項活動。")
    updated = validate_plan(updated, trip)

    affected = []
    if sorted(item["name"] for item in original_activities) != sorted(item["name"] for item in cleaned_activities):
        affected.extend(("local_transport", "tickets"))
    if any((original_meal or {}).get(field) != (cleaned_meal or {}).get(field) for field in ("food", "location")):
        affected.append("food")
    for category in affected:
        if category not in trip["known_costs"]:
            updated["costs"][category] = {
                "status": "unknown", "low": None, "high": None,
                "note": "手動修改後待確認。",
            }
    return updated
