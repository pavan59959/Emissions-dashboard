# advanced_dashboard_fixed_modern.py
import os
import time
import streamlit as st
import pandas as pd
import plotly.express as px
from utils import ensure_df, prepare_sector_melt, Retriever, detect_anomalies, query_sql

# Optional Gemini API
try:
    import google.generativeai as genai
    GEMINI_AVAILABLE = True
    gen_key = os.getenv("GEMINI_API_KEY", "")
    if gen_key:
        genai.configure(api_key=gen_key)
    else:
        GEMINI_AVAILABLE = False
except Exception:
    GEMINI_AVAILABLE = False

st.set_page_config(page_title="Emissions Intelligence — Advanced", layout="wide")

# ----------------- Styling -----------------
st.markdown("""
<style>
.stApp { background-color: #0f1724; color: #e6eef6; }

.card {
    background: linear-gradient(
        135deg,
        rgba(255,255,255,0.03),
        rgba(255,255,255,0.01)
    );
    padding:12px;
    border-radius:12px;
    box-shadow: 0 4px 10px rgba(2,6,23,0.6);
}

/* Chat styles */
.chat-container {
    max-height:420px;
    overflow-y:auto;
    padding:8px;
}

.chat-row {
    display:flex;
    margin:6px 0;
}

.chat-user {
    justify-content:flex-end;
}

.chat-assistant {
    justify-content:flex-start;
}

.bubble {
    max-width:75%;
    padding:12px 16px;
    border-radius:20px;
    position:relative;
    font-size:14px;
    line-height:1.4;
}

.chat-user .bubble {
    background: linear-gradient(135deg,#0ea5a0,#14b8a6);
    color:white;
}

.chat-assistant .bubble {
    background: linear-gradient(135deg,#1f2937,#374151);
    color:#e6eef6;
    border:1px solid rgba(255,255,255,0.03);
}

.bubble:hover {
    box-shadow:0 6px 15px rgba(0,0,0,0.3);
    transform: translateY(-2px);
    transition:0.2s;
}

.timestamp {
    font-size:11px;
    color:#9aa7b2;
    position:absolute;
    bottom:-16px;
    right:8px;
}

.left-panel {
    padding-right:12px;
}

.right-panel {
    padding-left:12px;
}
</style>
""", unsafe_allow_html=True)


# ----------------- Load Data -----------------
st.title("🌍 Emissions Intelligence — Advanced")
st.write("Map + Chat + Charts — click/select a country to explore.")

try:
    raw = ensure_df()
except Exception as e:
    st.error("Data load error: " + str(e))
    st.stop()

try:
    df = prepare_sector_melt(raw)
except Exception as e:
    st.error("Data preprocess error: " + str(e))
    st.stop()

# Convert emissions_mt to numeric (fix groupby errors)
df['emissions_mt'] = pd.to_numeric(df['emissions_mt'], errors='coerce')
df = df.dropna(subset=['emissions_mt'])

# ----------------- Sidebar -----------------
st.sidebar.header("Controls & Filters")
min_year = int(df['year'].min())
max_year = int(df['year'].max())
year_range = st.sidebar.slider("Year range", min_year, max_year, (min_year, max_year), step=1)

sectors = ["All"] + sorted(df['sector'].unique())
selected_sector = st.sidebar.selectbox("Sector filter", sectors, index=0)

countries = ["All"] + sorted(df['country'].unique())
selected_country = st.sidebar.selectbox("Select country (or click on map)", countries, index=0)

use_llm = st.sidebar.checkbox("Enable LLM answers (Gemini/OpenAI)", value=False)
if use_llm and not GEMINI_AVAILABLE:
    st.sidebar.info("Gemini not configured. Set GEMINI_API_KEY.")

# ----------------- Filter Function -----------------
def filter_df(df_in, year_range, country, sector):
    mask = df_in['year'].between(year_range[0], year_range[1])
    if country and country != "All":
        mask &= df_in['country'] == country
    if sector and sector != "All":
        mask &= df_in['sector'] == sector
    return df_in[mask].copy()

dff = filter_df(df, year_range, selected_country, selected_sector)

# ----------------- Layout -----------------
left_col, right_col = st.columns([2, 1])

# ---------- LEFT: MAP ----------
with left_col:
    st.markdown("<div class='card left-panel'>", unsafe_allow_html=True)

    map_df = df[df['year'].between(year_range[0], year_range[1])]
    if selected_sector != "All":
        map_df = map_df[map_df['sector'] == selected_sector]

    map_agg = map_df.groupby('country')['emissions_mt'].sum().reset_index()

    fig = px.choropleth(
        map_agg,
        locations="country",
        locationmode="country names",
        color="emissions_mt",
        hover_name="country",
        hover_data={'emissions_mt':':,.0f'},
        color_continuous_scale="YlOrRd",
        title=f"Emissions by Country ({year_range[0]}–{year_range[1]}) — Sector: {selected_sector}"
    )

    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        geo=dict(showframe=False, showcountries=True),
        margin=dict(l=0, r=0, t=40, b=0)
    )
    st.plotly_chart(fig, use_container_width=True)
    st.markdown("<div style='margin-top:8px; color:#cbd5e1;'>Tip: select a country from the right panel dropdown.</div>",
                unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)

# ---------- RIGHT: CHAT ----------
with right_col:
    st.markdown("<div class='card right-panel'>", unsafe_allow_html=True)
    st.subheader("Explorer & Chat")
    st.markdown(f"**Selected country:** {selected_country}")

    if selected_country == "All":
        top_country = map_agg.sort_values("emissions_mt", ascending=False).head(1)
        if not top_country.empty:
            st.markdown(
                f"**Top country (selected filters):** {top_country.iloc[0]['country']} — {int(top_country.iloc[0]['emissions_mt'])} mt"
            )
    else:
        st.markdown(f"Showing data for **{selected_country}**")

    dff = filter_df(df, year_range, selected_country, selected_sector)
    st.metric("Filtered rows", len(dff))
    st.metric("Total emissions (filtered)", f"{int(dff['emissions_mt'].sum())} mt")
    st.markdown("---")

    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    user_text = st.text_input("Ask a question about the dataset or type commands", key="main_chat_input")

    col_send, col_clear = st.columns([1,1])
    with col_send:
        if st.button("Send"):
            if user_text.strip() != "":
                st.session_state.chat_history.append(
                    {"role": "user", "content": user_text, "time": time.strftime("%H:%M:%S")}
                )

                from ai_agent import simple_nl_to_sql
                sql = simple_nl_to_sql(user_text)

                if sql:
                    try:
                        res = query_sql(dff, sql)
                        answer = "Executed SQL: " + sql + "\n\nResults:\n" + res.to_string(index=False)
                    except Exception as e:
                        answer = "SQL execute failed: " + str(e)
                else:
                    yearly = dff.groupby('year')['emissions_mt'].sum().sort_index()
                    if any(k in user_text.lower() for k in ["trend", "increase", "decrease"]) and len(yearly) >= 2:
                        first = yearly.iloc[0]
                        last = yearly.iloc[-1]
                        pct = ((last - first) / first * 100) if first != 0 else 0
                        direction = "increasing" if pct > 0 else "decreasing" if pct < 0 else "stable"
                        answer = f"Emissions trend ({yearly.index[0]}→{yearly.index[-1]}): {direction} ({round(first,2)} → {round(last,2)}, {round(pct,1)}%)"
                    else:
                        retriever = Retriever(
                            dff.apply(lambda r: f"{r['country']} {int(r['year'])} {r['sector']} {r['emissions_mt']}", axis=1).tolist()
                        )
                        hits = retriever.query(user_text, topk=3)
                        if hits:
                            lines = [f"{h[0][:120]}... (score {round(h[1],3)})" for h in hits]
                            answer = "Local matches:\n" + "\n".join(lines)
                        else:
                            answer = "No direct local answer found."

                if use_llm and GEMINI_AVAILABLE:
                    try:
                        preview = dff.head(50).to_string()
                        prompt = (
                            "You are a helpful emissions data expert.\n"
                            f"User question: {user_text}\n"
                            f"Context dataset preview:\n{preview}\n\n"
                            "Provide a concise answer and cite local evidence."
                        )
                        model = genai.GenerativeModel("gemini-1.5-flash")
                        resp = model.generate_content(prompt)
                        answer = resp.text + "\n\n(Local evidence)\n" + answer
                    except Exception as e:
                        answer = f"(LLM failed: {e})\n\n{answer}"

                st.session_state.chat_history.append(
                    {"role": "assistant", "content": answer, "time": time.strftime("%H:%M:%S")}
                )

    with col_clear:
        if st.button("Clear Chat"):
            st.session_state.chat_history = []

    # ---------- CHAT DISPLAY ----------
    st.markdown("<div class='chat-container'>", unsafe_allow_html=True)
    for msg in st.session_state.chat_history[::-1]:
        content_html = msg["content"].replace("\n","<br>")
        time_html = msg["time"]
        if msg["role"]=="assistant":
            html_block = f"<div class='chat-row chat-assistant'><div class='bubble'>{content_html}<span class='timestamp'>{time_html}</span></div></div>"
        else:
            html_block = f"<div class='chat-row chat-user'><div class='bubble'>{content_html}<span class='timestamp'>{time_html}</span></div></div>"
        st.markdown(html_block, unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)

# ----------------- Charts & Analysis -----------------
st.markdown("---")
tab1, tab2 = st.tabs(["Charts", "Anomalies & Export"])

with tab1:
    st.header("Charts & Trends")
    chart_df = filter_df(df, year_range, selected_country, selected_sector)
    if chart_df.empty:
        st.info("No data for selected filters.")
    else:
        yearly = chart_df.groupby('year')['emissions_mt'].sum().reset_index()
        fig_line = px.line(yearly, x='year', y='emissions_mt', markers=True, title="Total Emissions by Year", template="plotly_dark")
        st.plotly_chart(fig_line, use_container_width=True)

        by_sector = chart_df.groupby('sector')['emissions_mt'].sum().reset_index().sort_values('emissions_mt', ascending=False)
        fig_bar = px.bar(by_sector, x='sector', y='emissions_mt', title="Emissions by Sector", template="plotly_dark")
        st.plotly_chart(fig_bar, use_container_width=True)

with tab2:
    st.header("Anomalies & Export")
    if st.button("Run anomaly detection (IsolationForest)"):
        with st.spinner("Detecting anomalies..."):
            anomalies = detect_anomalies(filter_df(df, year_range, selected_country, selected_sector))
        if not anomalies:
            st.info("No anomalies detected.")
        else:
            for a in anomalies:
                st.write(f"**{a['country']}** → anomalous years: {', '.join(map(str, a['anomalies']))}")

    filtered_csv = filter_df(df, year_range, selected_country, selected_sector).to_csv(index=False)
    st.download_button("Download filtered CSV", data=filtered_csv, file_name="emissions_filtered.csv", mime="text/csv")

st.markdown("---")
st.caption("Advanced map + chat with rounded bubbles, dark theme, and interactive selection.")