from __future__ import annotations

import argparse
import json
from pathlib import Path

from .config import Settings
from .corpus import load_corpus, save_chunks
from .evaluation import evaluate_retrieval, evaluate_with_ragas
from .ingestion import ingest_pdf
from .pipeline import FinSightRAG


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="finsight", description="Financial-report RAG")
    subparsers = parser.add_subparsers(dest="command", required=True)

    ingest = subparsers.add_parser("ingest", help="Parse and register a quarterly PDF")
    ingest.add_argument("pdf", type=Path)
    ingest.add_argument("--company", required=True)
    ingest.add_argument("--ticker", required=True)
    ingest.add_argument("--year", type=int, required=True)
    ingest.add_argument("--quarter", required=True)
    ingest.add_argument("--period-end", default="")
    ingest.add_argument("--source-url", default="")

    ask = subparsers.add_parser("ask", help="Ask a grounded question")
    ask.add_argument("question")
    ask.add_argument("--mode", choices=["hybrid", "dense", "sparse"], default="hybrid")
    ask.add_argument("--top-k", type=int, default=5)
    ask.add_argument("--rerank", action="store_true")

    evaluate = subparsers.add_parser("evaluate", help="Evaluate retrieval or full RAG")
    evaluate.add_argument("--dataset", type=Path, default=Path("evaluation/questions.json"))
    evaluate.add_argument("--mode", choices=["hybrid", "dense", "sparse"], default="hybrid")
    evaluate.add_argument("--ragas", action="store_true")
    return parser


def main() -> None:
    args = _parser().parse_args()
    settings = Settings.from_env()
    if args.command == "ingest":
        output = ingest_pdf(
            args.pdf,
            settings.processed_dir,
            company=args.company,
            ticker=args.ticker,
            fiscal_year=args.year,
            fiscal_quarter=args.quarter,
            period_end_date=args.period_end,
            source_url=args.source_url,
        )
        chunks = load_corpus(settings.processed_dir)
        save_chunks(chunks, settings.processed_dir / "corpus_chunks.json")
        print(f"Ingested {output.name}; corpus now contains {len(chunks)} chunks.")
        return

    rag = FinSightRAG(settings, enable_dense=args.mode != "sparse" if hasattr(args, "mode") else True)
    if args.command == "ask":
        result = rag.ask(args.question, mode=args.mode, top_k=args.top_k, rerank=args.rerank)
        print(result.answer)
        print("\nSources:")
        for number, source in enumerate(result.sources, 1):
            chunk = source.hit.chunk
            print(
                f"- [S{number}] {chunk.ticker} {chunk.fiscal_quarter} FY{chunk.fiscal_year}, "
                f"page {chunk.page_number}"
            )
        return

    metrics = (
        evaluate_with_ragas(rag, args.dataset, mode=args.mode)
        if args.ragas
        else evaluate_retrieval(rag, args.dataset, mode=args.mode)
    )
    print(json.dumps(metrics, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

