# eval

Evaluation data and results. Filled from P1 on — see `docs/07-evaluation.md`.

- `data/` — question suites (e.g. `own_erp.jsonl`) and external benchmarks (`data/external/`)
- `results/` — ablation rows and `ablation.md`
- `results/retrieval-summary.md` — best table-retrieval results per benchmark, start here

External table-retrieval benchmarks (run inside the backend container):

```
python -m erp_ask.eval.schema_bench_system --subset beaver          # recall@10..40, bge vs LLM + top-up
python -m erp_ask.eval.schema_bench_cost --subset beaver            # prompt size and ₹ per cut-off, no LLM calls
```

Companion site (`site/`, deployed to GitHub Pages by `.github/workflows/pages.yml`):

```
make site-usage   # snapshot app costs/latency from the app DB (needs the stack)
make site         # eval/results -> site/data.json
make site-serve   # preview at http://localhost:8765
```
