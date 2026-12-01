from __future__ import annotations

import math
from pathlib import Path

import pandas as pd
import pydeck as pdk
import streamlit as st


BASE = Path(__file__).parent
TOURISM_FILE = BASE / "data" / "옥천_관광지.csv"
FOOD_FILE = BASE / "data" / "옥천_음식점.csv"
TRADITIONAL_FILE = BASE / "data" / "옥천_대물림_전통음식.csv"

st.set_page_config(page_title="옥천 취향여행", page_icon="🌿", layout="wide")
st.markdown(
    """
    <style>
      .block-container {max-width: 1440px; padding-top: 1.5rem;}
      .stMetric {background:#f4f7f2; border:1px solid #e4eadf; padding:12px; border-radius:12px;}
      .place-card {background:#f7f8f5; padding:12px 15px; border-radius:12px; margin:8px 0; border:1px solid #e7e9e3;}
      .muted {color:#68736a; font-size:0.9rem;}
    </style>
    """,
    unsafe_allow_html=True,
)


def read_csv_file(file_or_path) -> pd.DataFrame | None:
    if file_or_path is None:
        return None
    for encoding in ("utf-8-sig", "cp949", "euc-kr"):
        try:
            if hasattr(file_or_path, "seek"):
                file_or_path.seek(0)
            return pd.read_csv(file_or_path, encoding=encoding)
        except (UnicodeDecodeError, UnicodeError):
            continue
        except Exception as exc:
            st.error(f"CSV를 읽지 못했습니다: {exc}")
            return None
    st.error("CSV 인코딩을 확인하지 못했습니다. UTF-8 또는 CP949 CSV를 사용해 주세요.")
    return None


def column_for(frame: pd.DataFrame, candidates: list[str]) -> str | None:
    lookup = {str(col).strip().lower(): col for col in frame.columns}
    for candidate in candidates:
        if candidate.lower() in lookup:
            return lookup[candidate.lower()]
    return None


def normalize(frame: pd.DataFrame | None, kind: str) -> pd.DataFrame:
    if frame is None or frame.empty:
        return pd.DataFrame(columns=["id", "name", "address", "latitude", "longitude", "kind", "detail", "traditional"])

    name_col = column_for(frame, ["title", "업소명", "관광지명", "name", "place_name"])
    address_col = column_for(frame, ["addr1", "주소1", "소재지 도로명주소", "address"])
    lon_col = column_for(frame, ["mapx", "경도", "longitude", "lon"])
    lat_col = column_for(frame, ["mapy", "위도", "latitude", "lat"])
    detail_col = column_for(frame, ["주 취급 음식", "대표메뉴", "메뉴", "overview", "소개"])
    id_col = column_for(frame, ["contentid", "콘텐츠id", "연번", "id"])

    missing = [label for label, col in [("이름", name_col), ("주소", address_col), ("경도", lon_col), ("위도", lat_col)] if col is None]
    if missing:
        st.warning(f"{kind} 파일에서 {', '.join(missing)} 컬럼을 찾지 못해 해당 파일을 지도에 올리지 못했습니다.")
        return pd.DataFrame(columns=["id", "name", "address", "latitude", "longitude", "kind", "detail", "traditional"])

    out = pd.DataFrame()
    out["id"] = frame[id_col].astype(str) if id_col else frame.index.astype(str)
    out["name"] = frame[name_col].fillna("").astype(str).str.strip()
    out["address"] = frame[address_col].fillna("").astype(str).str.strip()
    out["longitude"] = pd.to_numeric(frame[lon_col], errors="coerce")
    out["latitude"] = pd.to_numeric(frame[lat_col], errors="coerce")
    out["kind"] = kind
    out["detail"] = frame[detail_col].fillna("").astype(str).str.strip() if detail_col else ""
    out["traditional"] = False
    out = out.dropna(subset=["latitude", "longitude"])
    out = out[(out["latitude"].between(33, 39)) & (out["longitude"].between(124, 132))]
    out = out[out["name"].ne("")].drop_duplicates(subset=["name", "address"])
    return out.reset_index(drop=True)


def haversine_km(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    radius = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlon / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(a))


def make_nearby_itinerary(candidates: pd.DataFrame, budget_minutes: int, speed_kmh: int) -> list[str]:
    """Greedy nearest-neighbor itinerary using rough road distance and visit-time assumptions."""
    if candidates.empty:
        return []
    remaining = candidates.copy()
    current_lon = float(remaining["longitude"].median())
    current_lat = float(remaining["latitude"].median())
    picked: list[str] = []
    used_minutes = 0.0
    while not remaining.empty:
        remaining = remaining.copy()
        remaining["_distance"] = remaining.apply(
            lambda row: haversine_km(current_lon, current_lat, row["longitude"], row["latitude"]), axis=1
        )
        next_row = remaining.sort_values("_distance").iloc[0]
        leg_minutes = float(next_row["_distance"]) * 1.3 / speed_kmh * 60
        visit_minutes = 60 if next_row["kind"] == "음식점" else 90
        if used_minutes + leg_minutes + visit_minutes > budget_minutes:
            break
        picked.append(str(next_row["label"]))
        used_minutes += leg_minutes + visit_minutes
        current_lon = float(next_row["longitude"])
        current_lat = float(next_row["latitude"])
        remaining = remaining[remaining["label"] != next_row["label"]]
    return picked


st.title("🌿 옥천 취향여행")
st.caption("공공 관광정보와 지역 음식점 데이터를 지도에서 확인하고, 원하는 장소를 골라 나만의 코스를 구성해 보세요.")

with st.sidebar:
    st.header("데이터 준비")
    tourism_upload = st.file_uploader("관광지 CSV (contentTypeId=12)", type="csv", key="tourism")
    food_upload = st.file_uploader("음식점 CSV (contentTypeId=39)", type="csv", key="food")
    st.caption("Colab에서 내려받은 CSV를 올려주세요. 좌표 열은 mapx/mapy 또는 경도/위도 형식을 읽습니다.")
    st.divider()
    trip_length = st.selectbox("여행 가능 시간", ["3시간", "반나절", "하루"])
    speed = st.slider("평균 이동 속도 가정 (km/h)", 15, 60, 30, 5)

tourism_raw = read_csv_file(tourism_upload if tourism_upload is not None else (TOURISM_FILE if TOURISM_FILE.exists() else None))
food_raw = read_csv_file(food_upload if food_upload is not None else (FOOD_FILE if FOOD_FILE.exists() else None))

tourism = normalize(tourism_raw, "관광지")
food = normalize(food_raw, "음식점")
traditional_raw = read_csv_file(TRADITIONAL_FILE) if TRADITIONAL_FILE.exists() else None
traditional = normalize(traditional_raw, "음식점")
if not traditional.empty:
    dish_col = column_for(traditional_raw, ["주 취급 음식"])
    if dish_col:
        dishes = dict(zip(traditional_raw["업소명"].astype(str), traditional_raw[dish_col].fillna("").astype(str)))
        traditional["detail"] = traditional["name"].map(dishes).fillna("")
    traditional["traditional"] = True
    food = pd.concat([food, traditional], ignore_index=True)
    food = food.drop_duplicates(subset=["name", "address"], keep="last").reset_index(drop=True)

places = pd.concat([tourism, food], ignore_index=True)
places = places.drop_duplicates(subset=["name", "address", "kind"]).reset_index(drop=True)
if places.empty:
    st.info("왼쪽에서 Colab으로 저장한 관광지 CSV와 음식점 CSV를 올리면 지도가 표시됩니다. 음식점 CSV를 아직 준비하지 않았다면 대물림 전통음식 3곳이 기본으로 표시됩니다.")
    st.stop()

counts = st.columns(3)
counts[0].metric("관광지", f"{len(tourism)}곳")
counts[1].metric("음식점", f"{len(food)}곳")
counts[2].metric("대물림 전통음식", f"{int(food['traditional'].sum())}곳" if not food.empty else "0곳")

available = places.copy()
with st.sidebar:
    categories = st.multiselect("지도에 표시할 유형", ["관광지", "음식점"], default=["관광지", "음식점"])
    available = available[available["kind"].isin(categories)]
    search = st.text_input("장소 검색", placeholder="장소명 또는 주소")
if search:
    needle = search.strip().lower()
    available = available[
        available["name"].str.lower().str.contains(needle, na=False)
        | available["address"].str.lower().str.contains(needle, na=False)
    ]

available["label"] = available.apply(
    lambda row: f"{row['name']} · {row['kind']}" + (" · 대물림" if row["traditional"] else ""), axis=1
)
all_labels = available["label"].tolist()
budget = {"3시간": 180, "반나절": 240, "하루": 480}[trip_length]

# Keep selections valid when filters or uploaded files change.
if "course_selection" not in st.session_state:
    st.session_state["course_selection"] = []
st.session_state["course_selection"] = [
    label for label in st.session_state["course_selection"] if label in all_labels
]

left, center, right = st.columns([0.95, 1.8, 1.05], gap="medium")
with left:
    st.subheader("장소 고르기")
    if st.button("여행 시간에 맞춰 코스 자동 만들기", use_container_width=True, disabled=not all_labels):
        st.session_state["course_selection"] = make_nearby_itinerary(available, budget, speed)
        if not st.session_state["course_selection"]:
            st.warning("현재 표시 중인 장소로는 방문 시간까지 포함해 일정에 맞는 장소를 찾지 못했습니다.")
    if not all_labels:
        st.info("검색 조건에 맞는 장소가 없습니다.")
        selected_labels = []
    else:
        selected_labels = st.multiselect(
            "코스에 넣을 장소를 순서대로 선택하세요",
            options=all_labels,
            help="선택한 순서가 코스 순서가 됩니다.",
            label_visibility="collapsed",
            key="course_selection",
        )
    st.caption(f"현재 표시 중인 장소 {len(available)}곳")
    if not food.empty:
        st.markdown("**음식점 데이터**")
        st.caption("대물림 전통음식 CSV만 올린 경우 3곳이 기본 표시됩니다. 일반 음식점 API CSV를 올리면 목록이 넓어집니다.")

with center:
    st.subheader("옥천 관광 지도")
    map_points = available.copy()
    map_points["color"] = map_points["kind"].map({"관광지": [46, 113, 183, 210], "음식점": [226, 108, 65, 220]})
    map_layers = [
        pdk.Layer(
            "ScatterplotLayer",
            data=map_points,
            get_position="[longitude, latitude]",
            get_fill_color="color",
            get_radius=150,
            pickable=True,
            auto_highlight=True,
        )
    ]
    selected = available[available["label"].isin(selected_labels)] if selected_labels else available.iloc[0:0]
    if len(selected) > 1:
        path = [[float(row.longitude), float(row.latitude)] for row in selected.itertuples()]
        map_layers.append(
            pdk.Layer(
                "PathLayer",
                data=[{"path": path}],
                get_path="path",
                get_color=[63, 104, 82, 180],
                get_width=4,
                width_min_pixels=2,
            )
        )
    if not map_points.empty:
        center_lat = float(map_points["latitude"].mean())
        center_lon = float(map_points["longitude"].mean())
    else:
        center_lat, center_lon = 36.3, 127.6
    deck = pdk.Deck(
        layers=map_layers,
        initial_view_state=pdk.ViewState(latitude=center_lat, longitude=center_lon, zoom=10, pitch=0),
        tooltip={"html": "<b>{name}</b><br/>{kind}<br/>{address}", "style": {"backgroundColor": "#24352d", "color": "white"}},
        map_style="light",
    )
    st.pydeck_chart(deck, use_container_width=True, height=520)
    st.caption("파란 표식은 관광지, 주황 표식은 음식점입니다. 코스 이동선은 선택 순서로 표시합니다.")

with right:
    st.subheader("내 코스")
    total_minutes = 0.0
    total_road_km = 0.0
    selected_rows = selected.reset_index(drop=True)
    for i, row in selected_rows.iterrows():
        stay = 60 if row["kind"] == "음식점" else 90
        total_minutes += stay
        if i > 0:
            prev = selected_rows.iloc[i - 1]
            straight_km = haversine_km(prev["longitude"], prev["latitude"], row["longitude"], row["latitude"])
            road_km = straight_km * 1.3
            total_road_km += road_km
            total_minutes += (road_km / speed) * 60
        badge = " · 대물림 음식점" if row["traditional"] else ""
        detail = f"<div class='muted'>{row['address']}</div>"
        if row["detail"]:
            detail += f"<div>{row['detail']}</div>"
        st.markdown(
            f"<div class='place-card'><b>{i + 1}. {row['name']}</b><span class='muted'> · {row['kind']}{badge}</span>{detail}</div>",
            unsafe_allow_html=True,
        )
    if selected_rows.empty:
        st.caption("왼쪽에서 장소를 선택하면 코스가 여기에 나타납니다.")
    else:
        st.metric("예상 코스 시간", f"약 {round(total_minutes)}분")
        st.caption(f"예상 이동 거리 약 {total_road_km:.1f}km · 직선거리×1.3 및 평균 {speed}km/h 가정")
        if total_minutes > budget:
            st.warning(f"선택한 코스가 {trip_length} 기준 시간({budget}분)을 넘습니다.")
        else:
            st.success(f"선택한 장소가 {trip_length} 일정 안에 들어옵니다. 이동시간은 참고용 추정치입니다.")

st.divider()
st.caption("자동 코스는 선택한 여행 시간에 맞춰 가까운 장소를 우선 연결합니다. 예상 이동거리는 직선거리×1.3, 이동속도는 설정값, 관광지는 90분·음식점은 60분 체류로 계산한 참고 추정치입니다. 실제 도로 경로와 영업시간은 별도로 확인하세요. 데이터 출처: 한국관광공사 국문 관광정보 서비스, 충청북도 옥천군 대물림 전통음식 계승업소. 관광정보·음식점 API CSV를 실제 내려받은 뒤 업로드해 사용하세요.")
