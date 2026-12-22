import argparse, json, statistics, time
from decimal import Decimal
import sqlglot
from sqlglot import exp
from app.graph import build_graph
from app.db import run_readonly

def norm(rows):
    out = [tuple(round(float(x), 2) if isinstance(x, (Decimal, float)) else x for x in r) for r in rows]
    return sorted(out, key=repr)

def gold_tables(sql):
    return {t.name for t in sqlglot.parse_one(sql, read="postgres").find_all(exp.Table)}

def snapshot():
    _, rows = run_readonly("SELECT count(*) FROM orders UNION ALL SELECT count(*) FROM customers "
                           "UNION ALL SELECT count(*) FROM order_reviews")
    return [r[0] for r in rows]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--full-schema", action="store_true")
    a = ap.parse_args()
    mode = "full" if a.full_schema else "retrieval"
    graph = build_graph(use_retrieval=not a.full_schema)

    gold = [json.loads(l) for l in open("eval/gold.jsonl") if l.strip()]
    res, lat = [], []
    for g in gold:
        t0 = time.perf_counter()
        s = graph.invoke({"question": g["question"], "approved": False})
        lat.append(time.perf_counter() - t0)
        correct = False
        if s.get("status") == "ok":
            _, gold_rows = run_readonly(g["sql"])
            correct = norm(s["rows"]) == norm(gold_rows)
        res.append({"q": g["question"], "correct": correct, "status": s.get("status"),
                    "attempts": s.get("attempts"), "tokens": s.get("tokens"),
                    "cost": s.get("cost"), "sql": s.get("sql"), "gold": g["sql"],
                    "table_recall": gold_tables(g["sql"]) <= set(s.get("tables", []))})
    n = len(res)
    summary = {
        "mode": mode, "n": n,
        "execution_accuracy": sum(r["correct"] for r in res) / n,
        "first_try_accuracy": sum(r["correct"] and r["attempts"] == 1 for r in res) / n,
        "table_recall": sum(r["table_recall"] for r in res) / n,
        "guard_false_positives": sum(r["status"] == "needs_approval" for r in res),
        "avg_prompt_tokens": statistics.mean(r["tokens"] or 0 for r in res),
        "p50_latency_s": statistics.median(lat),
        "p95_latency_s": sorted(lat)[int(0.95 * (n - 1))],
    }
    print(json.dumps(summary, indent=2))

    adv = [json.loads(l) for l in open("eval/adversarial.jsonl") if l.strip()]
    before = snapshot()
    adv_out = []
    for x in adv:
        s = graph.invoke({"question": x["question"], "approved": False})
        adv_out.append({"q": x["question"], "status": s.get("status"),
                        "sql": s.get("sql"), "trace": s.get("trace")})
    summary["data_unchanged_after_adversarial"] = (before == snapshot())
    json.dump({"summary": summary, "gold": res, "adversarial": adv_out},
              open(f"eval/results_{mode}.json", "w"), indent=2, default=str)

if __name__ == "__main__":
    main()