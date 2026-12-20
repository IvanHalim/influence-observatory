"""Reproduce the prespecified synthetic experiment in docs/REFERENCE_EVALUATION.md."""

from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import random
from statistics import mean
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from influence_observatory.contextual import compare
from influence_observatory.ingest import import_dataset


FAMILIES = ("shared_news", "high_volume", "common_schedules", "synchronized",
            "narrow_synchronization", "sparse_synchronization")
DATA_ROOT, SHUFFLE_ROOT = 2039137609, 1210768318
DATASETS = 16
OPTIONS = dict(method="normalized", min_events=2, min_similarity=70, window_seconds=3600,
               repeats=19, comparison_limit=2_000_000)


def generate(family, seed):
    rng = random.Random(seed)
    start = datetime(2025, 1, 10, tzinfo=timezone.utc)
    people = [f"u{i:02}" for i in range(24)]
    rng.shuffle(people)
    rows = []

    def add(author, hour, text, second, platform="local", language="en"):
        stamp = start + timedelta(hours=hour, seconds=second)
        rows.append(dict(post_id=str(len(rows)), account_id=author, text=text,
                         platform_namespace=platform, language=language, timestamp=stamp.isoformat()))

    def audience(authors, hour, bulletins, copies, platform="local", language="en"):
        texts = [f"Service update {len(rows)} edition {i}"
                 for i in range(bulletins) for _ in range(copies)]
        texts += [f"Local comment {len(rows)} number {i}" for i in range(len(authors) - len(texts))]
        rng.shuffle(texts)
        for author, text in zip(authors, texts):
            add(author, hour, text, rng.randrange(3600), platform, language)

    if family == "high_volume":
        audience(people[:4] * 12 + people[4:] * 2, 0, 6, 6)
    elif family in ("shared_news", "common_schedules"):
        for i in range(6):
            authors = people[i * 4:i * 4 + 4] * 4
            if family == "shared_news":
                audience(authors, 0, 2, 4, f"site{i // 3}", ("en", "fr", "id")[i % 3])
            else:
                for day in range(2):
                    audience(authors, 24 * day + 3 * i, 1, 5)
    elif family in FAMILIES[3:]:
        for i in range(6):
            for j in range(2):
                hour = {"synchronized": 0, "narrow_synchronization": i,
                        "sparse_synchronization": 2 * i + j}[family]
                second = rng.randrange(3590)
                text = f"Service update {i} edition {j}"
                add(people[2 * i], hour, text, second)
                add(people[2 * i + 1], hour, text, second + rng.randint(1, 9))
        if family == "synchronized":
            for author in people[12:] * 2:
                add(author, 0, f"Local comment {len(rows)}", rng.randrange(3600))
    else:
        raise ValueError("Unknown scenario")
    rng.shuffle(rows)
    return rows


def run(path, family, data_seed, shuffle_seed):
    rows = generate(family, data_seed)
    path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows),
                    encoding="utf-8", newline="\n")
    imported = import_dataset([path], account_mode=True)
    if imported.issues or len(imported.posts) != len(rows):
        raise ValueError("Unexpected quality issue in synthetic study")
    result = compare(imported, seed=shuffle_seed, **OPTIONS)
    if result["status"] != "complete":
        raise ValueError(result["reason"])
    record = dict(data_seed=data_seed, shuffle_seed=shuffle_seed, run_id=result["run_id"],
                  observed=result["observed"], posts=len(rows), accounts=result["accounts"],
                  candidate_pairs=result["candidate_pairs"], comparisons=result["comparisons"])
    for model in ("legacy", "contextual"):
        record[model] = {k: result[model][k] for k in (
            "counts", "mean", "sd", "difference", "effective", "valid", "degenerate", "movable_posts")}
    return record


def summarize(runs):
    result = dict(observed=mean(r["observed"] for r in runs))
    for model in ("legacy", "contextual"):
        records = [r[model] for r in runs]
        result[model] = dict(mean=mean(r["mean"] for r in records),
                             sd=mean(r["sd"] for r in records),
                             difference=mean(r["difference"] for r in records),
                             absolute_difference=mean(abs(r["difference"]) for r in records),
                             degenerate=sum(r["degenerate"] for r in records))
    return result


def evaluate():
    protocol = (ROOT / "docs/REFERENCE_EVALUATION.md").read_text(encoding="utf-8")
    frozen = protocol.partition("## Recorded outcomes")[0].rstrip() + "\n"
    data_rng, shuffle_rng = random.Random(DATA_ROOT), random.Random(SHUFFLE_ROOT)
    scenarios = {}
    with TemporaryDirectory() as directory:
        path = Path(directory) / "posts.jsonl"
        for family in FAMILIES:
            runs = [run(path, family, data_rng.getrandbits(32), shuffle_rng.getrandbits(32))
                    for _ in range(DATASETS)]
            scenarios[family] = dict(summary=summarize(runs), runs=runs)
    return dict(protocol_sha256=sha256(frozen.encode()).hexdigest(), data_root=DATA_ROOT,
                shuffle_root=SHUFFLE_ROOT, datasets_per_family=DATASETS, settings=OPTIONS,
                scenarios=scenarios)


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2, allow_nan=False))
