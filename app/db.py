import psycopg
from app.config import settings

def run_readonly(sql: str, limit: int | None = None):
    limit = limit or settings.max_rows
    with psycopg.connect(settings.ro_dsn) as conn:
        conn.read_only = True
        with conn.cursor() as cur:
            cur.execute(sql)
            cols = [d.name for d in cur.description]
            return cols, cur.fetchmany(limit)