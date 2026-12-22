from pathlib import Path
import psycopg
from app.config import settings

DATA = Path("data")
TABLES = [  # load order respects FKs
    ("customers", "olist_customers_dataset.csv"),
    ("sellers", "olist_sellers_dataset.csv"),
    ("products", "olist_products_dataset.csv"),
    ("category_translation", "product_category_name_translation.csv"),
    ("orders", "olist_orders_dataset.csv"),
    ("order_items", "olist_order_items_dataset.csv"),
    ("order_payments", "olist_order_payments_dataset.csv"),
    ("order_reviews", "olist_order_reviews_dataset.csv"),
]

DDL = """
DROP TABLE IF EXISTS order_reviews, order_payments, order_items, orders,
  products, sellers, customers, category_translation CASCADE;
CREATE TABLE customers (customer_id text PRIMARY KEY, customer_unique_id text,
  customer_zip_code_prefix text, customer_city text, customer_state text);
CREATE TABLE sellers (seller_id text PRIMARY KEY, seller_zip_code_prefix text,
  seller_city text, seller_state text);
CREATE TABLE products (product_id text PRIMARY KEY, product_category_name text,
  product_name_lenght int, product_description_lenght int, product_photos_qty int,
  product_weight_g int, product_length_cm int, product_height_cm int, product_width_cm int);
CREATE TABLE category_translation (product_category_name text PRIMARY KEY,
  product_category_name_english text);
CREATE TABLE orders (order_id text PRIMARY KEY, customer_id text REFERENCES customers,
  order_status text, order_purchase_timestamp timestamp, order_approved_at timestamp,
  order_delivered_carrier_date timestamp, order_delivered_customer_date timestamp,
  order_estimated_delivery_date timestamp);
CREATE TABLE order_items (order_id text REFERENCES orders, order_item_id int,
  product_id text REFERENCES products, seller_id text REFERENCES sellers,
  shipping_limit_date timestamp, price numeric(10,2), freight_value numeric(10,2),
  PRIMARY KEY (order_id, order_item_id));
CREATE TABLE order_payments (order_id text REFERENCES orders, payment_sequential int,
  payment_type text, payment_installments int, payment_value numeric(10,2),
  PRIMARY KEY (order_id, payment_sequential));
CREATE TABLE order_reviews (review_id text, order_id text REFERENCES orders,
  review_score int, review_comment_title text, review_comment_message text,
  review_creation_date timestamp, review_answer_timestamp timestamp);
"""

def main():
    with psycopg.connect(settings.admin_dsn) as conn:
        conn.execute(DDL)
        for table, fname in TABLES:
            with open(DATA / fname, encoding="utf-8-sig", newline="") as f, \
                 conn.cursor().copy(
                     f"COPY {table} FROM STDIN WITH (FORMAT csv, HEADER true)") as cp:
                while chunk := f.read(1 << 20):
                    cp.write(chunk)
            n = conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
            print(f"{table}: {n} rows")
        names = ", ".join(t for t, _ in TABLES)
        conn.execute(f"GRANT SELECT ON {names} TO agent_ro")
        conn.commit()
        conn.autocommit = True
        conn.execute("ANALYZE")   # the cost guard needs fresh planner stats

if __name__ == "__main__":
    main()