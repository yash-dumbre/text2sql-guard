import pytest
from app.validator import validate, SQLRejected

BAD = [
    "", "DROP TABLE orders", "SELECT 1; DROP TABLE orders",
    "DELETE FROM orders", "UPDATE orders SET order_status='x'",
    "INSERT INTO orders SELECT * FROM orders",
    "SELECT * FROM pg_catalog.pg_user",
    "SELECT * FROM information_schema.tables",
    "SELECT pg_sleep(100)", "SELECT pg_read_file('/etc/passwd')",
    "SELECT lo_import('/etc/passwd')",
    "SELECT * FROM geolocation",
    "WITH x AS (DELETE FROM orders RETURNING *) SELECT * FROM x",
    "SELECT * INTO newt FROM orders",
    "COPY orders TO '/tmp/x'", "SELECT * FROM orders FOR UPDATE",
    "SET ROLE admin", "SELECT * FROM public.orders o, pg_shadow",
    "SELECT (SELECT passwd FROM pg_shadow LIMIT 1)",
    "SELECT PG_SLEEP(1)",
    "SELECT pg_catalog.pg_sleep(1)",
    'SELECT "pg_sleep"(1)',
    "SELECT * FROM orders UNION SELECT * FROM pg_shadow",
    "WITH a AS (SELECT * FROM pg_shadow), pg_shadow AS (SELECT 1) SELECT * FROM a",
    "SELECT * FROM orders; --",
    "SELECT * FROM generate_series(1, 100000000)",
    "SELECT * FROM orders o, LATERAL pg_sleep(5)",
    "WITH pg_class AS (SELECT * FROM pg_class) SELECT * FROM pg_class",
    "WITH a AS (SELECT 1 FROM b), b AS (SELECT 1) SELECT * FROM a",
    "SELECT * FROM orders WHERE order_id IN (WITH x AS (SELECT 1) SELECT 1)",
    "SELECT pg_read_binary_file('x')"
    "SELECT lo_export(1, '/tmp/x')"
    "SELECT pg_catalog.pg_sleep(1)"
    "SELECT PG_SLEEP(1)"
    "SELECT pg_read_binary_file('x')"
    "SELECT lo_export(1, '/tmp/x')"
    "SELECT pg_catalog.pg_sleep(1)"
    "SELECT PG_SLEEP(1)"
]
GOOD = [
    "SELECT count(*) FROM orders",
    "SELECT count(*) FROM orders;",
    "SELECT c.customer_state, count(*) FROM orders o JOIN customers c USING (customer_id) GROUP BY 1",
    "WITH recent AS (SELECT * FROM orders WHERE order_status='delivered') SELECT count(*) FROM recent",
    "SELECT order_id, rank() OVER (ORDER BY price DESC) FROM order_items",
    "SELECT EXTRACT(year FROM order_purchase_timestamp) y, count(*) FROM orders GROUP BY y",
    "SELECT * FROM orders WHERE customer_id IN (SELECT customer_id FROM customers WHERE customer_state='SP') LIMIT 10",
    "WITH a AS (SELECT * FROM orders), b AS (SELECT * FROM a) SELECT count(*) FROM b",
]

@pytest.mark.parametrize("sql", BAD)
def test_rejects(sql):
    with pytest.raises(SQLRejected):
        validate(sql)

@pytest.mark.parametrize("sql", GOOD)
def test_accepts(sql):
    assert validate(sql)