# utils.py
import pandas as pd
from sklearn.ensemble import IsolationForest
import os

# ----------------- DATA LOADER -----------------
def ensure_df(sample=True):
    """
    Load emissions dataset.
    sample=True → loads 'emissions_sample.csv'
    sample=False → loads 'owid-co2-data.csv'
    """
    if sample:
        path = r"E:\emissions_dashboard_project_polished\emissions_dashboard_advanced\data\emissions_sample.csv"
    else:
        path = r"E:\emissions_dashboard_project_polished\emissions_dashboard_advanced\data\owid-co2-data.csv"

    if not os.path.exists(path):
        raise FileNotFoundError("Dataset not found: " + path)
    
    df = pd.read_csv(path)
    return df

# ----------------- DATA PREPROCESS -----------------
def prepare_sector_melt(df):
    """
    Ensure data has proper format: country, year, sector, emissions_mt
    Automatically detects wide or long format.
    """
    # Check if already in long format
    if set(['country','year','sector','emissions_mt']).issubset(df.columns):
        return df.copy()
    
    # Detect wide format (multiple sectors or emission columns)
    id_vars = ['country','year']
    value_vars = [c for c in df.columns if c not in id_vars]
    df_melt = df.melt(id_vars=id_vars, value_vars=value_vars,
                      var_name='sector', value_name='emissions_mt')
    return df_melt

# ----------------- SIMPLE SQL QUERY -----------------
def query_sql(df, sql_query):
    """
    Execute simple SQL-like queries using pandas eval/query.
    Only supports 'select * where ...' format.
    """
    sql_query = sql_query.lower().strip()
    if sql_query.startswith("select * where"):
        cond = sql_query.replace("select * where", "").strip()
        try:
            result = df.query(cond)
            return result
        except Exception as e:
            raise ValueError("SQL query failed: " + str(e))
    else:
        raise ValueError("Only 'SELECT * WHERE ...' queries are supported")

# ----------------- RETRIEVER CLASS -----------------
class Retriever:
    """
    Simple keyword matching retriever from dataset strings.
    Each row is a string in 'data_list'.
    Returns topk matches based on substring match count.
    """
    def __init__(self, data_list):
        self.data_list = data_list

    def query(self, text, topk=3):
        scores = []
        for row in self.data_list:
            score = sum([1 for w in text.lower().split() if w in row.lower()])
            if score > 0:
                scores.append((row, score))
        scores = sorted(scores, key=lambda x: x[1], reverse=True)
        return scores[:topk] if scores else []

# ----------------- ANOMALY DETECTION -----------------
def detect_anomalies(df):
    """
    Anomaly detection per country using IsolationForest on emissions_mt.
    Returns list of dicts: {'country':..., 'anomalies':[years]}
    """
    anomalies_list = []
    for country in df['country'].unique():
        sub = df[df['country'] == country]
        if len(sub) < 2:
            continue
        try:
            X = sub[['emissions_mt']].fillna(0)
            clf = IsolationForest(contamination=0.1, random_state=42)
            clf.fit(X)
            preds = clf.predict(X)
            anomaly_years = sub['year'].iloc[preds == -1].tolist()
            if anomaly_years:
                anomalies_list.append({'country': country, 'anomalies': anomaly_years})
        except Exception:
            continue
    return anomalies_list
