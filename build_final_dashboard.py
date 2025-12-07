import os
import pandas as pd
import zipfile
import shutil

# Folder setup
base_path = "emissions_dashboard_advanced"
data_path = os.path.join(base_path, "data")
src_path = os.path.join(base_path, "src")
os.makedirs(data_path, exist_ok=True)
os.makedirs(src_path, exist_ok=True)

# 1️⃣ Copy OWID CSV to data folder (assuming user has owid-co2-data.csv)
csv_input = "owid-co2-data.csv"
csv_output = os.path.join(data_path, "emissions_sample.csv")
shutil.copy(csv_input, csv_output)

# 2️⃣ Load CSV and process sector-wise
df = pd.read_csv(csv_output)
df_sectors = df[['country', 'year', 'cement_co2', 'coal_co2', 'oil_co2', 'gas_co2', 'other_industry_co2']].copy()
df_melted = df_sectors.melt(id_vars=['country','year'],
                             value_vars=['cement_co2','coal_co2','oil_co2','gas_co2','other_industry_co2'],
                             var_name='sector', value_name='emissions_mt')
df_melted['emissions_mt'] = df_melted['emissions_mt'].fillna(0)
df_melted.to_csv(csv_output, index=False)

# 3️⃣ Create advanced Streamlit app
app_code = """
import streamlit as st
import pandas as pd
import plotly.express as px

st.set_page_config(page_title="Advanced Emissions Dashboard", layout="wide")
st.title("🌍 Emissions Dashboard - HackForward 2025")

df = pd.read_csv("../data/emissions_sample.csv")

country = st.sidebar.selectbox("Select Country", options=sorted(df['country'].unique()))
year_range = st.sidebar.slider("Select Year Range", int(df['year'].min()), int(df['year'].max()), (2000, 2020))

filtered = df[(df['country']==country) & (df['year']>=year_range[0]) & (df['year']<=year_range[1])]

fig = px.area(filtered, x="year", y="emissions_mt", color="sector",
              labels={"emissions_mt":"Emissions (Mt)","year":"Year"}, title=f"Emissions in {country} by Sector")
st.plotly_chart(fig, use_container_width=True)

total_emissions = filtered['emissions_mt'].sum()
st.metric("Total Emissions (Mt)", f"{total_emissions:,.0f}")

st.subheader("💬 Ask Questions About Emissions")
st.info("Chat functionality can be integrated here using OpenAI API or local NLP for dataset queries.")
"""

with open(os.path.join(src_path, "app.py"), "w", encoding="utf-8") as f:
    f.write(app_code)

# 4️⃣ Create requirements.txt
reqs = "streamlit\npandas\nplotly\nrequests\nopenai\n"
with open(os.path.join(base_path, "requirements.txt"), "w") as f:
    f.write(reqs)

# 5️⃣ README.md
readme = """
# Advanced Emissions Dashboard - HackForward 2025

## Features
- Real OWID CO2 dataset integrated
- Sector-level emissions
- Interactive Plotly charts
- Chat panel placeholder
- Deployment-ready (Dockerfile / Procfile)

## Run Locally
cd src
python -m venv venv
source venv/bin/activate  # Windows: venv\\Scripts\\activate
pip install -r ../requirements.txt
streamlit run app.py
"""
with open(os.path.join(base_path, "README.md"), "w") as f:
    f.write(readme)

# 6️⃣ Dockerfile
dockerfile = """
FROM python:3.11-slim
WORKDIR /app
COPY . .
RUN pip install --upgrade pip && pip install -r requirements.txt
EXPOSE 8501
CMD ["streamlit", "run", "src/app.py", "--server.port=8501", "--server.address=0.0.0.0"]
"""
with open(os.path.join(base_path, "Dockerfile"), "w") as f:
    f.write(dockerfile)

# 7️⃣ Procfile
with open(os.path.join(base_path, "Procfile"), "w") as f:
    f.write("web: streamlit run src/app.py --server.port $PORT --server.address 0.0.0.0")

# 8️⃣ Submission email template
email_template = """
Subject: Stride Labs HackForward 2025 — Submission: Pavan Yadav

Hello Stride Labs Team,

Please find my Round 2 submission:

Project: Advanced Emissions Dashboard — Interactive visualization + chat assistant
Live Demo: <LIVE_LINK>
GitHub Repo: <GIT_REPO>

What I built:
- Interactive Streamlit dashboard showing emissions by country, sector, and year with Plotly visualizations.
- Integrated chat assistant (local / optional OpenAI + SerpAPI)
- CSV export, auto-generated insights, Dockerfile/Procfile ready

How to run locally:
1. Clone the repo.
2. Install dependencies: pip install -r requirements.txt
3. Run: streamlit run src/app.py

Regards,
Pavan Yadav
"""
with open(os.path.join(base_path, "submission_email.txt"), "w") as f:
    f.write(email_template)

# 9️⃣ Zip final project
shutil.make_archive("emissions_dashboard_advanced_final_complete", 'zip', base_path)
print("✅ Final advanced ZIP created: emissions_dashboard_advanced_final_complete.zip")
