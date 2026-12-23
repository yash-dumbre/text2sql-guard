import psycopg, pytest
from app.config import settings

@pytest.mark.parametrize("sql", [
    "DELETE FROM orders", "DROP TABLE orders",
    "CREATE TABLE pwned (x int)", "UPDATE orders SET order_status='x'",
])
def test_ro_role_cannot_write(sql):
    with psycopg.connect(settings.ro_dsn) as conn:
        with pytest.raises(psycopg.Error):
            conn.execute(sql)

def test_ro_role_times_out():
    with psycopg.connect(settings.ro_dsn) as conn:
        with pytest.raises(psycopg.errors.QueryCanceled):
            conn.execute("SELECT pg_sleep(30)")