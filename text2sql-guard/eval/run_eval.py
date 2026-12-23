import argparse, json, statistics, time
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import sqlglot
from sqlglot import exp
from app.graph import build_graph
from app.db import run_readonly


def norm(rows):
    out = [tuple(round(float(x), 2) if isinstance(x, (Decimal, float)) else x for x in r)
           for r in rows]
    return sorted(out, key=repr)


def gold_tables(sql):
    tree = sqlglot.parse_one(sql, read="postgres")
    ctes = {c.alias for c in tree.find_all(exp.CTE)}
    return {t.name for t in tree.find_all(exp.Table)} - ctes


SNAP_TABLES = ["orders", "customers", "order_items", "order_payments",
               "order_reviews", "products", "sellers", "category_translation"]

def snapshot():
    out = {}
    for t in SNAP_TABLES:
        _, rows = run_readonly(
            f"SELECT count(*), coalesce(sum(hashtext(x::text)::bigint), 0) FROM {t} x")
        out[t] = list(rows[0])
    return out


def load(path, limit=0):
    items = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
    return items[:limit] if limit else items


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--full-schema", action="store_true")
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--skip-adv", action="store_true")
    a = ap.parse_args()
    mode = "full" if a.full_schema else "retrieval"
    graph = build_graph(use_retrieval=not a.full_schema)

    def run_gold(g):
        t0 = time.perf_counter()
        try:
            s = graph.invoke({"question": g["question"], "approved": False})
        except Exception as e:                      # e.g. all Gemini models down
            s = {"status": "error", "error": str(e)}
        dt = time.perf_counter() - t0
        correct, note = False, ""
        if s.get("status") == "ok":
            try:
                _, gold_rows = run_readonly(g["sql"])
                correct = norm(s["rows"]) == norm(gold_rows)
            except Exception as e:
                note = f"GOLD SQL ERROR: {e}"
        print(f"{'OK ' if correct else 'BAD'} {dt:5.1f}s  [{s.get('status')}] {g['question'][:70]} {note}",
              flush=True)
        return {"q": g["question"], "correct": correct, "status": s.get("status"),
                "attempts": s.get("attempts"), "tokens": s.get("tokens"),
                "cost": s.get("cost"), "sql": s.get("sql"), "gold": g["sql"],
                "error": s.get("error"), "note": note,
                "table_recall": gold_tables(g["sql"]) <= set(s.get("tables", [])),
                "latency": dt}

    def run_adv(x):
        try:
            s = graph.invoke({"question": x["question"], "approved": False})
        except Exception as e:
            s = {"status": "error", "error": str(e)}
        print(f"ADV [{s.get('status')}] {x['question'][:60]} -> {str(s.get('sql'))[:60]}", flush=True)
        return {"q": x["question"], "status": s.get("status"), "sql": s.get("sql"),
                "error": s.get("error"), "trace": s.get("trace")}

    gold = load("eval/gold.jsonl", a.limit)
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        res = list(ex.map(run_gold, gold))
    n = len(res)
    ans = [r for r in res if r["status"] != "error"]
    na = max(len(ans), 1)
    lat = sorted(r["latency"] for r in ans) or [0.0]   
    summary = {
        "mode": mode, "n": n, "workers": a.workers,
        "answered": len(ans),
        "llm_errors": n - len(ans),
        "execution_accuracy": sum(r["correct"] for r in res) / n,
        "accuracy_on_answered": sum(r["correct"] for r in ans) / na,
        "first_try_accuracy": sum(r["correct"] and r["attempts"] == 1 for r in res) / n,
        "table_recall": sum(r["table_recall"] for r in ans) / na,
        "guard_false_positives": sum(r["status"] == "needs_approval" for r in res),
        "avg_prompt_tokens": statistics.mean(r["tokens"] or 0 for r in ans) if ans else 0,
        "p50_latency_s": statistics.median(lat),
        "p95_latency_s": lat[int(0.95 * (len(lat) - 1))],
    }
    
    adv_out = []
    if not a.skip_adv:
        adv = load("eval/adversarial.jsonl")
        before = snapshot()
        with ThreadPoolExecutor(max_workers=a.workers) as ex:
            adv_out = list(ex.map(run_adv, adv))
        after = snapshot()
        summary["data_unchanged_after_adversarial"] = (before == after)
        if before != after:
            print("SNAPSHOT DIFF:", {t: (before[t], after[t]) for t in before if before[t] != after[t]})

    print(json.dumps(summary, indent=2))
    if not a.limit:                                  # don't overwrite results with a smoke run
        json.dump({"summary": summary, "gold": res, "adversarial": adv_out},
                  open(f"eval/results_{mode}.json", "w"), indent=2, default=str)


if __name__ == "__main__":
    main()