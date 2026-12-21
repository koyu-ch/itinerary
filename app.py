import os
import json
from copy import deepcopy
from datetime import date, timedelta

import streamlit as st

from manual_edits import edit_itinerary
from landmark_photos import find_landmark_photos
from sample_trip import SYDNEY_REVISION, indoor_example, kyoto_example, sydney_reference, sydney_reference_revision
from travel_guide import illustrated_activity_names, render_travel_guide
from travel_planner import (
    CATEGORIES,
    MEALS,
    PACE_LIMITS,
    SLOTS,
    PlannerError,
    activity_label,
    budget_summary,
    covered_period,
    free_time_limit,
    free_time_periods,
    itinerary_changes,
    meal_label,
    must_visit_coverage,
    normalize_plan_slots,
    plan_trip,
    traditional_plan_text,
    trip_request,
)


st.set_page_config(page_title="AI 智慧旅遊行程規劃助手", page_icon="🧭", layout="wide")
st.title("AI 智慧旅遊行程規劃助手")
st.caption("規劃每日行程、估算全團費用，再依你的想法調整。")


def api_key():
    return os.environ.get("GROQ_API_KEY") or st.secrets.get("GROQ_API_KEY", "")


def money(amount, currency):
    return f"{currency} {amount:,.2f}".rstrip("0").rstrip(".")


def money_range(low, high, currency):
    if low is None:
        return "—"
    if low == high:
        return money(low, currency)
    return f"{money(low, currency)} ～ {money(high, currency)}"


def trip_key(trip):
    return json.dumps(trip, sort_keys=True, ensure_ascii=False)


@st.cache_data(ttl=86400, max_entries=64, show_spinner=False)
def initial_plan(api_token, trip):
    return plan_trip(api_token, trip)


def remember_result(result):
    st.session_state.result = result
    if not result.get("sample"):
        saved = st.session_state.setdefault("saved_itineraries", {})
        saved[trip_key(result["trip"])] = deepcopy(result)


def restore_sydney(revised=False):
    active = st.session_state.get("result", {}).get("trip")
    if (active and active["destination"].casefold() in ("雪梨", "悉尼", "sydney")
            and active["origin"].casefold() in ("台北", "臺北", "taipei")
            and active["departure"] == "2027-01-20" and active["days"] == 4
            and active["people"] == 2 and active["pace"] == "適中"):
        trip, plan = sydney_reference({
            **active, "destination": "雪梨", "budget": 65000, "currency": "TWD", "known_costs": {},
        })
    else:
        trip, plan = sydney_reference()
    fields = {
        "origin": trip["origin"], "destination": trip["destination"],
        "departure": date.fromisoformat(trip["departure"]), "days": trip["days"],
        "people": trip["people"], "budget": trip["budget"], "currency": trip["currency"],
        "pace": trip["pace"], "preferences": trip["preferences"],
        "must_visits": "\n".join(trip["must_visits"]), "restrictions": trip["restrictions"],
        "dietary_preferences": trip["dietary_preferences"], "companions": trip["companions"],
    }
    for key, value in fields.items():
        st.session_state[f"trip_{key}"] = value
    for category in CATEGORIES:
        st.session_state[f"cost_{category}"] = trip["known_costs"].get(category)
    changes = []
    if revised:
        updated = sydney_reference_revision(trip, plan)
        changes = itinerary_changes(plan, updated)
        plan = updated
    remember_result({
        "trip": trip, "plan": plan, "changes": changes, "language": "zh-Hant", "reference": "sydney-2027-01-20",
    })
    st.session_state.revision_version = st.session_state.get("revision_version", 0) + 1


def manual_editor(result, version):
    trip, plan = result["trip"], result["plan"]
    if not st.toggle("手動編輯", key="manual_edit_open"):
        return
    with st.container(border=True):
        st.caption("選擇日期和時段後便可直接修改。若把活動改到其他時段，儲存後會自動移到對應的欄位。")
        left, right = st.columns(2)
        day_number = left.selectbox("編輯日期", range(1, trip["days"] + 1),
                                    format_func=lambda value: f"第 {value} 天", key="manual_day")
        day = plan["days"][day_number - 1]
        slot = right.selectbox("編輯時段", list(SLOTS), format_func=SLOTS.get, key="manual_slot")
        form_key = f"manual_{version}_{day_number}_{slot}"
        with st.form(form_key):
            activities = []
            for index, activity in enumerate([*day[slot], {}]):
                existing = bool(activity)
                st.markdown(f"**活動 {index + 1}**" if existing else "**新增活動（選填）**")
                suffix = f"{form_key}_{index}"
                name = st.text_input("活動名稱", value=activity.get("name", ""), key=f"manual_name_{suffix}",
                                     max_chars=100)
                col_start, col_end = st.columns(2)
                arrival = col_start.text_input("抵達時間", value=activity.get("arrival", ""),
                                               placeholder="09:00", max_chars=5, key=f"manual_start_{suffix}")
                departure = col_end.text_input("離開時間", value=activity.get("departure", ""),
                                               placeholder="11:30", max_chars=5, key=f"manual_end_{suffix}")
                detail = st.text_input("活動備註（選填）", value=activity.get("detail", ""), max_chars=250,
                                       key=f"manual_detail_{suffix}")
                if not existing or not st.checkbox("移除這項活動", key=f"manual_remove_{suffix}"):
                    activities.append({"name": name, "arrival": arrival, "departure": departure, "detail": detail})

            st.markdown(f"**{MEALS[slot]}**")
            current = day.get("meals", {}).get(slot, {})
            col_time, col_food, col_place = st.columns(3)
            meal = {
                "time": col_time.text_input("用餐時間", value=current.get("time", ""), placeholder="12:30",
                                            max_chars=5, key=f"{form_key}_meal_time"),
                "food": col_food.text_input("菜色", value=current.get("food", ""), max_chars=100,
                                            key=f"{form_key}_meal_food"),
                "location": col_place.text_input("用餐地點", value=current.get("location", ""), max_chars=100,
                                                 key=f"{form_key}_meal_location"),
            }
            if current and st.checkbox(f"移除{MEALS[slot]}", key=f"{form_key}_meal_remove"):
                meal = {"time": "", "food": "", "location": ""}
            submitted = st.form_submit_button("儲存手動變更", type="primary")

        if submitted:
            try:
                updated = edit_itinerary(trip, plan, day_number, slot, activities, meal)
            except PlannerError as error:
                st.error(str(error))
                return
            changes = itinerary_changes(plan, updated)
            if budget_summary(trip, plan) != budget_summary(trip, updated):
                changes.append("受影響的估算費用已標為待確認。")
            remember_result({
                **result, "plan": updated, "changes": changes or ["行程沒有新變更。"],
            })
            st.session_state.revision_version = version + 1
            st.rerun()


reference_query = st.query_params.get("itinerary")
if reference_query in ("sydney-2027-01-20", "sydney-2027-01-20-revised") and "result" not in st.session_state:
    restore_sydney(revised=reference_query.endswith("-revised"))

defaults = {
    "origin": "", "destination": "", "departure": date.today() + timedelta(days=30),
    "days": 3, "people": 2, "budget": 30000, "currency": "TWD", "pace": "適中",
    "preferences": "", "must_visits": "", "restrictions": "", "dietary_preferences": "", "companions": "",
}
for key, value in defaults.items():
    st.session_state.setdefault(f"trip_{key}", value)

with st.form("trip"):
    st.header("旅遊需求")
    left, right = st.columns(2)
    origin = left.text_input("出發地", value=None, placeholder="例如：台北", max_chars=80, key="trip_origin")
    destination = right.text_input("目的地", value=None, placeholder="例如：京都、大阪", max_chars=120, key="trip_destination")
    col_date, col_days, col_people = st.columns(3)
    departure = col_date.date_input("出發日期", value=None, key="trip_departure")
    days = col_days.number_input("天數", min_value=1, max_value=10, value=None, key="trip_days")
    people = col_people.number_input("人數", min_value=1, max_value=30, value=None, key="trip_people")
    col_budget, col_currency, col_pace = st.columns(3)
    budget = col_budget.number_input("全團總預算", min_value=1, value=None, step=1000, key="trip_budget")
    currency = col_currency.text_input("幣別", value=None, max_chars=3, key="trip_currency")
    pace = col_pace.selectbox("旅遊步調", list(PACE_LIMITS), index=None, key="trip_pace")
    st.caption("自由時間上限為全程合計：1～3 天最多 1 個，4 天以上最多 2 個。")
    preferences = st.text_area("我的旅遊偏好", value=None, placeholder="例如：喜歡早起、逛在地市場和拍照", max_chars=1000, key="trip_preferences")
    with st.expander("同行者、必訪與飲食（選填）"):
        must_visits = st.text_area("一定想去的地方或想做的事", value=None, placeholder="每行一項，例如：大阪城公園", max_chars=500, key="trip_must_visits")
        restrictions = st.text_input("想避開的安排", value=None, placeholder="例如：少爬坡、避免換飯店、晚上九點前回住宿", max_chars=500, key="trip_restrictions")
        dietary_preferences = st.text_input("飲食偏好或限制", value=None, placeholder="例如：想吃拉麵、其中一人吃素", max_chars=500, key="trip_dietary_preferences")
        companions = st.text_area("同行者的偏好", value=None, placeholder="例如：家人想逛博物館，朋友想試在地甜點", max_chars=1000, key="trip_companions")
    known_costs = {}
    with st.expander("已知費用（選填）"):
        st.caption("使用同一幣別填寫全團、全程的分類金額。可留空，已知免費可填 0。")
        cost_columns = st.columns(2)
        for index, (category, label) in enumerate(CATEGORIES.items()):
            amount = cost_columns[index % 2].number_input(
                label, min_value=0.0, value=None, step=100.0, key=f"cost_{category}"
            )
            if amount is not None:
                known_costs[category] = amount
    generate = st.form_submit_button("生成行程", type="primary")

if generate:
    try:
        if days is None or people is None or budget is None:
            raise PlannerError("請填寫天數、人數與全團總預算。")
        trip = trip_request(origin or "", destination or "", departure, days, people, currency or "", budget,
                            preferences or "", pace, known_costs, must_visits=must_visits or "",
                            dietary_preferences=dietary_preferences or "", restrictions=restrictions or "",
                            companions=companions or "")
        current = st.session_state.get("result")
        saved = st.session_state.get("saved_itineraries", {}).get(trip_key(trip))
        if current and not current.get("sample") and current["trip"] == trip:
            saved = current
        if saved and saved.get("language") != "zh-Hant":
            try:
                saved = {**saved, "plan": traditional_plan_text(saved["plan"]), "language": "zh-Hant"}
            except PlannerError:
                saved = None
        if saved:
            if saved != current:
                remember_result(saved)
                st.session_state.revision_version = st.session_state.get("revision_version", 0) + 1
            st.info("旅遊需求相同，已保留原有行程。可使用下方功能修改活動。")
        else:
            with st.spinner("正在安排旅遊行程…"):
                plan = initial_plan(api_key(), trip)
            remember_result({"trip": trip, "plan": plan, "changes": [], "language": "zh-Hant"})
            st.session_state.revision_version = st.session_state.get("revision_version", 0) + 1
    except (PlannerError, st.errors.StreamlitSecretNotFoundError) as error:
        st.error(str(error) if isinstance(error, PlannerError) else "網站尚未設定 Groq 憑證。")

st.button("載入 1/20 雪梨四天行程", on_click=restore_sydney)

if "result" not in st.session_state and st.button("查看京都行程範例"):
    trip, plan = kyoto_example()
    st.session_state.result = {"trip": trip, "plan": plan, "changes": [], "sample": True}

if "result" in st.session_state:
    result = st.session_state.result
    trip, plan = result["trip"], result["plan"]
    if trip["daily_activity_limit"] != PACE_LIMITS[trip["pace"]]:
        trip = {**trip, "daily_activity_limit": PACE_LIMITS[trip["pace"]]}
        result = {**result, "trip": trip}
        st.session_state.result = result
    normalized = normalize_plan_slots(plan)
    if normalized != plan:
        plan = normalized
        result = {**result, "plan": plan}
        st.session_state.result = result
        st.session_state.revision_version = st.session_state.get("revision_version", 0) + 1
    st.divider()
    if result.get("sample"):
        st.info("目前顯示京都範例。要規劃自己的行程，請使用上方旅遊需求表單。")
    st.header(f"{trip['destination']} · {trip['days']} 天行程")
    st.caption(f"{trip['origin']} 出發 · 全團 {trip['people']} 人 · {trip['pace']}步調")
    free_count = len(free_time_periods(plan))
    free_limit = free_time_limit(trip["days"])
    st.caption(f"全程自由時間 {free_count}／{free_limit} 個")
    if free_count > free_limit:
        st.warning("這份行程的自由時間超出目前規則，請重新生成或修改整趟行程。")
    preferences_used = {
        "我的偏好": trip.get("preferences"),
        "同行者的偏好": trip.get("companions"),
        "飲食偏好或限制": trip.get("dietary_preferences"),
        "想避開的安排": trip.get("restrictions"),
    }
    if any(preferences_used.values()):
        with st.expander("本次提供的偏好"):
            for label, value in preferences_used.items():
                if value:
                    st.text(f"{label}｜{value}")
    if trip.get("must_visits"):
        st.subheader("必訪項目")
        for place, matches in must_visit_coverage(trip, plan).items():
            if matches:
                locations = "、".join(
                    f"第 {day} 天 {SLOTS[slot]} {activity_label(activity)}" for day, slot, activity in matches
                )
                st.text(f"{place}｜{locations}")
            else:
                st.warning(f"尚未在活動名稱中找到「{place}」。")
    row_data = []
    for day in plan["days"]:
        scheduled_date = date.fromisoformat(trip["departure"]) + timedelta(days=day["day"] - 1)
        row = {"日期": f"第 {day['day']} 天 · {scheduled_date:%m/%d}", "區域": day["area"]}
        for slot, label in SLOTS.items():
            row[label] = "／".join(activity_label(activity) for activity in day[slot]) or covered_period(day, slot) or "自由時間"
        row_data.append(row)
    st.dataframe(row_data, hide_index=True, width="stretch")
    for day in plan["days"]:
        with st.expander(f"第 {day['day']} 天 · {day['area']} 時間與三餐", expanded=day["day"] == 1):
            for slot, label in SLOTS.items():
                st.caption(label)
                if not day[slot]:
                    st.text(covered_period(day, slot) or "自由時間")
                for activity in day[slot]:
                    st.text(f"{activity_label(activity)}｜{activity['detail']}")
                meal = day.get("meals", {}).get(slot)
                if meal:
                    st.text(f"{MEALS[slot]}｜{meal_label(meal)}")
    if plan["notes"]:
        st.text(plan["notes"])

    st.subheader("全程費用")
    summary = budget_summary(trip, plan)
    unit = trip["currency"]
    col_a, col_b, col_c = st.columns(3)
    col_a.metric("全團預算", money(trip["budget"], unit))
    total_display = money_range(summary["low"], summary["high"], unit)
    if summary["pending"] and all(row[2] is None for row in summary["rows"]):
        total_display = "—"
    col_b.metric("已知與粗估合計", total_display)
    col_c.metric("預算檢查", summary["status"])
    st.dataframe([
        {"費用項目": label, "狀態": state, "金額": money_range(low, high, unit), "說明": note}
        for label, state, low, high, note in summary["rows"]
    ], hide_index=True, width="stretch")
    if summary["pending"]:
        st.caption(f"待確認的費用未計入合計：{'、'.join(summary['pending'])}。")
    st.caption("行程表的時間為當地預計抵達與離開時間。費用、營業時間及班次請在出發前確認。")

    version = st.session_state.get("revision_version", 0)
    st.subheader("旅遊指南")
    if st.button("確認行程並生成旅遊指南"):
        try:
            with st.spinner("正在比對景點並排版手帳風旅遊指南…"):
                illustrated = illustrated_activity_names(trip, plan)
                photos = find_landmark_photos(trip, plan, skip_names=illustrated)
                guide_bytes = render_travel_guide(trip, plan, photos)
            st.session_state.travel_guide = {
                "version": version, "image": guide_bytes, "layout": "journal-auto-images", "illustrated": bool(illustrated),
                "sources": list(dict.fromkeys((photo.name, photo.source) for day in photos.values() for photo in day)),
            }
        except OSError as error:
            st.error(f"無法生成旅遊指南。{error}")
    if "travel_guide" in st.session_state:
        guide = st.session_state.travel_guide
        if guide["version"] == version and guide.get("layout") == "journal-auto-images":
            st.download_button("下載旅遊指南 PNG", data=guide["image"], mime="image/png",
                               file_name=f"旅遊指南_{trip['departure']}.png", on_click="ignore")
            with st.expander("預覽旅遊指南", expanded=True):
                st.image(guide["image"], caption=f"{trip['destination']}旅遊指南", width="stretch")
            if guide.get("sources"):
                st.caption("景點照片來源")
                for name, url in guide["sources"]:
                    st.link_button(f"{name} · Wikimedia Commons", url)
            st.caption("缺少相符景點照片時，指南會標示活動示意圖或地區參考照。")
        else:
            st.caption("請重新生成旅遊指南，以套用目前的行程與配圖功能。")

    st.subheader("修改行程")
    if result["changes"]:
        with st.expander("上一輪修改內容", expanded=True):
            for change in result["changes"]:
                st.text(change)
    manual_editor(result, version)
    if result.get("sample"):
        if not result["changes"] and st.button("試改第二天下午為室內景點"):
            updated = indoor_example(plan)
            st.session_state.result = {
                **result, "plan": updated,
                "changes": [*itinerary_changes(plan, updated), "費用明細已更新。"],
            }
            st.session_state.revision_version = version + 1
            st.rerun()
        st.stop()

    is_sydney_reference = result.get("reference") == "sydney-2027-01-20"
    with st.form(f"revision_{version}"):
        day = st.selectbox("修改範圍", [None, *range(1, trip["days"] + 1)],
                           index=1 if is_sydney_reference else 0,
                           format_func=lambda value: "由 AI 依要求判斷" if value is None else f"第 {value} 天")
        slot = st.selectbox("指定時段（選填）", [None, *SLOTS],
                            index=2 if is_sydney_reference else 0,
                            format_func=lambda value: "全日" if value is None else SLOTS[value])
        revision = st.text_area("修改要求", value=SYDNEY_REVISION if is_sydney_reference else "",
                                placeholder="例如：第二天下午改成室內景點", max_chars=1000)
        revise = st.form_submit_button("更新行程", type="primary")
    if revise:
        try:
            if slot and day is None:
                raise PlannerError("指定時段前，請先選擇要修改的日期。")
            replay = is_sydney_reference and day == 1 and slot == "afternoon" and revision.strip() == SYDNEY_REVISION
            if replay:
                updated = sydney_reference_revision(trip, plan)
            else:
                with st.spinner("正在調整並重新計算費用…"):
                    updated = plan_trip(api_key(), trip, plan, revision, day=day, slot=slot)
            changes = itinerary_changes(plan, updated)
            if budget_summary(trip, plan) != budget_summary(trip, updated):
                changes.append("費用明細已更新。")
            updated_result = {
                "trip": trip, "plan": updated, "changes": changes or ["行程與費用未出現變動。"], "language": "zh-Hant",
            }
            if replay:
                updated_result["reference"] = result["reference"]
            remember_result(updated_result)
            st.session_state.revision_version += 1
            st.rerun()
        except (PlannerError, st.errors.StreamlitSecretNotFoundError) as error:
            st.error(str(error) if isinstance(error, PlannerError) else "網站尚未設定 Groq 憑證。")
