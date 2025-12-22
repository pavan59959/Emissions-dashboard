import pandas as pd
from prophet import Prophet

def forecast_country_sector(df, country, sector='All', periods=10, freq='Y'):
    """
    df: columns -> country, year, sector, emissions_mt
    returns DataFrame with columns year, yhat, yhat_lower, yhat_upper
    """
    df2 = df.copy()
    mask = (df2['country'] == country)
    if sector and sector != 'All':
        mask &= (df2['sector'] == sector)
    sub = df2[mask].groupby('year', as_index=False)['emissions_mt'].sum()
    if sub.empty or len(sub) < 3:
        raise Exception('Not enough data for forecasting')
    sub = sub.rename(columns={'year': 'ds', 'emissions_mt': 'y'})
    sub['ds'] = pd.to_datetime(sub['ds'].astype(int).astype(str) + '-01-01')
    m = Prophet(yearly_seasonality=False)
    m.fit(sub[['ds', 'y']])
    future = m.make_future_dataframe(periods=periods, freq=freq)
    fc = m.predict(future)
    fc['year'] = fc['ds'].dt.year
    out = fc[['year', 'yhat', 'yhat_lower', 'yhat_upper']].copy()
    return out
