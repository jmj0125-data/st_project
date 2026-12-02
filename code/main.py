
import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import requests
from io import BytesIO
from urllib.parse import quote
from sklearn.model_selection import train_test_split
from sklearn.dummy import DummyRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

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
# 2010년과 2026년 학교별 재학생 수 산점도
# --------------------------------------------------

st.divider()
st.header("2010년과 2026년 학교별 재학생 수 비교")

st.write(
    "점 하나는 하나의 학교를 의미합니다. "
    "2010년 재학생 수와 2026년 재학생 수를 비교합니다."
)

# 학교별로 2010년과 2026년 학생 수 정리
school_pivot = df.pivot_table(
    index="학교식별",
    columns="연도",
    values="학생수(계)",
    aggfunc="sum"
)

# 두 연도 데이터가 모두 있는 학교만 사용
school_pivot = school_pivot.reindex(columns=[2010, 2026])
school_pivot = school_pivot.dropna(subset=[2010, 2026])

# 학교 정보 추가
school_info = (
    df[["학교식별", "시도교육청"]]
    .drop_duplicates(subset=["학교식별"])
)

school_compare = school_pivot.reset_index().merge(
    school_info,
    on="학교식별",
    how="left"
)

# 수도권 / 비수도권 구분
school_compare["권역"] = school_compare["시도교육청"].apply(
    lambda x: "수도권"
    if any(region in str(x) for region in ["서울", "경기", "인천"])
    else "비수도권"
)

# 산점도 생성
fig = go.Figure()

for region, color in [
    ("수도권", "#2878B5"),
    ("비수도권", "#E87532")
]:
    data = school_compare[school_compare["권역"] == region]

    fig.add_trace(go.Scatter(
        x=data[2010],
        y=data[2026],
        mode="markers",
        name=region,
        marker=dict(
            size=7,
            color=color,
            opacity=0.6
        ),
        text=data["학교식별"],
        hovertemplate=(
            "학교: %{text}<br>"
            "2010년 재학생 수: %{x:,.0f}명<br>"
            "2026년 재학생 수: %{y:,.0f}명"
            "<extra></extra>"
        )
    ))

# 두 연도의 학생 수가 같은 기준선
max_value = max(
    school_compare[2010].max(),
    school_compare[2026].max()
)

fig.add_trace(go.Scatter(
    x=[0, max_value],
    y=[0, max_value],
    mode="lines",
    name="학생 수 동일 기준선",
    line=dict(
        color="gray",
        dash="dash",
        width=2
    )
))

fig.update_layout(
    title="2010년과 2026년 학교별 재학생 수 비교",
    xaxis_title="2010년 재학생 수(명)",
    yaxis_title="2026년 재학생 수(명)",
    template="plotly_white",
    height=650,
    hovermode="closest"
)

st.plotly_chart(fig, use_container_width=True)

# 비교 가능한 학교 수 표시
st.write(
    f"비교 가능한 학교 수: **{len(school_compare):,}개**"
)

# --------------------------------------------------
# 평균 모델(기준선) 평가
# --------------------------------------------------

st.divider()
st.header("평균 모델(기준선) 평가")

st.write(
    "학습 데이터의 2026년 재학생 수 평균을 모든 테스트 학교의 "
    "예측값으로 사용하는 가장 단순한 기준 모델입니다."
)

# X: 2010년 학교별 재학생 수, y: 2026년 학교별 재학생 수
X = school_compare[[2010]].astype(float)
y = school_compare[2026].astype(float)

# 다른 회귀 모델과 비교할 때도 동일한 분할 조건을 사용해야 합니다.
X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    random_state=42
)

# 평균 모델 학습 및 예측
baseline_model = DummyRegressor(strategy="mean")
baseline_model.fit(X_train, y_train)
baseline_pred = baseline_model.predict(X_test)

# 평가 지표 계산
baseline_mae = mean_absolute_error(y_test, baseline_pred)
baseline_mse = mean_squared_error(y_test, baseline_pred)
baseline_r2 = r2_score(y_test, baseline_pred)

metric1, metric2, metric3 = st.columns(3)
metric1.metric("MAE", f"{baseline_mae:,.2f}명")
metric2.metric("MSE", f"{baseline_mse:,.2f}")
metric3.metric("R²", f"{baseline_r2:.4f}")

st.caption(
    f"학습 학교 {len(X_train):,}개 / 테스트 학교 {len(X_test):,}개 · "
    "학습 데이터 평균 예측값: "
    f"{baseline_model.constant_[0]:,.2f}명"
)

st.info(
    "다른 회귀 모델과 공정하게 비교하려면 같은 학교 데이터, "
    "같은 train_test_split 조건(test_size=0.2, random_state=42)을 사용하세요."
)

# 학교별 학생 수 변화 표
school_compare["학생 수 변화"] = (
    school_compare[2026] - school_compare[2010]
)

result = school_compare[
    ["학교식별", "시도교육청", 2010, 2026, "학생 수 변화"]
].rename(columns={
    2010: "2010년 재학생 수",
    2026: "2026년 재학생 수"
})

st.subheader("학교별 재학생 수 변화")

st.dataframe(
    result.sort_values("학생 수 변화", ascending=False).style.format({
        "2010년 재학생 수": "{:,.0f}명",
        "2026년 재학생 수": "{:,.0f}명",
        "학생 수 변화": "{:+,.0f}명"
    }),
    use_container_width=True,
    hide_index=True
)



# --------------------------------------------------
# 학교 2개 선택 및 회귀 그래프 비교
# --------------------------------------------------

st.divider()

st.header("2. 두 학교의 연도별 학생 수 회귀 그래프 비교")

st.write(
    "두 학교를 선택하여 2010년과 2026년의 학생 수 변화와 "
    "회귀 직선을 비교할 수 있습니다."
)

# 두 연도에 모두 존재하는 학교만 선택 가능
school_year_counts = (
    df.groupby("학교식별")["연도"]
    .nunique()
)

available_schools = school_year_counts[
    school_year_counts == 2
].index.tolist()

if len(available_schools) < 2:

    st.warning("비교할 수 있는 학교가 2개 미만입니다.")

else:

    selected_schools = st.multiselect(
        "비교할 학교 2개 선택",
        options=sorted(available_schools),
        max_selections=2,
        placeholder="학교를 검색하고 선택하세요."
    )

    if len(selected_schools) == 2:

        # 선택한 두 학교 데이터
        selected_df = df[
            df["학교식별"].isin(selected_schools)
        ].copy()

        # 학교별, 연도별 학생 수
        pivot = selected_df.pivot_table(
            index="학교식별",
            columns="연도",
            values="학생수(계)",
            aggfunc="sum"
        )

        pivot = pivot.reindex(columns=[2010, 2026])

        pivot = pivot.dropna(
            subset=[2010, 2026]
        )

        if len(pivot) != 2:

            st.warning(
                "두 학교의 연도별 학생 수를 모두 확인할 수 없습니다."
            )

        else:

            # 그래프
            fig = go.Figure()

            colors = [
                "#2878B5",
                "#E87532"
            ]

            regression_results = []

            for i, school in enumerate(selected_schools):

                y = np.array([
                    pivot.loc[school, 2010],
                    pivot.loc[school, 2026]
                ], dtype=float)

                x = np.array([2010, 2026], dtype=float)

                # 회귀 직선 계산
                slope, intercept = np.polyfit(x, y, 1)

                predicted = slope * x + intercept

                # 산점도
                fig.add_trace(
                    go.Scatter(
                        x=x,
                        y=y,
                        mode="markers",
                        name=f"{school} 관측값",
                        marker=dict(
                            color=colors[i],
                            size=13,
                            symbol="circle"
                        ),
                        hovertemplate=(
                            "학교: " + school + "<br>"
                            "연도: %{x}년<br>"
                            "학생 수: %{y:,.0f}명"
                            "<extra></extra>"
                        )
                    )
                )

                # 회귀 직선
                fig.add_trace(
                    go.Scatter(
                        x=x,
                        y=predicted,
                        mode="lines",
                        name=f"{school} 회귀 직선",
                        line=dict(
                            color=colors[i],
                            width=4
                        ),
                        hovertemplate=(
                            "학교: " + school + "<br>"
                            "연도: %{x}년<br>"
                            "예측 학생 수: %{y:,.1f}명"
                            "<extra></extra>"
                        )
                    )
                )

                # 증감 결과
                change = y[1] - y[0]

                change_rate = (
                    change / y[0] * 100
                    if y[0] != 0 else np.nan
                )

                regression_results.append({
                    "학교": school,
                    "2010년 학생 수": y[0],
                    "2026년 학생 수": y[1],
                    "학생 수 증감": change,
                    "증감률(%)": change_rate,
                    "회귀 직선 기울기": slope
                })

            # 그래프 설정
            fig.update_layout(
                title="두 학교의 연도별 학생 수 및 회귀 직선 비교",
                xaxis_title="연도",
                yaxis_title="학생 수(명)",
                xaxis=dict(
                    tickmode="array",
                    tickvals=[2010, 2026],
                    ticktext=["2010년", "2026년"]
                ),
                hovermode="closest",
                template="plotly_white",
                height=600,
                legend_title="학교 및 회귀 직선"
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

            # 결과 표
            st.subheader("학교별 회귀 분석 결과")

            result_df = pd.DataFrame(
                regression_results
            )

            st.dataframe(
                result_df.style.format({
                    "2010년 학생 수": "{:,.0f}명",
                    "2026년 학생 수": "{:,.0f}명",
                    "학생 수 증감": "{:+,.0f}명",
                    "증감률(%)": "{:+.2f}%",
                    "회귀 직선 기울기": "{:+,.2f}명/년"
                }),
                use_container_width=True,
                hide_index=True
            )

            # 학교별 지표
            st.subheader("두 학교의 학생 수 변화 비교")

            col1, col2 = st.columns(2)

            for col, result in zip(
                [col1, col2],
                regression_results
            ):

                with col:

                    st.markdown(
                        f"### {result['학교']}"
                    )

                    st.metric(
                        "2010년 학생 수",
                        f"{result['2010년 학생 수']:,.0f}명"
                    )

                    st.metric(
                        "2026년 학생 수",
                        f"{result['2026년 학생 수']:,.0f}명"
                    )

                    st.metric(
                        "16년간 학생 수 증감",
                        f"{result['학생 수 증감']:+,.0f}명"
                    )

                    st.metric(
                        "연평균 변화량",
                        f"{result['회귀 직선 기울기']:+,.2f}명"
                    )

    else:

        st.info(
            "비교할 학교를 정확히 2개 선택해 주세요."
        )



# --------------------------------------------------
# 학년별 학생 수 비교
# --------------------------------------------------

st.divider()

st.header("3. 학년별 학생 수 변화")

grade_columns = [
    "1학년 학생수",
    "2학년 학생수",
    "3학년 학생수"
]

grade_summary = (
    df.groupby(["연도", REGION_COLUMN])[grade_columns]
    .mean()
    .reset_index()
)

grade_summary = grade_summary.rename(columns={
    "1학년 학생수": "1학년",
    "2학년 학생수": "2학년",
    "3학년 학생수": "3학년"
})

selected_region = st.selectbox(
    "학년별 비교 지역",
    ["수도권", "비수도권"]
)

grade_part = grade_summary[
    grade_summary[REGION_COLUMN] == selected_region
]

grade_fig = go.Figure()

for grade in ["1학년", "2학년", "3학년"]:

    grade_fig.add_trace(
        go.Bar(
            x=grade_part["연도"],
            y=grade_part[grade],
            name=grade
        )
    )

grade_fig.update_layout(
    title=f"{selected_region} 학교의 학년별 평균 학생 수",
    xaxis_title="연도",
    yaxis_title="평균 학생 수(명)",
    xaxis=dict(
        tickmode="array",
        tickvals=[2010, 2026],
        ticktext=["2010년", "2026년"]
    ),
    barmode="group",
    template="plotly_white",
    height=500
)

st.plotly_chart(
    grade_fig,
    use_container_width=True
)



# --------------------------------------------------
# 시도별 전체 재학생 수 비교
# --------------------------------------------------

st.divider()

st.header("4. 시도별 전체 재학생 수 비교")

st.write(
    "각 시도에 속한 학교들의 재학생 수를 모두 합산하여 "
    "2010년과 2026년의 변화를 비교합니다."
)

# 시도별 학생 수 합계
province_summary = (
    df.groupby(["시도교육청", "연도"])["학생수(계)"]
    .sum()
    .reset_index()
)

# 2010년과 2026년을 가로 방향으로 배치
province_pivot = province_summary.pivot(
    index="시도교육청",
    columns="연도",
    values="학생수(계)"
)

province_pivot = province_pivot.reindex(
    columns=[2010, 2026]
)

# 두 연도 데이터가 모두 있는 시도만 비교
province_pivot = province_pivot.dropna(
    subset=[2010, 2026]
)

# 증감 인원과 증감률
province_pivot["학생 수 증감"] = (
    province_pivot[2026] - province_pivot[2010]
)

province_pivot["증감률(%)"] = np.where(
    province_pivot[2010] != 0,
    province_pivot["학생 수 증감"]
    / province_pivot[2010] * 100,
    np.nan
)

province_result = province_pivot.reset_index()

province_result = province_result.rename(
    columns={
        "시도교육청": "시도",
        2010: "2010년 재학생 수",
        2026: "2026년 재학생 수"
    }
)

# 학생 수 증감 기준 정렬
province_result = province_result.sort_values(
    "학생 수 증감",
    ascending=False
)

# 전체 시도별 비교 그래프
st.subheader("① 시도별 재학생 수 비교")

province_fig = go.Figure()

province_fig.add_trace(
    go.Bar(
        x=province_result["시도"],
        y=province_result["2010년 재학생 수"],
        name="2010년",
        marker_color="#2878B5"
    )
)

province_fig.add_trace(
    go.Bar(
        x=province_result["시도"],
        y=province_result["2026년 재학생 수"],
        name="2026년",
        marker_color="#E87532"
    )
)

province_fig.update_layout(
    title="시도별 전체 재학생 수: 2010년 vs 2026년",
    xaxis_title="시도교육청",
    yaxis_title="전체 재학생 수(명)",
    barmode="group",
    template="plotly_white",
    height=600,
    xaxis=dict(
        tickangle=-35
    )
)

st.plotly_chart(
    province_fig,
    use_container_width=True
)

# 증감 비교 표
st.subheader("② 시도별 재학생 수 증감")

st.dataframe(
    province_result.style.format({
        "2010년 재학생 수": "{:,.0f}명",
        "2026년 재학생 수": "{:,.0f}명",
        "학생 수 증감": "{:+,.0f}명",
        "증감률(%)": "{:+.2f}%"
    }),
    use_container_width=True,
    hide_index=True
)

# 증가 및 감소 순위
st.subheader("③ 재학생 수 증가·감소 순위")

col1, col2 = st.columns(2)

with col1:

    st.markdown("#### 학생 수 증가 TOP 5")

    increase_top = province_result.nlargest(
        5, "학생 수 증감"
    )

    st.dataframe(
        increase_top[
            ["시도", "학생 수 증감", "증감률(%)"]
        ].style.format({
            "학생 수 증감": "{:+,.0f}명",
            "증감률(%)": "{:+.2f}%"
        }),
        use_container_width=True,
        hide_index=True
    )

with col2:

    st.markdown("#### 학생 수 감소 TOP 5")

    decrease_top = province_result.nsmallest(
        5, "학생 수 증감"
    )

    st.dataframe(
        decrease_top[
            ["시도", "학생 수 증감", "증감률(%)"]
        ].style.format({
            "학생 수 증감": "{:+,.0f}명",
            "증감률(%)": "{:+.2f}%"
        }),
        use_container_width=True,
        hide_index=True
    )

# 시도별 학생 수 증감 그래프
st.subheader("④ 시도별 재학생 수 증감 그래프")

change_fig = go.Figure()

change_fig.add_trace(
    go.Bar(
        x=province_result["시도"],
        y=province_result["학생 수 증감"],
        marker_color=[
            "#2878B5" if value >= 0 else "#E87532"
            for value in province_result["학생 수 증감"]
        ],
        text=[
            f"{value:+,.0f}명"
            for value in province_result["학생 수 증감"]
        ],
        textposition="outside",
        name="학생 수 증감"
    )
)

change_fig.add_hline(
    y=0,
    line_color="gray",
    line_dash="dash"
)

change_fig.update_layout(
    title="2010년 대비 2026년 시도별 재학생 수 증감",
    xaxis_title="시도교육청",
    yaxis_title="학생 수 증감(명)",
    template="plotly_white",
    height=550,
    showlegend=False,
    xaxis=dict(tickangle=-35)
)

st.plotly_chart(
    change_fig,
    use_container_width=True
)



# --------------------------------------------------
# 데이터 해석 안내
# --------------------------------------------------

st.divider()

st.header("4. 분석 시 유의사항")

st.markdown("""
- 수도권은 서울특별시, 경기도, 인천광역시로 구분합니다.
- 비수도권은 그 외 지역으로 구분합니다.
- 산점도의 한 점은 한 학교의 한 연도 학생 수를 의미합니다.
- 회귀 직선은 학교별 학생 수 관측값을 바탕으로 계산합니다.
- 학교별 증감 비교는 두 연도에 모두 존재하는 학교만 대상으로 합니다.
- 학교명이나 지역명이 바뀐 경우 동일 학교로 자동 연결되지 않을 수 있습니다.
- 학년별 그래프는 학교당 평균 학생 수를 나타냅니다.
- 이 분석은 2010년과 2026년 두 시점의 비교이므로, 중간 연도의 변화까지 설명하지는 않습니다.
""")

st.caption(
    "데이터 출처: jmj0125-data/st_project GitHub 저장소"
)


