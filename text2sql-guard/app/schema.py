from collections import deque
import numpy as np
import psycopg
from fastembed import TextEmbedding
from app.config import settings

DOCS = {
    "customers": "Customers. customer_id is per-order; customer_unique_id identifies the real person across orders.",
    "orders": "One row per order: status and lifecycle timestamps (purchase, approval, carrier, delivery, estimated delivery).",
    "order_items": "Line items of orders: product, seller, price, freight_value. Revenue = SUM(price).",
    "order_payments": "Payments per order: payment_type, installments, payment_value. One order can have several payments.",
    "order_reviews": "Customer review per order: review_score 1-5 and optional comment text.",
    "products": "Product catalog: category (Portuguese name), weight, dimensions.",
    "sellers": "Marketplace sellers with city and state.",
    "category_translation": "Maps Portuguese product_category_name to product_category_name_english.",
    "customers": "Customers. customer_id is per-order; customer_unique_id identifies the real person across orders. Location of the customer: customer_city, customer_state.",
    "sellers": "Marketplace sellers. Location of the seller: seller_city, seller_state.",
    "category_translation": "Product category names in English. Maps Portuguese product_category_name to product_category_name_english. Join here whenever English category names are needed.",
}
ENUMS = [("orders", "order_status"), ("order_payments", "payment_type")]
JOINS = [  # (table_a, col_a, table_b, col_b)
    ("orders", "customer_id", "customers", "customer_id"),
    ("order_items", "order_id", "orders", "order_id"),
    ("order_items", "product_id", "products", "product_id"),
    ("order_items", "seller_id", "sellers", "seller_id"),
    ("order_payments", "order_id", "orders", "order_id"),
    ("order_reviews", "order_id", "orders", "order_id"),
    ("products", "product_category_name", "category_translation", "product_category_name"),
]

def build_cards() -> dict[str, str]:
    cards = {}
    with psycopg.connect(settings.admin_dsn) as conn:
        for t, doc in DOCS.items():
            cols = conn.execute(
                "SELECT column_name, data_type FROM information_schema.columns "
                "WHERE table_schema='public' AND table_name=%s ORDER BY ordinal_position",
                (t,)).fetchall()
            lines = [f"TABLE {t}: {doc}", "COLUMNS: " + ", ".join(f"{c} ({d})" for c, d in cols)]
            for et, ec in ENUMS:
                if et == t:
                    vals = [r[0] for r in conn.execute(
                        f"SELECT DISTINCT {ec} FROM {t} WHERE {ec} IS NOT NULL ORDER BY 1 LIMIT 15")]
                    lines.append(f"VALUES of {ec}: {vals}")
            cards[t] = "\n".join(lines)
    return cards

class SchemaRetriever:
    def __init__(self):
        self.cards = build_cards()
        self.names = list(self.cards)
        self.model = TextEmbedding("BAAI/bge-small-en-v1.5")
        e = np.array(list(self.model.embed([self.cards[n] for n in self.names])))
        self.emb = e / np.linalg.norm(e, axis=1, keepdims=True)
        self.adj: dict[str, set[str]] = {n: set() for n in self.names}
        for a, _, b, _ in JOINS:
            self.adj[a].add(b); self.adj[b].add(a)

    def _path(self, src: str, dst: str) -> list[str]:
        prev, q = {src: None}, deque([src])
        while q:
            u = q.popleft()
            if u == dst: break
            for v in self.adj[u]:
                if v not in prev: prev[v] = u; q.append(v)
        out, n = [], dst
        while n is not None: out.append(n); n = prev.get(n)
        return out

    def tables_for(self, question: str, k: int = 3) -> list[str]:
        q = np.array(list(self.model.query_embed(question))[0])
        q = q / np.linalg.norm(q)
        top = [self.names[i] for i in np.argsort(-(self.emb @ q))[:k]]
        keep = set(top)
        for i in range(len(top)):            # add bridge tables needed to join the picks
            for j in range(i + 1, len(top)):
                keep.update(self._path(top[i], top[j]))
        return sorted(keep)

    def render(self, tables: list[str]) -> str:
        parts = [self.cards[t] for t in tables]
        joins = [f"{a}.{ca} = {b}.{cb}" for a, ca, b, cb in JOINS if a in tables and b in tables]
        return "\n\n".join(parts) + "\n\nJOINS:\n" + "\n".join(joins)