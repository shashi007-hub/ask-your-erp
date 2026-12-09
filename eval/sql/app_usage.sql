-- Snapshot of real app usage for the site's cost page (make site-usage -> eval/results/app-usage.json).
-- Aggregates only: no question text, no result rows.
SELECT json_build_object(
  'taken_at', now(),
  'steps', (SELECT json_agg(s ORDER BY s.step) FROM (
      SELECT step, count(*) AS calls,
             round(avg(prompt_tokens)) AS prompt_tokens,
             round(avg(completion_tokens)) AS completion_tokens,
             round(avg(cached_tokens)) AS cached_tokens,
             round(avg(cost_inr)::numeric, 5) AS inr,
             percentile_disc(0.5) WITHIN GROUP (ORDER BY latency_ms) AS p50_ms,
             percentile_disc(0.95) WITHIN GROUP (ORDER BY latency_ms) AS p95_ms
      FROM llm_calls WHERE source = 'app' AND step <> 'usage_spike' GROUP BY step) s),
  'questions', (SELECT json_agg(q ORDER BY q.status) FROM (
      SELECT status, count(*) AS n, round(avg(cost_inr)::numeric, 5) AS inr,
             percentile_disc(0.5) WITHIN GROUP (ORDER BY latency_ms) AS p50_ms,
             percentile_disc(0.95) WITHIN GROUP (ORDER BY latency_ms) AS p95_ms
      FROM questions WHERE status IN ('answered', 'refused') GROUP BY status) q),
  'cards', (SELECT json_object_agg(kind, n) FROM (
      SELECT kind, count(*) AS n FROM schema_cards GROUP BY kind) c),
  -- Odoo table names and widths (schema metadata, no data) for the site's table map.
  'odoo_tables', (SELECT json_agg(json_build_array(key, column_count) ORDER BY key)
      FROM schema_cards WHERE kind = 'table')
);
