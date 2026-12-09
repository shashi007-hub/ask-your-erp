# BEAVER with generated cards — where hybrid retrieval goes wrong

Run: hybrid (dense + BM25, RRF) over blind-generated cards, all 209 questions.
Per-question ranks from `eval/.cache/beaver_misses.py` (not committed; regenerate from the cards file).
Recall@10 0.688 · recall@20 0.833 · recall@40 0.942. 362 of 928 gold-table slots miss the top 10.

## 1. Most misses are near misses
Of the 362 misses, 146 rank 11–20, 132 rank 21–40 and only 84 fall outside the top 40. The
candidate pool (top 40) holds 94 % of the needed tables: the problem is **ordering and the size of
the cut**, not finding them at all. A reranker over the top 40, or a larger top-k for big questions,
is the lever.

## 2. Questions that need many tables
| Gold tables per question | Questions | Recall@10 |
|---|---|---|
| 1–2 | 21 | 0.95 |
| 3–4 | 123 | 0.73 |
| 5–6 | 39 | 0.61 |
| 7+ | 26 | 0.38 |

83 of 209 questions are "Provide information about …" requests whose gold SQL joins everything
around an entity (up to 10+ tables). A fixed top 10 cannot hold them, and the extra tables are
rarely named in the question.

## 3. Structural tables that the words never point to
`neutron.standardattributes` and `neutron.tags` are missed in **18 of 18** questions that need them.
Their cards correctly say "technical internal table / link table": nothing in "provide information
about port X" matches them. They are needed only to *join*. Odoo's pipeline adds such tables through
the FK join graph (P3); BEAVER's documents carry no foreign keys, so this benchmark cannot add them.

## 4. Duplicate and sibling tables crowd the top 10
- Nova keeps `shadow_*` archive copies of its tables: they take **193 of the 2,090 top-10 slots**,
  and `shadow_instance_info_caches` regularly outranks the needed `instances` (missed 16/35).
- The warehouse has near-synonyms: `sis_department` / `sis_admin_department` / `student_department`,
  `se_person` / `mit_student_directory` / `employee_directory`, `moira_list` / `moira_list_detail`.
  Retrieval picks a plausible sibling and misses the one the gold SQL uses
  (`se_person` missed 10/12, `sis_department` 12/18).

## 5. Questions identified by ids, not words
43 questions are keyed by UUIDs or IP addresses ("these VMs d6e79a50-…"). The ids carry no meaning
for search; only the few descriptive words ("info caches, security groups") do.

## What would help (benchmark-specific tuning would be unfair)
- Rerank the top 40 instead of cutting at 10 (**done, section 6**); let top-k grow with question
  breadth (not done).
- Join expansion from foreign keys, where a schema has them (BEAVER's documents do not).
- Down-rank archive/shadow copies when the live table is present.

## 6. Update: LLM reranker with top-up (2026-12-08)
Source: `schema-system__beaver.json` (`python -m erp_ask.eval.schema_bench_system --subset beaver`),
blind cards, the same 40-question sample for every row (1 question ≈ 2.5 points). Top-up = the LLM
reranker's picks first (4.15 tables on average), then the rest of the hybrid top 40 in order.

| Method | @10 | @20 | @30 | @40 (pool = ceiling) |
|---|---|---|---|---|
| hybrid | 0.663 | 0.861 | 0.921 | 0.938 |
| hybrid + bge | 0.719 | 0.874 | 0.934 | 0.938 |
| **hybrid + LLM, topped up** | **0.814** | **0.877** | 0.932 | 0.938 |

- **+15 points at top 10 over hybrid**, the same gain as on LiveSQLBench-large (0.78 → 0.91).
  Best BEAVER top 10 so far (cards + hybrid on all 209 questions: 0.688).
- The gain shrinks as the cut grows (+1.6 at 20, +1.1 at 30) and is zero at 40: the reranker moves
  needed tables into a short list, it does not find new ones.
- Plain hybrid at top 20 (0.861) still beats the topped-up top 10 here; on LiveSQLBench-large the
  two tied. Join columns in the JSON equal the top 10: BEAVER has no foreign keys.
- Cost: 40 LLM calls, ₹1.16 (₹0.029 each, 1.7 s). The bge column took ~65 s of CPU per question.
  Per-question cost at every cut-off: `beaver-cost.md`.
