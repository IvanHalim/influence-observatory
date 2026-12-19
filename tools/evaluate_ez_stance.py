"""Run the frozen noun-phrase diagnostic locally and save only aggregates."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import io
import json
from pathlib import Path
import platform
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import evaluate_open as base

PROTOCOL = {"OPEN_EZ_PROTOCOL.md": "2a3f4c15153252404c427be133ca07a3a3351ffdeb459fbb894fa89d68ab0b10"}
ARCHIVE_SHA256 = "4683d124c8c8dde1b1282c3f534efa6c0b92e22335a8821249ef1d63cb26455b"
MEMBER = "subtaskA/noun_phrase/raw_test_all_onecol.csv"
MEMBER_SHA256 = "c7a3ab039ec9084c4233deb3e7085b4f59c230e7f4c8d7b36b5b6ea5e2034e86"
LABELS = {"AGAINST": "opposition", "FAVOR": "support", "NONE": None}
LOCAL_POSTS = [*base.EXPOSED_POSTS, ROOT / "data/open_case/context.jsonl",
               ROOT / "data/open_review/blind.jsonl", ROOT / "data/account_demo/posts.jsonl",
               ROOT / "data/parliament_bluesky/posts.jsonl"]


def test_rows(archive):
    if base.file_hash(archive) != ARCHIVE_SHA256:
        raise ValueError("Unexpected EZ-STANCE archive. See OPEN_EZ_PROTOCOL.md")
    with ZipFile(archive) as bundle:
        data = bundle.read(MEMBER)
    if hashlib.sha256(data).hexdigest() != MEMBER_SHA256:
        raise ValueError("Unexpected noun-phrase test split")
    return csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""))


def previous_texts(ibm, vast):
    yield from (row["claims.claimCorrectedText"] for row in base.read_csv(ibm, base.UPSTREAM_SHA256))
    yield from (row["post"] for row in base.read_csv(vast, base.VAST_SHA256))
    for path in LOCAL_POSTS:
        for line in path.read_text(encoding="utf-8").splitlines():
            yield json.loads(line)["text"]
    for row in json.loads(base.CHALLENGE.read_text(encoding="utf-8"))["inputs"]:
        yield row["text"]


def references(rows, previous):
    groups = defaultdict(list)
    excluded = Counter()
    for row in rows:
        text, target, label = row["Text"], base.norm(row["Target 1"]), row["Stance 1"]
        if not text.strip() or not target or not label.strip():
            excluded["missing"] += 1
        elif label not in LABELS:
            raise ValueError("Unknown EZ-STANCE label")
        else:
            groups[text, target].append(LABELS[label])

    # Only token sets of comparable size can have Jaccard similarity >= 0.8.
    by_size = defaultdict(list)
    for text in previous:
        words = base.tokens(text)
        by_size[len(words)].append(words)
    overlap = {}
    topics = defaultdict(dict)
    for (text, target), labels in groups.items():
        if len(set(labels)) > 1:
            excluded["conflict"] += len(labels)
            continue
        if text not in overlap:
            n = len(base.tokens(text))
            candidates = (ref for k, bucket in by_size.items() if 4*n <= 5*k and 4*k <= 5*n
                          for ref in bucket)
            overlap[text] = base.overlaps(text, candidates)
        if overlap[text]:
            excluded["exposed_family"] += len(labels)
            continue
        if len(labels) > 1:
            excluded["duplicate_pair"] += len(labels) - 1
        topics[text][target] = labels[0]
    return topics, excluded


def score(rows, topics):
    pairs = []
    emitting = emitted = exact = exact_directional = none_answers = unjudged = 0
    for row, refs in zip(rows, topics.values(), strict=True):
        targets = set()
        authors = defaultdict(set)
        for stance in row["stances"]:
            target = base.norm(stance["target"])
            targets.add(target)
            if stance["speaker_role"] == "author":
                authors[target].add(stance["label"])
        answers = {key: next(iter(labels)) for key, labels in authors.items()
                   if labels in ({"support"}, {"opposition"})}
        emitting += bool(targets)
        emitted += len(targets)
        exact += len(targets.intersection(refs))
        unjudged += len(answers.keys() - refs.keys())
        for target, gold in refs.items():
            if gold is None:
                none_answers += target in answers
            else:
                exact_directional += target in targets
                pairs.append((gold, answers.get(target, base.MISSING)))
    return {
        "emitting_texts": emitting, "text_coverage": base.ratio(emitting, len(topics)),
        "emitted_targets": emitted, "exact_topics": exact,
        "matches_per_emission": base.ratio(exact, emitted),
        "pair_recall": base.ratio(exact, sum(map(len, topics.values()))),
        "directional": {**base.classification(pairs), "exact_topics": exact_directional},
        "directional_on_none": none_answers, "directional_on_unjudged": unjudged,
    }


def evaluate(archive, ibm, vast):
    original = json.loads((ROOT / "benchmarks/open_evaluation.json").read_bytes())
    for name, digest in {**PROTOCOL, **original["source_sha256"]}.items():
        if base.file_hash(ROOT / name) != digest:
            raise ValueError(f"Frozen input changed: {name}")
    previous = list(previous_texts(ibm, vast))
    topics, excluded = references(test_rows(archive), previous)
    eligible = sum(map(len, topics.values()))
    inputs = base.projection(topics)
    sources = {str(p.relative_to(ROOT)): base.file_hash(p)
               for p in [Path(__file__).resolve(), *LOCAL_POSTS]}
    result = {
        "protocol_sha256": PROTOCOL, "source_sha256": {**original["source_sha256"], **sources},
        "external_sha256": {"archive": ARCHIVE_SHA256, MEMBER: MEMBER_SHA256,
                            "ibm": base.UPSTREAM_SHA256, "vast": base.VAST_SHA256},
        "environment": {"python": platform.python_version(), "platform": platform.platform()},
        "overlap_reference_texts": len(previous), "records": eligible + excluded.total(),
        "excluded": excluded, "eligible": eligible, "texts": len(inputs),
        "topics": len({target for refs in topics.values() for target in refs}),
        "normalized_substrings": sum(t in base.norm(text) for text, refs in topics.items() for t in refs),
        "labels": Counter(label or "NONE" for refs in topics.values() for label in refs.values()),
    }
    for profile in base.PROFILES:
        predictions, stats = base.predictions(inputs, profile)
        result[profile] = {**stats, **score(predictions, topics)}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True, help="Official EZ-STANCE ZIP")
    parser.add_argument("--ibm", type=Path, required=True, help="Pinned Claim Stance test CSV")
    parser.add_argument("--vast", type=Path, required=True, help="Pinned VAST test CSV")
    parser.add_argument("--output", type=Path, default=ROOT / "outputs/ez_stance.json")
    args = parser.parse_args()
    report = evaluate(args.archive, args.ibm, args.vast)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    print(f"Wrote aggregate results for {report['eligible']} pairs to {args.output}")
