"""Evaluate independent, human-reviewed acceptance JSONL; never manufacture gold data."""
import argparse
import json
from pathlib import Path


def evaluate(records, minimum_cases=200):
    recalls, claims, refusals = [], [], []
    errors = []
    identifiers = set()
    for row in records:
        if not row.get("case_id") or row["case_id"] in identifiers:
            errors.append("Acceptance case_id must be present and unique")
        identifiers.add(row.get("case_id"))
        if row.get("split") != "acceptance" or not row.get("reviewer") or not row.get("author") or row.get("reviewer") == row.get("author"):
            errors.append("Every acceptance case requires an independent reviewer and acceptance split")
        gold = set(row.get("gold_document_ids", []))
        if gold:
            recalls.append(len(gold & set(row.get("retrieved_document_ids", [])[:10])) / len(gold))
        else:
            refusals.append(bool(row.get("answer_is_refusal")))
        claims.extend(bool(c["supported"]) for c in row.get("reviewed_claims", []) if "supported" in c)
        if row.get("unauthorized_disclosure"):
            errors.append("Unauthorized disclosure is a hard failure")
    mean = lambda values: sum(values)/len(values) if values else None
    metrics = {"recall_at_10": mean(recalls), "claim_support": mean(claims), "correct_refusal": mean(refusals)}
    passed = len(records) >= minimum_cases and not errors and all(metrics[k] is not None and metrics[k] >= v for k, v in {"recall_at_10":.90,"claim_support":.95,"correct_refusal":.95}.items())
    return {"cases":len(records),"minimum_cases":minimum_cases,"metrics":metrics,"errors":sorted(set(errors)),
            "release_gate":"PASS" if passed else "BLOCKED", "note":"Engineering acceptance only; clinical and quality release remain separately approved"}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args=parser.parse_args()
    rows=[json.loads(line) for line in args.dataset.read_text().splitlines() if line.strip()]
    report=evaluate(rows)
    args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(report["release_gate"])
    raise SystemExit(0 if report["release_gate"]=="PASS" else 1)


if __name__=="__main__":
    main()
