import os
import sys
import streamlit as st
import pandas as pd
import plotly.express as px

# --- Add parent folder to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from utils import load_data, query_data_insights, serpapi_search, openai_chat_completion

# --- Detect CSV
SAMPLE_CSV = os.path.join(os.path.dirname(__file__), "../data/emissions_sample.csv")
FULL_CSV   = os.path.join(os.path.dirname(__file__), "../data/owid-co2-data.csv")

if os.path.exists(SAMPLE_CSV):
    DATA_PATH = SAMPLE_CSV
elif os.path.exists(FULL_CSV):
    DATA_PATH = FULL_CSV
else:
    raise FileNotFoundError("Neither sample nor full CSV dataset found!")

# --- Load data
df = load_data(DATA_PATH)

# --- Streamlit page config
st.set_page_config(layout="wide", page_title="Emissions Dashboard — HackForward 2025")

# --- Header
st.markdown("<h1 style='text-align:center'>🌍 Emissions Dashboard — Stride Labs: HackForward 2025</h1>", unsafe_allow_html=True)
st.markdown("<p style='text-align:center'>Interactive dashboard with chat assistant for dataset insights.</p>", unsafe_allow_html=True)
st.markdown("---")

# --- Sidebar filters
st.sidebar.header("Filters & Submission")
countries = ["All"] + sorted(df['country'].unique())
selected_country = st.sidebar.selectbox("Country", countries)
selected_sectors = st.sidebar.multiselect(
    "Sectors (leave empty for all)",
    sorted(df['sector'].unique()),
    default=sorted(df['sector'].unique())
)
year_range = st.sidebar.slider(
    "Year range",
    int(df.year.min()),
    int(df.year.max()),
    (int(df.year.min()), int(df.year.max()))
)

# --- Filter dataset
mask = df['year'].between(year_range[0], year_range[1])
if selected_country != "All":
    mask &= df['country'] == selected_country
if selected_sectors:
    mask &= df['sector'].isin(selected_sectors)
dff = df[mask].copy()

# --- Metrics
st.subheader("Key Metrics")
col1, col2, col3, col4 = st.columns(4)
total_em = dff['emissions_mt'].sum()
top_country = dff.groupby('country')['emissions_mt'].sum().idxmax()
top_sector = dff.groupby('sector')['emissions_mt'].sum().idxmax()
trend_yearly = dff.groupby('year')['emissions_mt'].sum().sort_index()
pct_change = ((trend_yearly.iloc[-1] - trend_yearly.iloc[0]) / trend_yearly.iloc[0] * 100) if len(trend_yearly) > 1 and trend_yearly.iloc[0] != 0 else 0

col1.metric("Total emissions (mt)", f"{total_em:,.2f}")
col2.metric("Top country (selected)", top_country, f"{dff.groupby('country')['emissions_mt'].sum()[top_country]:.2f}")
col3.metric("Top sector (selected)", top_sector, f"{dff.groupby('sector')['emissions_mt'].sum()[top_sector]:.2f}")
col4.metric(f"Change ({trend_yearly.index[0]}→{trend_yearly.index[-1]})", f"{pct_change:.1f}%", delta=f"{pct_change:.1f}%")

st.markdown("---")

# --- Main layout
main_col, chat_col = st.columns([3,1])

with main_col:
    st.subheader("Visualizations")
    yearly = dff.groupby('year')['emissions_mt'].sum().reset_index()
    st.plotly_chart(px.line(yearly, x='year', y='emissions_mt', markers=True, title="Total Emissions by Year"), use_container_width=True)

    area_df = dff.groupby(['year','sector'], as_index=False)['emissions_mt'].sum()
    if len(area_df['year'].unique()) > 1:
        st.plotly_chart(px.area(area_df, x='year', y='emissions_mt', color='sector', line_group='sector', title="Sector-wise Emissions Over Time"), use_container_width=True)
    else:
        st.info("Select a wider year range to see sector trends.")

    by_sector = dff.groupby('sector')['emissions_mt'].sum().reset_index().sort_values('emissions_mt', ascending=False)
    st.plotly_chart(px.bar(by_sector, x='sector', y='emissions_mt', title="Emissions by Sector", text_auto='.2s'), use_container_width=True)

    st.markdown("---")
    st.subheader("Data (filtered)")
    st.dataframe(dff.reset_index(drop=True), use_container_width=True)
    st.download_button("Download filtered CSV", data=dff.to_csv(index=False).encode('utf-8'), file_name="emissions_filtered.csv", mime="text/csv")

    st.markdown("---")
    st.subheader("Auto-generated insights")
    insights = query_data_insights(dff)
    for i in insights:
        st.write("-", i)

with chat_col:
    st.subheader("Chat & Explore")
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    user_input = st.text_input("Ask a question:", key="chat_input", placeholder="Type here…")
    if st.button("Send", key="chat_send") and user_input:
        st.session_state.chat_history.append({"role":"user","content":user_input})
        local_answer = query_data_insights(dff, question=user_input)
        final_answer = local_answer

        openai_key = os.getenv("OPENAI_API_KEY", "")
        serp_key = os.getenv("SERPAPI_API_KEY", "")
        if openai_key:
            web_text = ""
            if serp_key:
                try:
                    results = serpapi_search(user_input, serp_key, num=3)
                    web_text = "\n".join([f"- {r['title']}: {r['snippet']}" for r in results])
                except Exception as e:
                    web_text = f"(SERPAPI search failed: {e})"
            prompt = f"""
You are an assistant for emissions data. User asked: "{user_input}"
Use dataset insights and optional web search to answer clearly.

DATA_INSIGHTS:
{local_answer}

WEB_SEARCH:
{web_text}
"""
            try:
                final_answer = openai_chat_completion(prompt, openai_key)
            except Exception as e:
                final_answer = f"(OpenAI request failed: {e})\n\nLocal insight:\n{local_answer}"
        st.session_state.chat_history.append({"role":"assistant","content":final_answer})

    for msg in st.session_state.chat_history[::-1]:
        role = "Assistant" if msg['role']=="assistant" else "You"
        st.markdown(f"**{role}:** {msg['content']}")
