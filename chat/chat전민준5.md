# --------------------------------------------------
# 수도권과 비수도권 산점도 및 회귀 분석
# --------------------------------------------------
 여기를 고치면 되는거야?
응! 바로 그 부분을 수정하면 돼.

네 main.py에서 다음 주석을 찾아줘.

# --------------------------------------------------
# 수도권과 비수도권 산점도 및 회귀 분석
# --------------------------------------------------

이 주석 바로 아래부터 해당 산점도와 회귀 분석 코드가 끝나는 부분까지를 교체하면 돼.

다만 주의할 점이 있어.

try-except 데이터 불러오기 코드는 건드리지 마.

# 회귀 분석 결과 표가 별도의 섹션으로 시작한다면 그 부분은 일단 유지해.

내가 앞서 준 새 코드는 기존 산점도뿐 아니라 학교별 비교 표도 포함하므로, 중복된 학교별 비교 기능이 생기지 않도록 확인해야 해.

가장 확실한 방법은 기존 주석부터 다음 섹션 주석까지의 코드를 통째로 보내주는 거야. 그러면 어디부터 어디까지 지우고 새 코드를 넣어야 하는지 정확히 표시해 줄게.

import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import requests
from io import BytesIO
from urllib.parse import quote

# --------------------------------------------------
# 기본 설정
# --------------------------------------------------

st.set_page_config(
    page_title="연도별 수도권과 비수도권 학교의 재학생 차이",
    page_icon="🏫",
    layout="wide"
)

st.title("🏫 연도별 수도권과 비수도권 학교의 재학생 차이")
st.caption("2010년과 2026년 학교별 학생 수를 비교하는 데이터 분석")

OWNER = "jmj0125-data"
REPO = "st_project"
COMMIT = "7089ef486e3436ba181ae594cb2e0bd022b83fe6"

FOLDERS = {
    2010: "data/10년도",
    2026: "data/26년도"
}

REQUIRED_COLUMNS = [
    "시도교육청",
    "지역",
    "학교명",
    "설립구분",
    "1학년 학생수",
    "2학년 학생수",
    "3학년 학생수",
    "학생수(계)"
]

REGION_COLUMN = "지역구분"

# --------------------------------------------------
# 데이터 불러오기
# --------------------------------------------------

@st.cache_data(ttl=3600)
def load_github_files():

    api_url = (
        f"https://api.github.com/repos/{OWNER}/{REPO}"
        f"/git/trees/{COMMIT}?recursive=1"
    )

    response = requests.get(api_url, timeout=30)
    response.raise_for_status()

    tree = response.json()["tree"]

    all_data = {}

    for year, folder in FOLDERS.items():

        files = [
            item["path"]
            for item in tree
            if item["type"] == "blob"
            and item["path"].startswith(folder + "/")
            and item["path"].lower().endswith(
                (".csv", ".xlsx", ".xls")
            )
        ]

        if not files:
            raise ValueError(
                f"{year}년 폴더에서 CSV 또는 엑셀 파일을 찾지 못했습니다: {folder}"
            )

        frames = []

        for file_path in files:

            raw_url = (
                f"https://raw.githubusercontent.com/"
                f"{OWNER}/{REPO}/{COMMIT}/"
                f"{quote(file_path, safe='/')}"
            )

            file_response = requests.get(raw_url, timeout=60)
            file_response.raise_for_status()

            file_bytes = BytesIO(file_response.content)

            if file_path.lower().endswith(".csv"):

                df = None
                last_error = None

                for encoding in [
                    "utf-8-sig",
                    "cp949",
                    "euc-kr",
                    "utf-8"
                ]:
                    try:
                        file_bytes.seek(0)
                        df = pd.read_csv(
                            file_bytes,
                            encoding=encoding,
                            sep=None,
                            engine="python"
                        )
                        break
                    except Exception as e:
                        last_error = e

                if df is None:
                    raise ValueError(
                        f"{file_path} 읽기 실패: {last_error}"
                    )

            else:
                df = pd.read_excel(file_bytes)

            # 열 이름 공백 제거
            df.columns = df.columns.astype(str).str.strip()

            missing = [
                col for col in REQUIRED_COLUMNS
                if col not in df.columns
            ]

            if missing:
                raise ValueError(
                    f"{file_path}에 필요한 열이 없습니다: {missing}"
                )

            df = df[REQUIRED_COLUMNS].copy()
            df["원본파일"] = file_path

            frames.append(df)

        combined = pd.concat(frames, ignore_index=True)

        # 동일한 자료가 중복 수집된 경우 제거
        combined = combined.drop_duplicates(
            subset=REQUIRED_COLUMNS
        )

        combined["연도"] = year

        all_data[year] = combined

    return all_data


# --------------------------------------------------
# 데이터 전처리
# --------------------------------------------------

@st.cache_data
def prepare_data(data_dict):

    frames = []

    for year, df in data_dict.items():

        temp = df.copy()

        # 학생 수 숫자 변환
        student_columns = [
            "1학년 학생수",
            "2학년 학생수",
            "3학년 학생수",
            "학생수(계)"
        ]

        for col in student_columns:
            temp[col] = pd.to_numeric(
                temp[col]
                .astype(str)
                .str.replace(",", "", regex=False)
                .str.replace("명", "", regex=False)
                .str.strip()
                .replace(["", "-", "nan", "None"], np.nan),
                errors="coerce"
            )

        # 문자열 정리
        for col in [
            "시도교육청",
            "지역",
            "학교명",
            "설립구분"
        ]:
            temp[col] = (
                temp[col]
                .astype(str)
                .str.strip()
            )

        temp = temp.dropna(
            subset=["학생수(계)", "학교명", "시도교육청"]
        )

        # 수도권 / 비수도권 구분
        def classify_region(value):

            value = str(value)

            if any(x in value for x in [
                "서울", "경기", "인천"
            ]):
                return "수도권"

            return "비수도권"

        temp[REGION_COLUMN] = (
            temp["시도교육청"].apply(classify_region)
        )

        frames.append(temp)

    result = pd.concat(frames, ignore_index=True)

    # 학교 식별용 이름
    result["학교식별"] = (
        result["시도교육청"].astype(str) + " | " +
        result["지역"].astype(str) + " | " +
        result["학교명"].astype(str) + " | " +
        result["설립구분"].astype(str)
    )

    return result


# --------------------------------------------------
# 데이터 로딩 오류 처리
# --------------------------------------------------

try:
    with st.spinner("GitHub에서 2010년과 2026년 데이터를 불러오는 중입니다..."):
        raw_data = load_github_files()
        df = prepare_data(raw_data)

except Exception as e:
    st.error("데이터를 불러오는 중 오류가 발생했습니다.")
    st.exception(e)
    st.stop()


# --------------------------------------------------
# 데이터 확인
# --------------------------------------------------

st.success("2010년과 2026년 데이터 불러오기가 완료되었습니다.")

# --------------------------------------------------
# 데이터 개요
# --------------------------------------------------

st.divider()

st.header("📊 데이터 개요")

st.write(
    "2010년과 2026년 원본 데이터의 행 수, 열 수, "
    "자료형 및 빈 값 현황을 확인합니다."
)

for year in [2010, 2026]:

    overview_df = raw_data[year].copy()

    st.subheader(f"{year}년 데이터")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "행 수",
        f"{overview_df.shape[0]:,}개"
    )

    col2.metric(
        "열 수",
        f"{overview_df.shape[1]:,}개"
    )

    col3.metric(
        "전체 빈 값",
        f"{overview_df.isna().sum().sum():,}개"
    )

    # 열별 자료형 및 빈 값 분석
    info_df = pd.DataFrame({
        "열 이름": overview_df.columns,
        "자료형": [
            str(overview_df[col].dtype)
            for col in overview_df.columns
        ],
        "빈 값 개수": [
            overview_df[col].isna().sum()
            for col in overview_df.columns
        ],
        "빈 값 비율(%)": [
            overview_df[col].isna().mean() * 100
            for col in overview_df.columns
        ]
    })

    st.dataframe(
        info_df.style.format({
            "빈 값 개수": "{:,.0f}",
            "빈 값 비율(%)": "{:.2f}%"
        }),
        use_container_width=True,
        hide_index=True
    )

with st.expander("데이터 기본 정보 확인"):

    for year in [2010, 2026]:

        year_df = df[df["연도"] == year]

        st.write(f"### {year}년")

        col1, col2, col3 = st.columns(3)

        col1.metric("학교 수", f"{year_df['학교식별'].nunique():,}개")
        col2.metric("전체 재학생", f"{year_df['학생수(계)'].sum():,.0f}명")
        col3.metric("데이터 행 수", f"{len(year_df):,}개")


# --------------------------------------------------
# 수도권과 비수도권 산점도 및 회귀 분석
# --------------------------------------------------

st.divider()

st.header("1. 수도권과 비수도권 학생 수 변화")

st.write(
    "각 학교의 2010년과 2026년 학생 수를 산점도로 나타내고, "
    "연도와 학생 수 사이의 회귀 직선을 비교합니다."
)

region_colors = {
    "수도권": "#2878B5",
    "비수도권": "#E87532"
}

fig = go.Figure()

correlation_results = {}

for region in ["수도권", "비수도권"]:

    region_df = df[
        df[REGION_COLUMN] == region
    ].copy()

    if len(region_df) < 2:
        continue

    x = region_df["연도"].to_numpy(dtype=float)
    y = region_df["학생수(계)"].to_numpy(dtype=float)

    # 상관계수
    if np.std(x) > 0 and np.std(y) > 0:
        corr = np.corrcoef(x, y)[0, 1]
    else:
        corr = np.nan

    correlation_results[region] = corr

    # 산점도
    fig.add_trace(
        go.Scatter(
            x=x,
            y=y,
            mode="markers",
            name=f"{region} 학교",
            marker=dict(
                color=region_colors[region],
                size=6,
                opacity=0.45
            ),
            customdata=region_df[
                ["학교명", "시도교육청", "지역", "학생수(계)"]
            ].to_numpy(),
            hovertemplate=(
                "연도: %{x}년<br>"
                "학교: %{customdata[0]}<br>"
                "시도교육청: %{customdata[1]}<br>"
                "지역: %{customdata[2]}<br>"
                "학생 수: %{y:,.0f}명"
                "<extra></extra>"
            )
        )
    )

    # 회귀 직선
    slope, intercept = np.polyfit(x, y, 1)

    x_line = np.array([2010, 2026])
    y_line = slope * x_line + intercept

    fig.add_trace(
        go.Scatter(
            x=x_line,
            y=y_line,
            mode="lines",
            name=f"{region} 회귀 직선",
            line=dict(
                color=region_colors[region],
                width=4
            ),
            hovertemplate=(
                "연도: %{x}년<br>"
                "회귀 예측 학생 수: %{y:,.1f}명"
                "<extra></extra>"
            )
        )
    )

fig.update_layout(
    title="2010년과 2026년 수도권·비수도권 학교 학생 수 비교",
    xaxis_title="연도",
    yaxis_title="학생 수(명)",
    xaxis=dict(
        tickmode="array",
        tickvals=[2010, 2026],
        ticktext=["2010년", "2026년"]
    ),
    hovermode="closest",
    legend_title="지역 구분",
    height=650,
    template="plotly_white"
)

st.plotly_chart(fig, use_container_width=True)


# --------------------------------------------------
# 상관계수 표시
# --------------------------------------------------

st.subheader("상관계수 비교")

col1, col2 = st.columns(2)

for col, region in zip(
    [col1, col2],
    ["수도권", "비수도권"
…
코드 전체를 확인했어! 이제 정확히 어디를 바꾸면 되는지 알려줄게.

맞아. # 수도권과 비수도권 산점도 및 회귀 분석 부분을 수정하면 돼.

다만 네가 원하는 그래프는 기존 그래프와 분석 방식이 달라지기 때문에, 아래 두 부분을 함께 교체하는 게 좋아.

1. 교체할 범위
기존 코드에서 다음 주석을 찾아.

# --------------------------------------------------
# 수도권과 비수도권 산점도 및 회귀 분석
# --------------------------------------------------

여기서부터 아래 주석 바로 위까지 삭제해 줘.

# --------------------------------------------------
# 학교 2개 선택 및 회귀 그래프 비교
# --------------------------------------------------

즉, 기존의 다음 기능을 교체하는 거야.

수도권·비수도권 산점도

상관계수 표시

회귀 분석 결과 표

2. 그 자리에 넣을 새 코드

    aggfunc="sum"
)

school_pivot = school_pivot.reindex(columns=[2010, 2026])

# 두 연도에 모두 존재하는 학교만 비교
school_pivot = school_pivot.dropna(
    subset=[2010, 2026]
)

# 학교 정보 가져오기
school_info = (
    df[["학교식별", "시도교육청", REGION_COLUMN]]
    .drop_duplicates(subset=["학교식별"])
)

school_compare = school_pivot.reset_index().merge(
    school_info,
    on="학교식별",
    how="left"
)

# 산점도
fig = go.Figure()

for region, color in [
    ("수도권", "#2878B5"),
    ("비수도권", "#E87532")
]:

    part = school_compare[
        school_compare[REGION_COLUMN] == region
    ]

    fig.add_trace(
        go.Scatter(
            x=part[2010],
            y=part[2026],
            mode="markers",
            name=region,
            marker=dict(
                color=color,
                size=7,
                opacity=0.6
            ),
            text=part["학교식별"],
            hovertemplate=(
                "학교: %{text}<br>"
                "2010년 재학생 수: %{x:,.0f}명<br>"
                "2026년 재학생 수: %{y:,.0f}명"
                "<extra></extra>"
            )
        )
    )

# 학생 수가 동일한 기준선
max_value = max(
    school_compare[2010].max(),
    school_compare[2026].max()
)

fig.add_trace(
    go.Scatter(
        x=[0, max_value],
        y=[0, max_value],
        mode="lines",
        name="학생 수 동일 기준선",
        line=dict(
            color="gray",
            dash="dash",
            width=2
        )

3. 수정 후 앱의 구성
기존 앱의 나머지 부분은 그대로 두면 돼.

데이터 개요

2010년과 2026년 학교별 재학생 수 산점도 (새 그래프)

두 학교의 연도별 학생 수 비교

학년별 학생 수 변화

시도별 전체 재학생 수 비교

분석 시 유의사항

참고: 대각선보다 위쪽에 점이 있으면 2026년 학생 수가 증가한 학교이고, 아래쪽이면 감소한 학교야.

그리고 학교 식별 정보가 두 연도에 동일한 학교만 비교하므로, 학교명이 변경된 경우 일부 학교가 제외될 수 있어.
