"""Runs eval/questions.json against a running service and reports retrieval and refusal metrics."""
import argparse
import json
import pathlib

import requests

ROOT = pathlib.Path(__file__).resolve().parent.parent


def rate(items, key):
    return round(sum(1 for r in items if r[key]) / len(items), 2) if items else None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--label", required=True, help="name for this run, e.g. chunk500")
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--top-k", type=int, default=5)
    args = parser.parse_args()

    questions = json.loads((ROOT / "eval" / "questions.json").read_text())

    total_chunks = 0
    # make sure every PDF in data/ is ingested (identical files are a no-op)
    for pdf in sorted((ROOT / "data").glob("*.pdf")):
        with open(pdf, "rb") as f:
            r = requests.post(f"{args.url}/v1/documents", files={"file": (pdf.name, f, "application/pdf")})
        r.raise_for_status()
        total_chunks += r.json()["document"]["chunk_count"]

    rows = []
    for q in questions:
        text = q["question"]
        hits = requests.post(f"{args.url}/v1/search", json={"query": text, "top_k": args.top_k}).json()["results"]
        chat = requests.post(f"{args.url}/v1/chat", json={"question": text, "top_k": args.top_k}).json()

        row = {
            "question": text,
            "answerable": q["expected_document"] is not None,
            "answered": bool(chat["citations"]),
            "confidence": chat["confidence"],
        }
        if row["answerable"]:
            docs = [h["document"] for h in hits]
            joined = " ".join(h["content"] for h in hits).lower()
            row["hit_at_k"] = q["expected_document"] in docs
            row["top1"] = bool(docs) and docs[0] == q["expected_document"]
            row["keyword_hit"] = any(k.lower() in joined for k in q.get("expected_keywords", []))
            row["cited_correct_doc"] = any(c["document"] == q["expected_document"] for c in chat["citations"])
        rows.append(row)

    answerable = [r for r in rows if r["answerable"]]
    unanswerable = [r for r in rows if not r["answerable"]]
    summary = {
        "label": args.label,
        "questions": len(rows),
        "total_chunks": total_chunks,
        "hit_at_k": rate(answerable, "hit_at_k"),
        "top1": rate(answerable, "top1"),
        "keyword_hit": rate(answerable, "keyword_hit"),
        "answered_when_answerable": rate(answerable, "answered"),
        "cited_correct_doc": rate(answerable, "cited_correct_doc"),
        "refused_when_unanswerable": (
            round(sum(1 for r in unanswerable if not r["answered"]) / len(unanswerable), 2)
            if unanswerable else None
        ),
    }

    out_dir = ROOT / "eval" / "results"
    out_dir.mkdir(exist_ok=True)
    (out_dir / f"{args.label}.json").write_text(json.dumps({"summary": summary, "rows": rows}, indent=2))

    for r in rows:
        ok = (r["answered"] and r.get("cited_correct_doc")) if r["answerable"] else not r["answered"]
        print(f"{'PASS' if ok else 'FAIL'}  conf={r['confidence']:<5}  {r['question']}")
    print()
    for key, value in summary.items():
        print(f"{key:28} {value}")


if __name__ == "__main__":
    main()