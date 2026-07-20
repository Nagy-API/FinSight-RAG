# FinSight RAG

FinSight is a production-oriented Retrieval-Augmented Generation system for quarterly financial reports. It parses filings, preserves report and page structure, retrieves evidence with dense and lexical search, and asks a Groq-hosted LLM to answer strictly from cited report pages. The included corpus contains four official reports: Apple Q1 FY2025 plus Alphabet, Amazon, and Meta Q4 2024. Source URLs and SHA-256 hashes are recorded in `data/sources.json`.

## Notebook-first submission

The recommended file to present, annotate, and submit is [`notebooks/04_finsight_end_to_end.ipynb`](notebooks/04_finsight_end_to_end.ipynb). It explains the complete system with editable Markdown before every stage and contains runnable cells for ingestion, retrieval, generation, evaluation, and launching the interface. The `src/finsight` package remains the production implementation used by those cells, avoiding a large amount of duplicated notebook code.

> FinSight is an analytical learning project, not investment advice.

## Current implementation

- PDF ingestion with ordered text blocks, detected-table extraction, Unicode cleanup, and page-level metadata.
- Recursive, structure-aware child chunks (900 characters, 120-character overlap).
- Hierarchical parent-child context: small child chunks are embedded; full source pages are supplied to the LLM.
- Local `all-MiniLM-L6-v2` dense embeddings stored persistently in ChromaDB.
- Baseline dense Top-K search plus an in-project BM25 implementation.
- Hybrid retrieval using Reciprocal Rank Fusion (RRF) and lightweight financial query expansion.
- Company-aware metadata filtering when a question explicitly names a company, ticker, or common product alias such as AWS.
- Optional `ms-marco-MiniLM-L-6-v2` cross-encoder re-ranking.
- Strict, same-language generation through Groq with page-level `[S1]` citations and an explicit insufficient-evidence response.
- Streamlit dashboard with question examples, retrieval controls, source inspection, chat history, and PDF upload.
- Deterministic retrieval evaluation plus optional Ragas evaluation for faithfulness, answer relevance, context recall, and context precision.

## Architecture

```mermaid
flowchart LR
    A[Quarterly PDF] --> B[PyMuPDF parser\nblocks + tables]
    B --> C[Page parent documents]
    C --> D[Recursive child chunks\n900 / 120 overlap]
    D --> E[MiniLM embeddings]
    E --> F[(ChromaDB)]
    D --> G[BM25 index]
    Q[User question] --> X[Financial query expansion]
    X --> F
    X --> G
    F --> H[RRF fusion]
    G --> H
    H --> I[Company metadata filter\nwhen the question is explicit]
    I --> J[Optional cross-encoder]
    J --> K[Parent-page expansion\ncontext budget + deduplication]
    K --> L[Strict grounded prompt]
    L --> M[Groq LLM]
    M --> N[Answer + page citations]
```

The child/parent split decouples retrieval accuracy from generation completeness: concise chunks locate the right evidence, while the original page gives the model enough surrounding rows, headers, units, and comparative columns to interpret financial tables correctly.

## Setup

Use Python 3.10–3.13. The old local `.venv` may point to a Python installation that no longer exists; recreate it if activation fails.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[evaluation,dev]"
Copy-Item .env.example .env
```

Put your Groq key in `.env`:

```dotenv
GROQ_API_KEY=gsk_...
```

The embedding and optional re-ranking models download from Hugging Face on first use.

## Run the interface

```powershell
python -m streamlit run app/streamlit_app.py
```

Choose `Hybrid · Dense + BM25`, ask a suggested question, and expand **Sources and evidence** under the response to inspect the cited pages. Additional PDFs can be uploaded from the **Settings** popover.

## Ingest from the CLI

```powershell
finsight ingest data/raw_reports/apple_fy2025_q1.pdf `
  --company "Apple Inc." --ticker AAPL --year 2025 --quarter Q1 `
  --period-end 2024-12-28
```

The UI and CLI both parse into `data/processed`. Chroma is synchronized lazily the next time the application starts.

## Ask from the CLI

```powershell
finsight ask "How did Apple's net income change year over year?" --mode hybrid --top-k 5
```

Enable the optional re-ranker with `--rerank`.

## Evaluation

The Apple-focused five-question gold set in `evaluation/questions.json` supports Ragas evaluation. The final multi-company retrieval set in `evaluation/multi_company_questions.json` contains 12 questions across Apple, Alphabet, Amazon, and Meta; its gold evidence uses **ticker + page number**, avoiding false matches from identical page numbers across filings.

Run retrieval-only evaluation without paid generation calls:

```powershell
finsight evaluate --dataset evaluation/multi_company_questions.json --mode sparse
finsight evaluate --dataset evaluation/multi_company_questions.json --mode hybrid
```

Run the full Ragas evaluation (calls Groq for both answers and judging). The evaluator
uses checkpointed answers, a disk cache, and rate-limit backoff. The judge defaults to
`llama-3.1-8b-instant` and can be changed with `RAGAS_JUDGE_MODEL`:

```powershell
finsight evaluate --mode hybrid --ragas
```

Ragas reports `faithfulness`, `answer_relevancy`, `context_precision`, and `context_recall`.

### Current retrieval snapshot

| Pipeline | Context recall@5 | Context precision@5 | MRR |
|---|---:|---:|---:|
| BM25 baseline | **0.92** | **0.48** | **0.77** |
| Hybrid + RRF + company-aware filter | **1.00** | **0.50** | **0.92** |

| Ragas pipeline | Faithfulness | Answer relevance | Context precision | Context recall |
|---|---:|---:|---:|---:|
| Apple-focused initial benchmark | **0.70** | **0.917** | **0.58** | **1.00** |

The retrieval rows were measured on the expanded four-company corpus on July 19, 2026.
The Ragas snapshot used the earlier Apple-focused corpus with `llama-3.1-8b-instant` for
both generation and judging to stay within the evaluation budget; it is retained as a
reproducible baseline and should be rerun after any material corpus or model change. The
interactive UI was separately verified end-to-end with `llama-3.3-70b-versatile`. See
`evaluation/results/README.md` for scope and interpretation.

## Tests

```powershell
pytest -q
```

The unit tests cover chunk bounds and parent metadata, BM25 behavior, RRF agreement, financial query expansion, strict prompt policy, and hierarchical context deduplication.

## Repository layout

```text
app/                    Streamlit UI and visual theme
data/raw_reports/       Official source PDFs
data/processed/         Parsed page documents and derived chunks
data/sources.json       Source URLs and SHA-256 integrity hashes
evaluation/             Apple and multi-company gold questions, plus metric snapshots
notebooks/              Original exploratory ingestion/chunking/vector notebooks
src/finsight/           Production ingestion, retrieval, generation, and evaluation code
tests/                  Fast unit tests
```

## Known limitations and next data milestone

The engineering pipeline now supports four companies, but it includes only one quarter per company. Cross-quarter trend analysis will remain out of scope until several quarters for Apple, Microsoft, Alphabet, Amazon, and Meta are added. Scanned PDFs also require an OCR fallback, which is not included yet.
