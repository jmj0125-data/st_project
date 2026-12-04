"연도별 수도권과 비수도권 학교의 재학생 차이" 스트림릿 앱을 만들어 줘. 파일 하나로.
데이터는 10년도와 26년도 총 2개야. 10년도 데이터의 위치는 data/10년도 이고, 링크는 (https://github.com/jmj0125-data/st_project/tree/7089ef486e3436ba181ae594cb2e0bd022b83fe6/data/10%EB%85%84%EB%8F%84)야. 26년도 데이터의 위치는 data/26년도 이고, 링크는 (https://github.com/jmj0125-data/st_project/tree/7089ef486e3436ba181ae594cb2e0bd022b83fe6/data/26%EB%85%84%EB%8F%84)야. 




이 파일의 열에서 사용해야할 부분은 시도교육청, 지역, 학교명, 설립구분, 1학년 학생수, 2학년 학생수, 3학년 학생수, 학생수(계)야.
산점도와 상관계수를 보여 주고, 각 학교마다 학생수를 비교하는 회귀 직선을 함께 표시해 줘. 회귀선은 연도를 독립변수로, 학생수(계)를 종속변수로 설정하여 수도권과 비수도권의 학생 수 변화 추세를 비교해줘.
그래프는 plotly로 그리되 가로축에는 연도를 그대로 보여 줘.
연도는 고른 학교의 10년도와 26년도의 학생수의 차이를 보여줘.
필요한 라이브러리 목록(requirements.txt)도 같이 줘. 버전 숫자 없이 이름만.

35s 동안 처리함

요청한 기능을 하나의 main.py로 구성할게.

앱은 다음과 같은 방식으로 작동하도록 만들겠어.
1. 수도권·비수도권 비교: 2010년과 2026년 학교별 학생 수를 비교해 두 지역의 변화 추세를 분석.
2. 산점도: 가로축은 연도(2010, 2026), 세로축은 학생 수.
3. 회귀 직선: 연도를 독립변수, 학생 수를 종속변수로 설정하고 수도권과 비수도권의 회귀선을 각각 표시.
4. 상관계수: 수도권과 비수도권의 연도와 학생 수 사이의 피어슨 상관계수 표시.
5. 학교별 비교: 학교를 선택하면 2010년과 2026년의 학생 수 및 증감 인원을 표시.
수도권은 서울·경기·인천, 나머지 시도는 비수도권으로 분류할게.
1. main.py 전체 코드
아래 코드는 GitHub 저장소의 폴더 안에 있는 CSV 및 엑셀 파일을 자동으로 찾아 읽도록 구성했어. 따라서 파일 이름을 코드에 일일이 입력할 필요가 없어.
import streamlit as stimport pandas as pdimport numpy as npimport plotly.graph_objects as goimport requestsfrom io import BytesIOfrom urllib.parse import quote# --------------------------------------------------# 기본 설정# --------------------------------------------------st.set_page_config(    page_title="연도별 수도권과 비수도권 학교의 재학생 차이",    page_icon="🏫",    layout="wide")st.title("🏫 연도별 수도권과 비수도권 학교의 재학생 차이")st.caption("2010년과 2026년 학교별 학생 수를 비교하는 데이터 분석")OWNER = "jmj0125-data"REPO = "st_project"COMMIT = "7089ef486e3436ba181ae594cb2e0bd022b83fe6"FOLDERS = {    2010: "data/10년도",    2026: "data/26년도"}REQUIRED_COLUMNS = [    "시도교육청",    "지역",    "학교명",    "설립구분",    "1학년 학생수",    "2학년 학생수",    "3학년 학생수",    "학생수(계)"]REGION_COLUMN = "지역구분"# --------------------------------------------------# 데이터 불러오기# --------------------------------------------------@st.cache_data(ttl=3600)def load_github_files():    api_url = (        f"https://api.github.com/repos/{OWNER}/{REPO}"        f"/git/trees/{COMMIT}?recursive=1"    )    response = requests.get(api_url, timeout=30)    response.raise_for_status()    tree = response.json()["tree"]    all_data = {}
2. requirements.txt
파일 이름을 requirements.txt로 만들고 아래 내용을 넣어 줘.

streamlit
pandas
numpy
plotly
requests
openpyxl
xlrd

3. GitHub 저장소 폴더 구조
다음과 같은 구조로 저장하면 돼.
st_project/
│
├── main.py
├── requirements.txt
│
└── data/
    ├── 10년도/
    │   └── 2010년 데이터 파일들
    │
    └── 26년도/
        └── 2026년 데이터 파일들
4. 분석 결과를 해석할 때 주의할 점
- 상관계수: 연도와 학생 수 사이의 관계를 나타내지만, 학교별 규모 차이에도 영향을 받아.
- 회귀 직선: 두 연도의 학교별 관측값을 이용한 전체적인 변화 추세야.
- 학교별 증감: 동일 학교가 두 연도에 모두 존재하는 경우에만 비교해.
- 학년별 평균: 각 지역 학교의 학년별 평균 학생 수를 비교해.
특히 2010년과 2026년 두 시점만 존재하므로, 중간 연도의 변화까지 확인할 수 있는 것은 아니야.

배포 방법: GitHub에 main.py, requirements.txt를 올린 다음 Streamlit Cloud에서 메인 파일을 main.py로 지정하면 돼.
