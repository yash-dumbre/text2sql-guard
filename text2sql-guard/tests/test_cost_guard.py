from app.cost_guard import explain_cost
from app.config import settings

def test_cheap_query_under_threshold():
    assert explain_cost("SELECT * FROM orders LIMIT 10") < settings.cost_threshold

def test_cross_join_over_threshold():
    sql = "SELECT count(*) FROM order_items a CROSS JOIN order_items b"
    assert explain_cost(sql) > settings.cost_threshold