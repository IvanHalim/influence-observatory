"""Reproduce the CC BY-SA external target probe from the pinned upstream test.csv."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM_SHA256 = "15d385d505b763eaea7461fcdaa0d00ac687d298701fc17bb8a7513bde8a0aed"
TOPICS = {
    "This house believes that endangered species should be protected",
    "This house believes that wind power should be a primary focus of future energy supply",
}


def prepare(source, output):
    if hashlib.sha256(source.read_bytes()).hexdigest() != UPSTREAM_SHA256:
        raise ValueError("Expected the pinned IBM Claim Stance test.csv, see data/target_probe/SOURCE.md")
    with source.open(encoding="utf-8-sig", newline="") as stream:
        rows = [row for row in csv.DictReader(stream) if row["topicText"] in TOPICS]
    if len(rows) != 119:
        raise ValueError("Unexpected number of topic rows")
    with output.open("w", encoding="utf-8", newline="\n") as target:
        for row in rows:
            text = row["claims.claimCorrectedText"]
            span = None
            if row["claims.Compatible"] == "yes":
                start = int(float(row["claims.claimTarget.span.start"]))
                end = int(float(row["claims.claimTarget.span.end"]))
                span = {"start": start, "end": end, "text": row["claims.claimTarget.text"]}
                if not (0 <= start < end <= len(text) and text[start:end] == span["text"]):
                    raise ValueError("Gold span does not index the corrected text")
            item = {"claim_id": row["claims.claimId"], "topic_id": row["topicId"],
                    "text": text, "topic": row["topicText"], "claim_target": span}
            target.write(json.dumps(item, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("test_csv", type=Path)
    args = parser.parse_args()
    prepare(args.test_csv, ROOT / "data/target_probe/environment.jsonl")
