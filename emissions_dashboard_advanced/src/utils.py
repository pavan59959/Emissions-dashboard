# utils.py
import os
import pandas as pd
import requests

# ------------------------
# --- Data Loading ---
# ------------------------

BASE_DIR = os.path.dirname(__file__)
SAMPLE_CSV = os.path.join(BASE_DIR, "data", "emissions_sample.csv")
FULL_CSV   = os.path.join(BASE_DIR, "data", "owid-co2-data.csv")

def load_data(path=None):
    """
    Load emissions data. Automatically falls back to OWID dataset if sample CSV missing.
    """
    if path is None:
        if os.path.exists(SAMPLE_CSV):
            path = SAMPLE_CSV
        elif os.path.exists(FULL_CSV):
            path = FULL_CSV
        else:
            raise FileNotFoundError("Neither sample nor OWID CSV dataset found!")

    df = pd.read_csv(path)

    # Ensure required columns exist
    required_cols = ['country', 'year', 'emissions_mt']
    for col in required_cols:
        if col not in df.columns:
            raise Exception(f"Dataset missing required column: {col}")

    # Add default 'sector' column if missing
    if 'sector' not in df.columns:
        df['sector'] = 'All'

    # Ensure types
    df['year'] = pd.to_numeric(df['year'], errors='coerce')
    df['emissions_mt'] = pd.to_numeric(df['emissions_mt'], errors='coerce')
    df.dropna(subset=['year', 'emissions_mt'], inplace=True)

    return df

# ------------------------
# --- Data Insights ---
# ------------------------

def query_data_insights(df, question=None):
    """
    Return insights or answer simple questions about emissions data.
    """
    if df.empty:
        return ["No data available for the selected filters."]

    # General summary if no question
    if question is None:
        total = df['emissions_mt'].sum()
        top_country = df.groupby('country')['emissions_mt'].sum().idxmax()
        top_sector = df.groupby('sector')['emissions_mt'].sum().idxmax()
        return [
            f"Total emissions in selected filters: {total:.2f} mt",
            f"Top country: {top_country}",
            f"Top sector: {top_sector}"
        ]

    q = question.lower()

    # Sector question
    if "sector" in q and ("most" in q or "highest" in q):
        top = df.groupby('sector')['emissions_mt'].sum().idxmax()
        val = df.groupby('sector')['emissions_mt'].sum().max()
        return f"The top sector is {top} with {val:.2f} mt"

    # Country question
    if "country" in q and ("most" in q or "highest" in q):
        top = df.groupby('country')['emissions_mt'].sum().idxmax()
        val = df.groupby('country')['emissions_mt'].sum().max()
        return f"The top country is {top} with {val:.2f} mt"

    # Trend question
    if any(k in q for k in ["trend", "increase", "decrease"]):
        yearly = df.groupby('year')['emissions_mt'].sum().sort_index()
        first, last = yearly.iloc[0], yearly.iloc[-1]
        pct = ((last - first) / first) * 100 if first != 0 else 0
        direction = "increasing" if pct > 0 else "decreasing" if pct < 0 else "stable"
        return f"Emissions trend over selected years is {direction}: {first:.2f} → {last:.2f} mt ({pct:.1f}% change)"

    # Country + sector specific
    for country in df['country'].unique():
        if country.lower() in q and "sector" in q:
            by_sector = df[df['country']==country].groupby('sector')['emissions_mt'].sum()
            top = by_sector.idxmax()
            val = by_sector.max()
            return f"In {country}, top sector is {top} with {val:.2f} mt"

    # Fallback
    total = df['emissions_mt'].sum()
    top_country = df.groupby('country')['emissions_mt'].sum().idxmax()
    top_sector = df.groupby('sector')['emissions_mt'].sum().idxmax()
    return f"Total: {total:.2f} mt | Top country: {top_country} | Top sector: {top_sector}"

# ------------------------
# --- Web Helpers ---
# ------------------------

def serpapi_search(query, serpapi_key, num=3):
    if not serpapi_key:
        return []
    params = {"q": query, "api_key": serpapi_key, "engine": "google", "num": num}
    resp = requests.get("https://serpapi.com/search", params=params, timeout=10)
    data = resp.json()
    results = []
    for item in data.get("organic_results", [])[:num]:
        results.append({
            "title": item.get("title"),
            "link": item.get("link"),
            "snippet": item.get("snippet","")[:300]
        })
    return results

def openai_chat_completion(prompt, openai_key, model="gpt-4o-mini"):
    try:
        import openai
    except Exception:
        return "(OpenAI package not installed)"
    openai.api_key = openai_key
    try:
        resp = openai.ChatCompletion.create(
            model=model,
            messages=[
                {"role":"system","content":"You are a helpful assistant for an emissions dashboard."},
                {"role":"user","content":prompt}
            ],
            max_tokens=500,
            temperature=0.2
        )
        return resp['choices'][0]['message']['content'].strip()
    except Exception as e:
        return f"(OpenAI request failed: {e})"
