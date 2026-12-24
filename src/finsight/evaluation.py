from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path
from statistics import mean
from typing import Any

from .generation import SYSTEM_PROMPT, build_sources
from .pipeline import FinSightRAG


def evaluate_retrieval(
    rag: FinSightRAG, dataset_path: Path, *, mode: str = "hybrid", top_k: int = 5
) -> dict[str, Any]:
    examples = json.loads(dataset_path.read_text(encoding="utf-8"))
    rows = []
    for example in examples:
        hits, _ = rag.retrieve(example["question"], mode=mode, top_k=top_k)
        retrieved_pages = [hit.chunk.page_number for hit in hits]
        retrieved_sources = [
            {"ticker": hit.chunk.ticker, "page": hit.chunk.page_number} for hit in hits
        ]
        if example.get("relevant_sources"):
            relevant = {
                (str(source["ticker"]).upper(), int(source["page"]))
                for source in example["relevant_sources"]
            }
            matches = [
                (source["ticker"].upper(), source["page"]) in relevant
                for source in retrieved_sources
            ]
        else:
            relevant_pages = {int(page) for page in example["relevant_pages"]}
            matches = [page in relevant_pages for page in retrieved_pages]
        matched = sum(matches)
        first_rank = next(
            (rank for rank, is_match in enumerate(matches, 1) if is_match), None
        )
        rows.append(
            {
                "question": example["question"],
                "context_recall": float(bool(matched)),
                "context_precision": matched / max(1, len(retrieved_pages)),
                "reciprocal_rank": 0.0 if first_rank is None else 1.0 / first_rank,
                "retrieved_pages": retrieved_pages,
                "retrieved_sources": retrieved_sources,
            }
        )
    return {
        "mode": mode,
        "top_k": top_k,
        "examples": len(rows),
        "context_recall": mean(row["context_recall"] for row in rows),
        "context_precision": mean(row["context_precision"] for row in rows),
        "mrr": mean(row["reciprocal_rank"] for row in rows),
        "details": rows,
    }


def answer_for_evaluation(
    rag: FinSightRAG, question: str, mode: str, cache: dict[str, Any]
) -> tuple[str, list[str]]:
    """Return an answer and the exact context behind it, reusing a cached answer.

    The key covers everything that shapes the answer, so a new corpus, retrieval mode,
    prompt, or model never reuses an answer that was written from other evidence.
    """
    hits, _ = rag.retrieve(question, mode=mode)
    sources = build_sources(hits, rag.settings.max_context_characters)
    contexts = [source.text for source in sources]
    fingerprint = json.dumps([rag.settings.groq_model, SYSTEM_PROMPT, question, contexts])
    key = hashlib.sha256(fingerprint.encode("utf-8")).hexdigest()
    if key not in cache:
        result = rag.ask(question, mode=mode)
        cache[key] = {
            "question": question,
            "mode": mode,
            "model": result.model,
            "answer": result.answer,
            "contexts": [source.text for source in result.sources],
        }
    return cache[key]["answer"], cache[key]["contexts"]


def evaluate_with_ragas(
    rag: FinSightRAG, dataset_path: Path, *, mode: str = "hybrid"
) -> dict[str, Any]:
    """Run generation metrics with Ragas; kept optional because it makes paid LLM calls."""
    try:
        from openai import AsyncOpenAI
        from ragas.cache import DiskCacheBackend
        from ragas.embeddings import HuggingFaceEmbeddings
        from ragas.llms import llm_factory
        from ragas.metrics.collections import (
            AnswerRelevancy,
            ContextPrecision,
            ContextRecall,
            Faithfulness,
        )
    except ImportError as exc:
        raise RuntimeError("Install the evaluation dependencies from requirements.txt.") from exc

    examples = json.loads(dataset_path.read_text(encoding="utf-8"))
    max_examples = int(os.getenv("RAGAS_MAX_EXAMPLES", "0"))
    if max_examples > 0:
        examples = examples[:max_examples]
    if not rag.settings.groq_api_key:
        raise ValueError("GROQ_API_KEY is required for Ragas LLM-as-judge evaluation.")

    judge_model = os.getenv("RAGAS_JUDGE_MODEL", "openai/gpt-oss-20b")
    evaluator_llm = llm_factory(
        judge_model,
        provider="openai",
        # Ragas 0.4's generic Groq adapter expects an Anthropic-style
        # ``messages`` client. Groq's OpenAI-compatible endpoint gives Ragas
        # the client shape it expects while still using the configured Groq model.
        client=AsyncOpenAI(
            api_key=rag.settings.groq_api_key,
            base_url="https://api.groq.com/openai/v1",
        ),
        cache=DiskCacheBackend(cache_dir=".cache/ragas"),
        temperature=0.0,
        max_tokens=2_048,
    )
    evaluator_embeddings = HuggingFaceEmbeddings(model=rag.settings.embedding_model)
    scorers = {
        "faithfulness": Faithfulness(llm=evaluator_llm),
        "answer_relevancy": AnswerRelevancy(
            llm=evaluator_llm, embeddings=evaluator_embeddings
        ),
        "context_precision": ContextPrecision(llm=evaluator_llm),
        "context_recall": ContextRecall(llm=evaluator_llm),
    }

    rows: list[dict[str, Any]] = []
    throttle_seconds = float(os.getenv("RAGAS_THROTTLE_SECONDS", "16"))
    answer_cache_path = Path(".cache/ragas_answers.json")
    answer_cache_path.parent.mkdir(parents=True, exist_ok=True)
    if answer_cache_path.exists():
        answer_cache = json.loads(answer_cache_path.read_text(encoding="utf-8"))
    else:
        answer_cache = {}

    def score_with_retry(scorer: Any, **kwargs: Any) -> float:
        for attempt in range(5):
            try:
                value = float(scorer.score(**kwargs).value)
            except Exception as exc:
                message = str(exc).lower()
                if "429" not in message and "rate limit" not in message:
                    raise
                if attempt == 4:
                    raise
                time.sleep(max(throttle_seconds, 5 * (2**attempt)))
            else:
                time.sleep(throttle_seconds)
                return value
        raise RuntimeError("Ragas scorer exhausted its retry budget.")

    def answer_and_contexts(question: str) -> tuple[str, list[str]]:
        for attempt in range(5):
            try:
                answer, contexts = answer_for_evaluation(rag, question, mode, answer_cache)
            except Exception as exc:
                message = str(exc).lower()
                if "429" not in message and "rate limit" not in message:
                    raise
                if attempt == 4:
                    raise
                time.sleep(max(90.0, throttle_seconds * (attempt + 1)))
            else:
                answer_cache_path.write_text(
                    json.dumps(answer_cache, indent=2, ensure_ascii=False), encoding="utf-8"
                )
                return answer, contexts
        raise RuntimeError("RAG answer generation exhausted its retry budget.")

    for example in examples:
        answer, retrieved_contexts = answer_and_contexts(example["question"])
        common = {
            "user_input": example["question"],
            "response": answer,
            "retrieved_contexts": retrieved_contexts,
        }
        rows.append(
            {
                "question": example["question"],
                "faithfulness": score_with_retry(scorers["faithfulness"], **common),
                "answer_relevancy": score_with_retry(
                    scorers["answer_relevancy"],
                    user_input=example["question"],
                    response=answer,
                ),
                "context_precision": score_with_retry(
                    scorers["context_precision"],
                    user_input=example["question"],
                    reference=example["reference_answer"],
                    retrieved_contexts=retrieved_contexts,
                ),
                "context_recall": score_with_retry(
                    scorers["context_recall"],
                    user_input=example["question"],
                    reference=example["reference_answer"],
                    retrieved_contexts=retrieved_contexts,
                ),
            }
        )
    return {
        metric: mean(row[metric] for row in rows)
        for metric in ("faithfulness", "answer_relevancy", "context_precision", "context_recall")
    } | {"mode": mode, "examples": len(rows), "details": rows}
