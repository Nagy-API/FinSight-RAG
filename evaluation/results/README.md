# Evaluation snapshots

The retrieval evaluation was measured on December 24, 2026 on the four-company corpus, using
the 12 examples in `evaluation/multi_company_questions.json` and the same 12 questions in
Arabic in `evaluation/arabic_questions.json`.

## Retrieval

| Questions | Pipeline | Context recall@5 | Context precision@5 | MRR |
|---|---|---:|---:|---:|
| English | BM25 baseline | 0.83 | 0.43 | 0.65 |
| English | Hybrid dense + BM25 with RRF and company-aware filtering | 1.00 | 0.40 | 0.88 |
| Arabic | BM25 baseline | 0.92 | 0.38 | 0.72 |
| Arabic | Hybrid dense + BM25 with RRF and company-aware filtering | 1.00 | 0.43 | 0.85 |

The July 19, 2026 snapshot was measured before the chunk-overlap fix, when 59 of 235 chunks
were fragments shorter than 150 characters. It scored 0.92 / 0.48 / 0.77 (BM25) and
1.00 / 0.50 / 0.92 (hybrid) in English, and 0.42 / 0.20 / 0.38 (hybrid) in Arabic. The lower
English hybrid MRR comes from one question (AWS revenue), whose gold page moved from rank 1
to rank 2. Precision counts chunks, so it also falls when several fragments of the same page
become one chunk.

## Ragas

The following Ragas run is retained as an **Apple-focused initial benchmark**. It used
the earlier Apple-only corpus, `llama-3.1-8b-instant` for generation and judging, five
retrieved child chunks, checkpointed answers, and cached judge calls. It predates the
chunk-overlap fix, and it judged answers against the child chunks although the model had read
the full pages, so new runs are not comparable with it. The production UI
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
company-page evidence for every question, with an MRR of 0.88 in English and 0.85 in Arabic. Precision remains
the main opportunity because several chunks can come from the same relevant page. The
zero faithfulness result on the repurchases question in the Apple-focused Ragas baseline
is a scoring failure rather than a wrong answer: the cached answer, $23,606 million, matches
the filing. Rerun Ragas with a stronger judge, and add a numeric verification pass, before
presenting the system as production financial advice.
