import os
import re
from utils import query_sql

OPENAI_KEY = os.getenv('OPENAI_API_KEY', '')
GEMINI_KEY = os.getenv('GEMINI_API_KEY', '')

def simple_nl_to_sql(question):
    """
    Best-effort NL->SQL for a few patterns.
    """
    q = question.lower()
    # top N countries by emissions (optional year)
    m = re.search(r'top\s*(\d+)\s*countries\s*by\s*emissions(?:\s*in\s*(\d{4}))?', q)
    if m:
        n = int(m.group(1))
        year = m.group(2)
        if year:
            return f"SELECT country, SUM(emissions_mt) as total FROM emissions WHERE year={year} GROUP BY country ORDER BY total DESC LIMIT {n}"
        return f"SELECT country, SUM(emissions_mt) as total FROM emissions GROUP BY country ORDER BY total DESC LIMIT {n}"

    # total emissions in <country> [between YYYY and YYYY]
    m = re.search(r"total emissions in ([a-zA-Z ]+?)(?: between (\d{4}) and (\d{4}))?", q)
    if m:
        country = m.group(1).strip().title()
        if m.group(2) and m.group(3):
            return f"SELECT SUM(emissions_mt) as total FROM emissions WHERE country='{country}' AND year BETWEEN {m.group(2)} AND {m.group(3)}"
        return f"SELECT SUM(emissions_mt) as total FROM emissions WHERE country='{country}'"

    return None


def answer_query(df, question, retriever=None):
    """
    Try NL->SQL, else simple heuristics, else retriever fallback.
    Returns tuples (type, meta, answer)
    """
    sql = simple_nl_to_sql(question)
    if sql:
        try:
            res = query_sql(df, sql)
            return ('sql', sql, res.to_dict(orient='records'))
        except Exception as e:
            return ('error', str(e), None)

    ql = question.lower()
    if 'trend' in ql or 'increase' in ql or 'decrease' in ql:
        yearly = df.groupby('year')['emissions_mt'].sum().sort_index()
        if len(yearly) >= 2:
            first, last = yearly.iloc[0], yearly.iloc[-1]
            pct = ((last - first) / first * 100) if first != 0 else 0
            return ('local', None, f'Trend: {first:.2f} -> {last:.2f} ({pct:.1f}%)')

    if retriever:
        hits = retriever.query(question, topk=3)
        return ('ret', None, hits)

    return ('local', None, f'Total emissions: {df["emissions_mt"].sum():.2f} mt')
