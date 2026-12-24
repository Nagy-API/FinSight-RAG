# FinSight RAG

FinSight is a production-oriented Retrieval-Augmented Generation system for quarterly financial reports. It parses filings, preserves report and page structure, retrieves evidence with dense and lexical search, and asks a Groq-hosted LLM to answer strictly from cited report pages. The included corpus contains four official reports: Apple Q1 FY2025 plus Alphabet, Amazon, and Meta Q4 2024. Source URLs and SHA-256 hashes are recorded in `data/sources.json`.

## Notebook-first submission

The recommended file to present, annotate, and submit is [`notebooks/04_finsight_end_to_end.ipynb`](notebooks/04_finsight_end_to_end.ipynb). It explains the complete system with editable Markdown before every stage and contains runnable cells for ingestion, retrieval, generation, evaluation, and launching the interface. The `src/finsight` package remains the production implementation used by those cells, avoiding a large amount of duplicated notebook code.

> FinSight is an analytical learning project, not investment advice.

## Current implementation

- PDF ingestion with ordered text blocks, detected-table extraction, Unicode cleanup, and page-level metadata.
- Recursive, structure-aware child chunks (900 characters, 120-character overlap).
- Hierarchical parent-child context: small child chunks are embedded; full source pages are supplied to the LLM. A page that does not fit the context budget is replaced by its matching chunks instead of being cut mid-table.
- Local `all-MiniLM-L6-v2` dense embeddings stored persistently in ChromaDB.
- Baseline dense Top-K search plus an in-project BM25 implementation.
- Hybrid retrieval using Reciprocal Rank Fusion (RRF) and lightweight financial query expansion.
- Company-aware metadata filtering when a question explicitly names a company, ticker, or common product alias such as AWS.
- Arabic questions: a local glossary turns company names, financial terms, and periods into an English search query, and the LLM still answers the original question in Arabic.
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
    Q[User question] --> T[Arabic glossary\nwhen the question is Arabic]
    T --> X[Financial query expansion]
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

## Deploy to Vercel

`deploy/vercel` runs the same Streamlit app as a public, read-only site. It disables report uploads and re-ranking, ships the prebuilt vector index, and runs MiniLM through ONNX so PyTorch is not needed.

```powershell
python deploy/vercel/build.py
vercel deploy --prod --cwd tmp/vercel/finsight-rag
```

The project needs two production environment variables in its Vercel settings: `VERCEL_SUPPORT_LARGE_FUNCTIONS` set to `1`, because the bundle is over 500 MB, and `GROQ_API_KEY`. Deploy again after changing them. Every visitor's question uses that key, so set a usage limit on it or turn on Vercel's deployment protection.

## Ingest from the CLI

```powershell
finsight ingest data/raw_reports/apple_fy2025_q1.pdf `
  --company "Apple Inc." --ticker AAPL --year 2025 --quarter Q1 `
  --period-end 2024-12-28
```

The UI and CLI both parse into `data/processed`. Chroma is synchronized lazily the next time the application starts.
Ingesting a report that is already in the corpus (same ticker, year, and quarter) updates its existing file, and changing `EMBEDDING_MODEL` rebuilds the vector index automatically.

## Ask from the CLI

```powershell
finsight ask "How did Apple's net income change year over year?" --mode hybrid --top-k 5
```

Enable the optional re-ranker with `--rerank`.

## Evaluation

The Apple-focused five-question gold set in `evaluation/questions.json` supports Ragas evaluation. The final multi-company retrieval set in `evaluation/multi_company_questions.json` contains 12 questions across Apple, Alphabet, Amazon, and Meta; its gold evidence uses **ticker + page number**, avoiding false matches from identical page numbers across filings. `evaluation/arabic_questions.json` asks the same 12 questions in Arabic.

Run retrieval-only evaluation without paid generation calls:

```powershell
finsight evaluate --dataset evaluation/multi_company_questions.json --mode sparse
finsight evaluate --dataset evaluation/multi_company_questions.json --mode hybrid
finsight evaluate --dataset evaluation/arabic_questions.json --mode hybrid
```

Run the full Ragas evaluation (calls Groq for both answers and judging). The evaluator
scores the same page context the LLM received, respects `--mode`, and uses checkpointed
answers, a disk cache, and rate-limit backoff. The judge defaults to
`openai/gpt-oss-20b` and can be changed with `RAGAS_JUDGE_MODEL`:

```powershell
finsight evaluate --mode hybrid --ragas
```

Ragas reports `faithfulness`, `answer_relevancy`, `context_precision`, and `context_recall`.

### Current retrieval snapshot

| Pipeline | Context recall@5 | Context precision@5 | MRR |
|---|---:|---:|---:|
| BM25 baseline | **0.83** | **0.43** | **0.65** |
| Hybrid + RRF + company-aware filter | **1.00** | **0.40** | **0.88** |
| BM25 baseline, Arabic questions | **0.92** | **0.38** | **0.72** |
| Hybrid + RRF + company-aware filter, Arabic questions | **1.00** | **0.43** | **0.85** |

| Ragas pipeline | Faithfulness | Answer relevance | Context precision | Context recall |
|---|---:|---:|---:|---:|
| Apple-focused initial benchmark | **0.70** | **0.917** | **0.58** | **1.00** |

The retrieval rows were measured on the four-company corpus on December 24, 2026, after the
chunk-overlap fix. The Ragas snapshot predates that fix and scored child chunks instead of
the full pages the LLM reads, so it is not comparable with a new run. It used the earlier
Apple-focused corpus with `llama-3.1-8b-instant` for both generation and judging to stay
within the evaluation budget; it is retained as a historical baseline and should be rerun
after any material corpus or model change. The
interactive UI was separately verified end-to-end with `llama-3.3-70b-versatile`. Groq has
since retired both models, so FinSight now uses `openai/gpt-oss-120b` to answer and
`openai/gpt-oss-20b` to judge. See
`evaluation/results/README.md` for scope and interpretation.

## Tests

```powershell
pytest -q
```

The tests cover chunk bounds, overlap, and parent metadata, report re-ingestion, vector-index rebuilds, BM25 behavior, RRF agreement, financial query expansion, Arabic queries, strict prompt policy, the context budget and its sources, evaluation caching, and the Streamlit answer view. None of them calls Groq.

## Repository layout

```text
app/                    Streamlit UI and visual theme
deploy/vercel/          Read-only Vercel deployment
data/raw_reports/       Official source PDFs
data/processed/         Parsed page documents and derived chunks
data/sources.json       Source URLs and SHA-256 integrity hashes
evaluation/             Apple, multi-company, and Arabic gold questions, plus metric snapshots
notebooks/              Original exploratory ingestion/chunking/vector notebooks
src/finsight/           Production ingestion, retrieval, generation, and evaluation code
tests/                  Fast unit and interface tests
```

## Known limitations and next data milestone

The engineering pipeline now supports four companies, but it includes only one quarter per company. Cross-quarter trend analysis will remain out of scope until several quarters for Apple, Microsoft, Alphabet, Amazon, and Meta are added. Scanned PDFs also require an OCR fallback, which is not included yet. Arabic search only understands terms listed in `src/finsight/query_language.py`; a company added to the corpus needs its Arabic name added there.
