import streamlit as st
import pandas as pd
import numpy as np
import altair as alt

# ---------------------------------------------------------
# 1. 페이지 설정 및 사이드바 (전통 세무법인 컨셉)
# ---------------------------------------------------------
st.set_page_config(page_title="예원 세무법인 전처리 시스템", page_icon="🧾", layout="wide")

st.sidebar.title("🧾 예원 세무법인 강북지점")
st.sidebar.markdown("**기장 전처리 & 증빙 대사 시스템**")
# 💡 수정 포인트: n8n, AI 대신 대한민국 표준 세무 프로그램 언급
st.sidebar.caption("더존 SmartA / 위하고 업로드용 데이터 정제 모듈 v1.0")
st.sidebar.divider()

# 수임 거래처 선택
client_list = ["(주)강북식자재 (도소매업)", "제일메디컬의원 (의료업)", "대명건설 (건설업)"]
selected_client = st.sidebar.selectbox("📂 수임 거래처 선택", client_list)
selected_month = st.sidebar.selectbox("📅 기장 월 선택", ["2026년 4월", "2026년 5월"])

# ---------------------------------------------------------
# 2. 더미 데이터 로드 (통장 내역 vs 홈택스 증빙 내역)
# ---------------------------------------------------------
@st.cache_data
def load_data(client_name):
    # 1. 거래처 은행 통장 출금 내역 (사장님이 엑셀로 준 데이터)
    bank_data = pd.DataFrame({
        '거래일자': ['2026-05-01', '2026-05-02', '2026-05-08', '2026-05-15', '2026-05-20', '2026-05-25'],
        '적요(출금처)': ['이마트(식자재)', '(주)원두커피로스터스', '당근마켓(비품)', '배달의민족', '서울수도사업소', '개인계좌이체(알바비)'],
        '출금액': [150000, 450000, 30000, 88000, 45000, 300000]
    })
    
    # 2. 홈택스/카드사 스크래핑 적격증빙 내역 (전자세금계산서, 현금영수증, 법인카드)
    ev_data = pd.DataFrame({
        '거래일자': ['2026-05-01', '2026-05-02', '2026-05-15', '2026-05-20'],
        '증빙유형': ['법인카드', '전자세금계산서', '전자세금계산서', '지로/공과금'],
        '공급자명': ['이마트', '(주)원두커피로스터스', '(주)우아한형제들', '서울시수도사업소'],
        '출금액': [150000, 450000, 88000, 45000] # 통장 금액과 일치하는 키 값
    })
    
    return bank_data, ev_data

bank_df, ev_df = load_data(selected_client)

# ---------------------------------------------------------
# 3. 핵심 자동화 로직: 통장 내역과 증빙 내역 대사 (병합)
# ---------------------------------------------------------
# 거래일자와 출금액을 기준으로 Left Join
recon_df = pd.merge(bank_df, ev_df, on=['거래일자', '출금액'], how='left')

# 증빙유형이 결측치(NaN)면 '미증빙(누락)', 있으면 '증빙완료'로 상태 분류
recon_df['증빙상태'] = np.where(recon_df['증빙유형'].isna(), '🔴 미증빙 (확인요망)', '🟢 증빙완료')
recon_df['증빙유형'] = recon_df['증빙유형'].fillna('증빙 없음')
recon_df['공급자명'] = recon_df['공급자명'].fillna('-')

# ---------------------------------------------------------
# 4. 화면 구성: 대시보드
# ---------------------------------------------------------
st.title(f"🔍 {selected_client} 증빙 대사 대시보드")
st.markdown("더존 프로그램에 전표를 자동 전송하기 전, 수임 거래처의 은행 입출금 내역과 홈택스 적격증빙 자료를 **사전 대사하여 누락을 방지**합니다.")

# KPI 지표 계산
total_withdrawal = recon_df['출금액'].sum()
evidenced_amount = recon_df[recon_df['증빙상태'] == '🟢 증빙완료']['출금액'].sum()
missing_amount = recon_df[recon_df['증빙상태'] == '🔴 미증빙 (확인요망)']['출금액'].sum()
missing_count = len(recon_df[recon_df['증빙상태'] == '🔴 미증빙 (확인요망)'])

col1, col2, col3 = st.columns(3)
col1.metric("총 출금액 (통장 기준)", f"₩ {total_withdrawal:,.0f}")
col2.metric("적격증빙 확인액 (홈택스)", f"₩ {evidenced_amount:,.0f}", f"{(evidenced_amount/total_withdrawal)*100:.1f}% 일치 (더존 업로드 가능)")
col3.metric("🚨 미증빙 누락액 (요청 대상)", f"₩ {missing_amount:,.0f}", f"-{missing_count}건 누락", delta_color="inverse")

st.divider()

# 탭 구성 (시각화 / 대사 상세표 / 미증빙 추출)
tab1, tab2 = st.tabs(["📊 대사 현황 요약", "📋 상세 대사표 및 카톡 요청기"])

with tab1:
    st.subheader("비용 지출 대비 적격증빙 수취율")
    
    chart_data = recon_df.groupby('증빙상태')['출금액'].sum().reset_index()
    
    pie_chart = alt.Chart(chart_data).mark_arc(innerRadius=70).encode(
        theta=alt.Theta(field="출금액", type="quantitative"),
        color=alt.Color(field="증빙상태", type="nominal", scale=alt.Scale(domain=['🟢 증빙완료', '🔴 미증빙 (확인요망)'], range=['#2e7d32', '#d32f2f'])),
        tooltip=['증빙상태', alt.Tooltip('출금액:Q', format=',')]
    ).properties(height=300)
    
    st.altair_chart(pie_chart, use_container_width=True)

with tab2:
    st.subheader("전체 통장 지출내역 대사 결과")
    
    filter_status = st.radio("필터링", ["전체 보기", "🔴 미증빙 내역만 보기"], horizontal=True)
    
    if filter_status == "🔴 미증빙 내역만 보기":
        display_df = recon_df[recon_df['증빙상태'] == '🔴 미증빙 (확인요망)']
    else:
        display_df = recon_df
        
    st.dataframe(
        display_df[['거래일자', '적요(출금처)', '출금액', '증빙상태', '증빙유형', '공급자명']],
        column_config={
            "출금액": st.column_config.NumberColumn(format="₩ %,d")
        },
        use_container_width=True, hide_index=True
    )
    
    # 💡 수정 포인트: 더존 업로드를 위한 실무적 멘트로 변경
    if filter_status == "🔴 미증빙 내역만 보기" and missing_count > 0:
        st.markdown("### 💬 거래처(사장님) 증빙 요청 메시지 자동 생성")
        st.info("💡 **[실무 적용 포인트]** 더존에 결산 전표를 입력하기 전, 거래처에 누락된 증빙을 요청하여 가산세 리스크를 방지합니다.")
        
        msg = f"안녕하세요, {selected_client} 대표님!\n예원 세무법인 강북지점 담당자입니다.\n\n{selected_month} 장부 기장 중 아래 출금 내역에 대한 영수증(증빙)이 누락되어 확인 요청드립니다.\n\n"
        for idx, row in display_df.iterrows():
            msg += f"- {row['거래일자']} / {row['적요(출금처)']} / {row['출금액']:,}원\n"
        
        msg += "\n해당 내역의 카드 영수증, 간이 영수증 또는 이체 내역서(인건비 등)를 사진으로 찍어서 보내주시면 즉시 더존 장부에 반영하겠습니다!"
        
        st.code(msg, language="text")