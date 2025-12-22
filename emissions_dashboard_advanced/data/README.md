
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
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r ../requirements.txt
streamlit run app.py
