"""RAG 检索评测：python -m eval.run_rag"""
import asyncio
import json
from datetime import datetime
from pathlib import Path

from atguigu.app.services.knowledge import search_kb
from atguigu.infrastructure.db import async_engine

EVAL_DIR = Path(__file__).resolve().parent
REPORT_DIR = EVAL_DIR / "reports"


def load_cases() -> list[dict]:
    content = (EVAL_DIR / "rag_golden.jsonl").read_text(encoding="utf-8")
    return [json.loads(line) for line in content.splitlines() if line.strip()]


async def evaluate_case(case: dict) -> dict:
    result = await search_kb(case["question"])
    matches = result.get("data", {}).get("matches", []) if result.get("success") else []
    joined = "\n".join(match["content"] for match in matches)
    return {
        "id": case["id"],
        "question": case["question"],
        "hit": any(keyword in joined for keyword in case["expect_any"]),
        "file_hit": any(match["file_name"] == case["expect_file"] for match in matches),
        "top_score": matches[0]["score"] if matches else 0.0,
        "sources": [match["file_name"] for match in matches],
    }


async def main() -> None:
    cases = load_cases()
    rows = [await evaluate_case(case) for case in cases]
    hit_count = sum(1 for row in rows if row["hit"])
    file_hit_count = sum(1 for row in rows if row["file_hit"])
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    summary = {
        "total": len(rows),
        "hit": hit_count,
        "hit_rate": round(hit_count / len(rows), 4) if rows else 0,
        "file_hit": file_hit_count,
        "file_hit_rate": round(file_hit_count / len(rows), 4) if rows else 0,
        "avg_top_score": round(sum(row["top_score"] for row in rows) / len(rows), 4) if rows else 0,
        "cases": rows,
    }
    (REPORT_DIR / f"rag-{timestamp}.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    lines = [
        f"# RAG 检索评测 {timestamp}",
        "",
        f"- 用例数：{len(rows)}",
        f"- hit@3：{hit_count}/{len(rows)}（{summary['hit_rate']:.0%}）",
        f"- 文档命中@3：{file_hit_count}/{len(rows)}（{summary['file_hit_rate']:.0%}）",
        f"- 平均最高相似度：{summary['avg_top_score']}",
        "",
        "| 用例 | 命中 | 文档命中 | 最高分 | 来源 | 问题 |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for row in rows:
        lines.append(
            f"| {row['id']} | {'Y' if row['hit'] else 'N'} | {'Y' if row['file_hit'] else 'N'} "
            f"| {row['top_score']} | {'、'.join(row['sources']) or '-'} | {row['question']} |"
        )
    (REPORT_DIR / f"rag-{timestamp}.md").write_text("\n".join(lines), encoding="utf-8")
    await async_engine.dispose()
    print(f"RAG hit@3 {hit_count}/{len(rows)}; report: {REPORT_DIR / f'rag-{timestamp}.md'}")


if __name__ == "__main__":
    asyncio.run(main())
