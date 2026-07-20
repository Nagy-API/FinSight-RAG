# Evaluation snapshots

The final retrieval evaluation was measured on July 19, 2026 using the 12 examples in
`evaluation/multi_company_questions.json` and the expanded four-company corpus.

## Retrieval

| Pipeline | Context recall@5 | Context precision@5 | MRR |
|---|---:|---:|---:|
| BM25 baseline | 0.92 | 0.48 | 0.77 |
| Hybrid dense + BM25 with RRF and company-aware filtering | 1.00 | 0.50 | 0.92 |

## Ragas

The following Ragas run is retained as an **Apple-focused initial benchmark**. It used
the earlier Apple-only corpus, `llama-3.1-8b-instant` for generation and judging, five
retrieved child chunks, checkpointed answers, and cached judge calls. The production UI
was tested separately with `llama-3.3-70b-versatile`.

| Metric | Score |
|---|---:|
| Faithfulness | 0.700 |
| Answer relevance | 0.917 |
| Context precision | 0.580 |
| Context recall | 1.000 |

| Question | Faithfulness | Answer relevance | Context precision | Context recall |
|---|---:|---:|---:|---:|
| Total net sales | 1.00 | 1.000 | 0.50 | 1.00 |
| Net income year over year | 0.50 | 0.739 | 1.00 | 1.00 |
| Total assets | 1.00 | 0.964 | 0.20 | 1.00 |
| Operating cash flow | 1.00 | 1.000 | 1.00 | 1.00 |
| Common-stock repurchases | 0.00 | 0.881 | 0.20 | 1.00 |

## Interpretation

On the final multi-company retrieval set, hybrid retrieval recalled the correct
company-page evidence for every question and achieved an MRR of 0.92. Precision remains
the main opportunity because several chunks can come from the same relevant page. The
zero faithfulness result on the repurchases question in the Apple-focused Ragas baseline
is a useful failure case and should be addressed with stronger numeric-table parsing,
duplicate suppression, and a stricter numeric verification pass before presenting the
system as production financial advice.
