

import psycopg
from app.config import settings

def explain_cost(sql: str) -> float:
    with psycopg.connect(settings.ro_dsn) as conn:
        row = conn.execute("EXPLAIN (FORMAT JSON) " + sql).fetchone()
    plan = row[0]
    
    return float(row[0][0]["Plan"]["Total Cost"])