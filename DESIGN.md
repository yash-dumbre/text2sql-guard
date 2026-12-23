# Design notes

## Goal
Let an LLM write SQL over a Postgres database without trusting it. The checks stop unsafe or expensive queries. They do not check that an answer is correct.

## Threat model
- The user prompt may be hostile (prompt injection, "ignore instructions", stacked statements).
- The LLM output is untrusted.
- Indirect injection through data is not a concern here: query result rows never go back to the LLM. Only DB error text does, in the repair step.

## Decisions
- AST, not regex. sqlglot parses the query, so comments, quoting, case and CTE names can't hide a table or function.
- EXPLAIN, not EXPLAIN ANALYZE. ANALYZE runs the query, and the check has to happen before execution.
- Cost threshold is 50,000 and I don't raise it to make a blocked query pass. One valid query was blocked at planner cost 198,773. I accepted that false positive.
- UNION and recursive CTEs are rejected (fail-closed). The checks would have to be extended to every branch, and I haven't done that. Some valid questions get refused.
- Function blocklist plus a prefix rule (pg_, lo_, dblink), because a fixed list missed pg_read_binary_file and lo_export.
- Fail closed. If the validator returns nothing or EXPLAIN fails, the query does not run.
- DB role agent_ro: SELECT on the 8 Olist tables, read-only transactions, 5 s statement timeout.

## Not covered
- Wrong answers. See the README for examples.
- Catalog metadata (pg_class) is readable by agent_ro.
- Planner estimates can be wrong. The timeout and the 200-row cap are the backup.
