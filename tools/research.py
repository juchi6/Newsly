"""Research a topic via Perplexity's Sonar API and save a synthesized answer + citations.

Usage:
    python tools/research.py --topic "the future of small modular reactors"

Importable:
    from tools.research import run_research
    result = run_research("topic here")
"""
import argparse
import json
import time

import requests

try:
    from tools.common import require_env, slugify, timestamp, tmp_dir
except ImportError:
    from common import require_env, slugify, timestamp, tmp_dir

PERPLEXITY_URL = "https://api.perplexity.ai/chat/completions"

SYSTEM_PROMPT = (
    "You are a research assistant preparing source material for a newsletter. "
    "Give a thorough, well-organized answer covering the most important and most "
    "recent developments on the topic, with concrete facts and figures where "
    "available. Prefer specific numbers, dates, and named sources over vague claims."
)


def run_research(topic, model="sonar-pro", recency=None, max_retries=3):
    """Query Perplexity for a topic, retrying on rate limits/server errors.

    Returns a dict: {query, answer, citations, usage, fetched_at, _path}
    and writes the same payload to .tmp/research_<slug>_<ts>.json.
    """
    api_key = require_env("PERPLEXITY_API_KEY")

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": topic},
        ],
    }
    if recency:
        payload["search_recency_filter"] = recency

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    resp = None
    last_error = None
    for attempt in range(max_retries):
        try:
            resp = requests.post(PERPLEXITY_URL, headers=headers, json=payload, timeout=60)
            if resp.status_code == 429 or resp.status_code >= 500:
                last_error = RuntimeError(f"Perplexity returned {resp.status_code}: {resp.text[:300]}")
                time.sleep(2 ** attempt)
                continue
            resp.raise_for_status()
            break
        except requests.RequestException as exc:
            last_error = exc
            time.sleep(2 ** attempt)
    else:
        raise RuntimeError(f"Perplexity research failed after {max_retries} attempts: {last_error}")

    data = resp.json()
    message = data["choices"][0]["message"]
    answer = message.get("content", "")

    raw_citations = data.get("citations", []) or []
    if raw_citations and isinstance(raw_citations[0], str):
        citations = [{"url": url} for url in raw_citations]
    else:
        citations = raw_citations

    result = {
        "query": topic,
        "answer": answer,
        "citations": citations,
        "usage": data.get("usage", {}),
        "fetched_at": timestamp(),
    }

    out_path = tmp_dir() / f"research_{slugify(topic)}_{timestamp()}.json"
    out_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    result["_path"] = str(out_path)
    return result


def main():
    parser = argparse.ArgumentParser(description="Research a topic via Perplexity")
    parser.add_argument("--topic", required=True)
    parser.add_argument("--model", default="sonar-pro")
    parser.add_argument("--recency", default=None, choices=["day", "week", "month", "year"])
    args = parser.parse_args()

    result = run_research(args.topic, model=args.model, recency=args.recency)
    print(f"Saved research to {result['_path']}")
    print(f"{len(result['citations'])} citation(s)")
    print(result["answer"][:500])


if __name__ == "__main__":
    main()
