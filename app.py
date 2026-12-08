# ============================================================
# B반 HEAT | 온열질환 대시보드 v1
# 질문: 최고기온이 몇 도를 넘으면 온열질환자가 급증할까?
# 데이터: merged.csv (질병관리청 온열질환 + 기상청 ASOS + KOSIS 인구, 2019.08~2025.09, 5~9월)
# ============================================================
import pandas as pd
import plotly.express as px
import streamlit as st

# ---------- 0. 페이지 설정 (반드시 맨 처음) ----------
st.set_page_config(page_title="B반 HEAT | 온열질환 대시보드", page_icon="🌡️", layout="wide")

ORDER = ["28℃ 미만", "28~30℃", "30~33℃", "33~35℃", "35℃ 이상"]
GROUP_COL = {"전체 환자": "환자수", "실외 환자": "실외환자수",
             "남자 환자": "남자환자수", "65세 이상 환자": "고령환자수"}


# ---------- 1. 데이터 읽기 ----------
@st.cache_data
def load_data():
    df = pd.read_csv("merged.csv", parse_dates=["날짜"])
    df["최고기온구간"] = pd.Categorical(df["최고기온구간"], categories=ORDER, ordered=True)
    return df


# ---------- 2. 함수 ----------
def filter_data(df, sidos, period, temp_range, group):
    """사이드바에서 고른 시도·기간·기온 범위에 맞는 행만 남기고, 고른 환자 기준을 '환자' 열로 만든다"""
    start, end = period
    out = df[df["시도"].isin(sidos)
             & (df["연월"] >= start) & (df["연월"] <= end)
             & (df["최고기온"] >= temp_range[0]) & (df["최고기온"] <= temp_range[1])].copy()
    out["환자"] = out[GROUP_COL[group]]
    return out


def kpi(f):
    """KPI 3개: 총 환자 수, 평균 최고기온, 인구 10만 명당 환자 수 (+ 33℃ 이상 날의 환자 비율)"""
    if len(f) == 0 or f["환자"].sum() == 0:
        return 0, 0.0, 0.0, 0.0
    total = int(f["환자"].sum())
    avg_temp = round(f["최고기온"].mean(), 1)
    pop = f.groupby("시도")["인구수"].mean().sum()          # 선택 시도의 평균 인구 합계
    rate = round(total / pop * 100000, 2) if pop > 0 else 0.0
    hot_share = round(f.loc[f["폭염일"] == 1, "환자"].sum() / total * 100, 1)
    return total, avg_temp, rate, hot_share


def make_temp_chart(f):
    """근거 1: 최고기온 구간별 하루 평균 환자 수 막대그래프 (33℃ 기준선)"""
    t = f.groupby("최고기온구간", observed=False)["환자"].mean().reindex(ORDER).fillna(0).round(2).reset_index()
    fig = px.bar(t, x="최고기온구간", y="환자", text="환자",
                 labels={"최고기온구간": "최고기온 구간", "환자": "하루 평균 환자 수(명)"},
                 title="최고기온 구간별 하루 평균 환자 수")
    fig.update_traces(marker_color=["#9db4c0"] * 3 + ["#d1495b"] * 2)
    fig.add_vline(x=2.5, line_dash="dash", line_color="red",
                  annotation_text="33℃ 폭염주의보 기준", annotation_position="top left")
    return fig


def make_region_chart(f):
    """근거 3: 시도별 인구 10만 명당 환자 수 비교 막대그래프"""
    t = f.groupby("시도").agg(환자=("환자", "sum"), 인구=("인구수", "mean")).reset_index()
    t["10만명당 환자 수"] = (t["환자"] / t["인구"] * 100000).round(2)
    t = t.sort_values("10만명당 환자 수")
    fig = px.bar(t, x="10만명당 환자 수", y="시도", orientation="h", text="10만명당 환자 수",
                 title="시도별 인구 10만 명당 환자 수 (선택 기간 합계)",
                 color="10만명당 환자 수", color_continuous_scale="Reds")
    fig.update_layout(coloraxis_showscale=False, yaxis_title="")
    return fig


# ---------- 3. 화면: 사이드바 필터 ----------
df = load_data()
months = sorted(df["연월"].unique())
sido_all = sorted(df["시도"].unique())

st.sidebar.header("🔎 필터")
sidos = st.sidebar.multiselect("시도 선택", sido_all, default=sido_all)
period = st.sidebar.select_slider("기간 선택 (연월)", options=months, value=(months[0], months[-1]))
temp_range = st.sidebar.slider("최고기온 범위(℃)", float(df["최고기온"].min()), float(df["최고기온"].max()),
                               (float(df["최고기온"].min()), float(df["최고기온"].max())), step=0.5)
group = st.sidebar.radio("환자 기준", list(GROUP_COL.keys()))
st.sidebar.caption("자료: 질병관리청 온열질환 감시, 기상청 ASOS, KOSIS 주민등록인구 (5 – 9월)")

# ---------- 4. 화면: 제목 · KPI ----------
st.title("🌡️ 최고기온이 몇 도를 넘으면 온열질환자가 급증할까?")
st.caption("B반 HEAT | 2019.08 – 2025.09, 5 – 9월 시도별 일자료")

f = filter_data(df, sidos, period, temp_range, group)
if len(f) == 0:
    st.warning("선택한 조건에 맞는 데이터가 없습니다. 필터를 바꿔 주세요.")
    st.stop()

total, avg_temp, rate, hot_share = kpi(f)
c1, c2, c3 = st.columns(3)
c1.metric(f"총 환자 수 ({group})", f"{total:,}명", f"33℃ 이상인 날 발생 {hot_share}%", delta_color="off")
c2.metric("평균 최고기온", f"{avg_temp}℃")
c3.metric("인구 10만 명당 환자 수", f"{rate}명")

# ---------- 5. 화면: 차트 2개 ----------
left, right = st.columns(2)
left.plotly_chart(make_temp_chart(f), width="stretch")
right.plotly_chart(make_region_chart(f), width="stretch")

# ---------- 6. 화면: 데이터 보기 ----------
with st.expander("📄 필터된 데이터 보기"):
    st.dataframe(f.drop(columns=["환자"]), width="stretch")
    st.caption(f"{len(f):,}행")
