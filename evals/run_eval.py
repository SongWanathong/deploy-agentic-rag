"""Phase 4 evaluation script comparing retrieval/answer quality and latency."""

import argparse
import asyncio
import json
import os
from pathlib import Path
import time
import urllib.request
from typing import Any


def load_dataset(path: Path) -> list[dict[str, Any]]:
    """Load JSONL evaluation cases."""
    cases: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped:
            cases.append(json.loads(stripped))
    return cases


def score_keywords(answer: str, expected_keywords: list[str]) -> float:
    """Compute simple keyword recall score in [0.0, 1.0]."""
    if not expected_keywords:
        return 1.0
    lowered = answer.lower()
    hits = sum(1 for kw in expected_keywords if kw.lower() in lowered)
    return hits / len(expected_keywords)


def init_optional_langfuse():
    """Initialize Langfuse client if credentials are set in environment."""
    pub = os.getenv("LANGFUSE_PUBLIC_KEY", "")
    sec = os.getenv("LANGFUSE_SECRET_KEY", "")
    if not (pub and sec):
        return None
    from langfuse import Langfuse

    return Langfuse(
        public_key=pub,
        secret_key=sec,
        host=os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com"),
    )


async def evaluate_via_database(dataset_path: Path, session_id: str) -> None:
    """Run eval questions directly against the backend agent in an existing session."""
    import asyncpg
    from app.agent.orchestrator import stream_agent_response
    from app.agent.tools import AgentDeps
    from app.config import get_settings

    settings = get_settings()
    pool = await asyncpg.create_pool(dsn=settings.database_url, min_size=1, max_size=4)
    langfuse = init_optional_langfuse()
    cases = load_dataset(dataset_path)

    try:
        total_score = 0.0
        for case in cases:
            deps = AgentDeps(pool=pool, session_id=session_id, settings=settings)
            t0 = time.perf_counter()
            tokens: list[str] = []
            async for event in stream_agent_response(case["question"], deps):
                if event["type"] == "token":
                    tokens.append(event["content"])
            latency_ms = (time.perf_counter() - t0) * 1000.0
            answer = "".join(tokens)
            score = score_keywords(answer, case.get("expected_keywords", []))
            total_score += score

            print(
                f"[{case['id']}] category={case['category']} "
                f"score={score:.2f} latency={latency_ms:.0f}ms "
                f"citations={len(deps.collected_citations)}"
            )

            if langfuse is not None:
                trace = langfuse.trace(
                    name="eval_deepseek_r1",
                    input={"question": case["question"], "category": case["category"]},
                    output={"answer": answer[:500], "latency_ms": round(latency_ms, 1)},
                )
                trace.score(name="keyword_recall", value=score)

        avg = total_score / len(cases) if cases else 0.0
        print(f"Average keyword_recall across {len(cases)} cases: {avg:.2f}")
    finally:
        if langfuse is not None:
            langfuse.flush()
        await pool.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Agentic RAG evaluation")
    parser.add_argument(
        "--dataset",
        type=Path,
        default=Path(__file__).with_name("dataset_deepseek_r1.jsonl"),
    )
    parser.add_argument(
        "--session-id",
        default="",
        help="Internal DB session_id containing the uploaded DeepSeek-R1 PDF",
    )
    parser.add_argument(
        "--health-url",
        default="http://127.0.0.1:8000/health",
        help="Backend health check URL",
    )
    args = parser.parse_args()

    if not args.session_id:
        with urllib.request.urlopen(args.health_url, timeout=5) as resp:
            print("Backend health:", resp.read().decode("utf-8"))
        print("Dataset validated:", len(load_dataset(args.dataset)), "cases")
        print("Pass --session-id <id> to run full RAG evaluation against PostgreSQL.")
        return

    asyncio.run(evaluate_via_database(args.dataset, args.session_id))


if __name__ == "__main__":
    main()
