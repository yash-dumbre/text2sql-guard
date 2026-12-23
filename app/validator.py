import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError

class SQLRejected(Exception): ...

ALLOWED_TABLES = {"customers", "sellers", "products", "category_translation",
                  "orders", "order_items", "order_payments", "order_reviews"}
BLOCKED_FUNCS = {"pg_sleep", "pg_read_file", "lo_import", "dblink", "set_config", "pg_ls_dir"}

def validate(sql: str) -> str:
    # 1. parse: exactly one statement
    try:
        stmts = [s for s in sqlglot.parse(sql, read="postgres") if s is not None]
    except SqlglotError as e:
        raise SQLRejected(f"unparseable: {e}")
    if len(stmts) != 1:
        raise SQLRejected(f"expected 1 statement, got {len(stmts)}")
    tree = stmts[0]

    # 2. root must be a plain SELECT
    if not isinstance(tree, exp.Select):
        raise SQLRejected(f"root is {type(tree).__name__}, not SELECT")

    # ---------- NEW CODE STARTS HERE (after step 2, before the return) ----------

    # STAGE B: forbidden nodes anywhere in the tree
    FORBIDDEN = (exp.Insert, exp.Update, exp.Delete, exp.Drop, exp.Create,
                 exp.Command, exp.Into, exp.Lock)
    for node in tree.walk():
        if isinstance(node, FORBIDDEN):
            raise SQLRejected(f"forbidden: {type(node).__name__}")

    # STAGE C: tables (you write the two conditions)
    
    for t in tree.find_all(exp.Table):
        if t.db:
            raise SQLRejected(f"schema-qualified table: {t.db}.{t.name}")

    withs = list(tree.find_all(exp.With))
    for w in withs:
        if w.parent is not tree:
            raise SQLRejected("nested WITH not supported")

    cte_names, body_tables = set(), set()
    for w in withs:
        seen = set()
        for cte in w.expressions:
            for t in cte.this.find_all(exp.Table):
                body_tables.add(id(t))
                if t.name not in ALLOWED_TABLES and t.name not in seen:
                    raise SQLRejected(f"table not allowed in CTE: {t.name}")
            seen.add(cte.alias)
        cte_names |= seen

    for t in tree.find_all(exp.Table):
        if id(t) in body_tables:
            continue
        if t.name not in ALLOWED_TABLES and t.name not in cte_names:
            raise SQLRejected(f"table not allowed: {t.name}")
        
    # STAGE D: dangerous functions
    for f in tree.find_all(exp.Func):
        name = (f.name if isinstance(f, exp.Anonymous) else f.sql_name()).lower()
        if name in BLOCKED_FUNCS or name.startswith(("pg_", "lo_", "dblink")):
            raise SQLRejected(f"function not allowed: {name}")

    # ---------- NEW CODE ENDS HERE ----------

    # 3. return the cleaned SQL
    return tree.sql(dialect="postgres")