from fastapi import FastAPI
from pydantic import BaseModel
from pathlib import Path
import os
import sys

# make sure src is importable
sys.path.append(str(Path(__file__).parents[1] / 'src'))

from src.utils import ensure_df, prepare_sector_melt
from src.forecast import forecast_country_sector

app = FastAPI(title='Emissions PRO API')

DATA_PATH = Path(__file__).resolve().parents[1] / 'data' / 'owid-co2-data.csv'
df = None
try:
    df = prepare_sector_melt(ensure_df(str(DATA_PATH)))
except Exception:
    df = None

class ForecastRequest(BaseModel):
    country: str
    sector: str = 'All'
    years: int = 5

@app.get('/health')
def health():
    return {'status': 'ok'}

@app.post('/forecast')
def api_forecast(req: ForecastRequest):
    if df is None:
        return {'error': 'dataset not loaded'}
    try:
        fc = forecast_country_sector(df, req.country, req.sector, periods=req.years)
        return {'forecast': fc.tail(10).to_dict(orient='records')}
    except Exception as e:
        return {'error': str(e)}
