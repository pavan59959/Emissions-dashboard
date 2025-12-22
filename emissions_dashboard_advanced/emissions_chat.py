# emissions_chat.py
import os
import streamlit as st
import pandas as pd
from pathlib import Path
import re

# import helpers from utils.py (ensure you replaced utils.py with the fixed version)
from utils import ensure_df, prepare_sector_melt, Retriever, detect_anomalies, query_sql

# Optional LLM (Gemini). If you prefer OpenAI adjust code where noted.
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

# If you want OpenAI instead, set OPENAI_API_KEY and implement calls below.

st.set_page_config(page_title="Emissions Chat", layout="wide")
st.title("🌍 Emissions Chat — Local + Optional LLM")

st.markdown(
    "Ask about emissions (local dataset analysis). "
    "Optional LLM answers if `GEMINI_API_KEY` or `OPENAI_API_KEY` are set."
)

# Load dataset (auto-detect sample/full)
try:
    raw = ensure_df()  # will pick sample or full CSV from ../data
except Exception as e:
    st.error(f"Data load error: {e}")
    st.stop()

# Convert to long format (country, year, sector, emissions_mt)
try:
    df = prepare_sector_melt(raw)
except Exception as e:
    st.error(f"Data preprocess error: {e}")
    st.stop()

# Simple local query helper (fallback to SQL/retriever)
def simple_nl_to_sql(question):
    q = question.lower()
    # top N countries by emissions (optional year)
    m = re.search(r'top\s*(\d+)\s*countries\s*by\s*emissions(?:\s*in\s*(\d{4}))?', q)
    if m:
        n = int(m.group(1))
        year = m.group(2)
        if year:
            return f"SELECT country, SUM(emissions_mt) AS total FROM emissions WHERE year={year} GROUP BY country ORDER BY total DESC LIMIT {n}"
        return f"SELECT country, SUM(emissions_mt) AS total FROM emissions GROUP BY country ORDER BY total DESC LIMIT {n}"

    # total emissions in <country> [between YYYY and YYYY]
    m = re.search(r"total emissions in ([a-zA-Z &()'.-]+?)(?: between (\d{4}) and (\d{4}))?$", q)
    if m:
        country = m.group(1).strip().title()
        if m.group(2) and m.group(3):
            return f"SELECT SUM(emissions_mt) AS total FROM emissions WHERE country='{country}' AND year BETWEEN {m.group(2)} AND {m.group(3)}"
        return f"SELECT SUM(emissions_mt) AS total FROM emissions WHERE country='{country}'"

    return None

def local_trend_answer(df_local, question):
    q = question.lower()
    if any(k in q for k in ("trend", "increase", "decrease")):
        yearly = df_local.groupby('year')['emissions_mt'].sum().sort_index()
        if len(yearly) >= 2:
            first, last = yearly.iloc[0], yearly.iloc[-1]
            pct = ((last - first) / first * 100) if first != 0 else 0
            direction = "increasing" if pct > 0 else "decreasing" if pct < 0 else "stable"
            return f"Emissions trend ({yearly.index[0]}→{yearly.index[-1]}): {direction} ({first:.2f} → {last:.2f}, {pct:.1f}% change)"
    return None

# Retriever (cache)
@st.cache_data
def make_retriever(df_local):
    docs = df_local.apply(lambda r: f"{r['country']} {int(r['year'])} {r['sector']} {r['emissions_mt']}", axis=1).tolist()
    return Retriever(docs)

retriever = make_retriever(df)

# Chat UI
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []

cols = st.columns([3, 1])
with cols[0]:
    user_q = st.text_input("Ask anything about this dataset (NL→SQL supported):", key="chat_q")
    if st.button("Send Query"):
        if user_q and user_q.strip():
            st.session_state.chat_history.append({"role":"user","content":user_q})

            # 1) Try NL -> SQL
            sql = simple_nl_to_sql(user_q)
            if sql:
                try:
                    res = query_sql(df, sql)
                    st_ans = f"Executed SQL: {sql}\nResults:\n{res.to_string(index=False)}"
                    st.session_state.chat_history.append({"role":"assistant","content":st_ans})
                except Exception as e:
                    st.session_state.chat_history.append({"role":"assistant","content":f"SQL error: {e}"})
                # done
            else:
                # 2) Try quick trend answer
                trend = local_trend_answer(df, user_q)
                if trend:
                    st.session_state.chat_history.append({"role":"assistant","content":trend})
                else:
                    # 3) Retriever fallback
                    hits = retriever.query(user_q, topk=5)
                    if hits:
                        txt = "Top local matches:\n" + "\n".join([f"- {h[0][:160]}... (score {h[1]:.3f})" for h in hits])
                    else:
                        txt = "No local matches found."

                    # 4) Optional LLM enrichment (Gemini)
                    final = txt
                    if GEMINI_AVAILABLE:
                        try:
                            preview = df.head(100).to_string()
                            prompt = f"You are an emissions data expert. User asked: {user_q}\n\nDataset preview:\n{preview}\n\nLocal matches:\n{txt}\n\nAnswer concisely."
                            model = genai.GenerativeModel("gemini-1.5-flash")
                            resp = model.generate_content(prompt)
                            final = f"{resp.text}\n\n(Local evidence)\n{txt}"
                        except Exception as e:
                            final = f"(Gemini failed: {e})\n\n{txt}"

                    st.session_state.chat_history.append({"role":"assistant","content":final})

with cols[1]:
    st.subheader("Chat history")
    if st.button("Clear history"):
        st.session_state.chat_history = []
    for m in st.session_state.chat_history[::-1]:
        role = "Assistant" if m["role"]=="assistant" else "You"
        st.markdown(f"**{role}:** {m['content']}")

# Small helper panel: quick stats and anomaly button
st.markdown("---")
c1, c2, c3 = st.columns(3)
c1.metric("Rows", len(df))
c2.metric("Countries", df['country'].nunique())
c3.metric("Sectors", df['sector'].nunique())

if st.button("Detect anomalies (IsolationForest)"):
    with st.spinner("Detecting anomalies..."):
        anomalies = detect_anomalies(df)
    if not anomalies:
        st.info("No anomalies detected (or not enough data per country).")
    else:
        for a in anomalies:
            st.write(f"**{a['country']}** → anomalous years: {', '.join(map(str, a['anomalies']))}")

st.markdown("---")
st.caption("Emissions Chat — local NL→SQL, retriever, optional Gemini. Make sure data/ has emissions_sample.csv or owid-co2-data.csv.")
