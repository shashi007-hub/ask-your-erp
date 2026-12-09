# P4 — Evaluate and ship (weeks 10–12)

**Goal:** credible numbers and a demo anyone can run.

## Inputs
- Complete system from P3; benchmark datasets; frozen `own-erp` test split

## Steps
1. **Own ERP set to 150**; run the frozen test split once per final config.
2. **Benchmarks**: `schema-retrieval` (all five sources), `bird-mini` (with/without evidence), `beaver` (if terms allow), optional `spider2-lite-sqlite`.
3. **Failure analysis**: classify 50 failures; check a sample of benchmark gold labels.
4. **Cost/latency study**: ₹ per question and p50/p95 per config; chart for the README.
5. **README**: what it is, architecture diagram, how to run, results table, cost table, limitations.
6. **Demo**: scripted Playwright run that records a video of 5 questions; demo banner with credentials.
7. **Hardening**: dependency audit, CSP headers, final security suite, `make up` from a clean machine.

## Outputs
- `eval/results/ablation.md` (Gate 2), README with results, demo video, tagged release

## Definition of done (Gate 2)
- [ ] Every ablation row has retrieval + EX + cost + latency, 3 runs, spread reported
- [ ] Clean-machine `make up` → demo works in under 15 minutes
- [ ] Limitations section is honest (contamination, small own set, Odoo-specific rules)
