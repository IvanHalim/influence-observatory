"""Select previously unused EZ-STANCE texts, run explicit local inference or rescore saved outputs."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
from importlib import metadata
import io
import json
from pathlib import Path
import platform
import random
import sys
import time
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from influence_observatory.ingest import file_hash, stable_hash
from influence_observatory.narrative import analyze_narratives
from tools import evaluate_ez_stance as ez, evaluate_open as base

MEMBER = "subtaskA/noun_phrase/raw_val_all_onecol.csv"
MEMBER_SHA256 = "914c4427313fc6b09fea259c356bf00841e241287a597d922a070ba498cafc31"
DEVELOPMENT = ROOT / "data/model_case/posts.jsonl"
DIAGNOSTIC = DEVELOPMENT.with_name("diagnostic.json")
PROFILES = ("open-en", "open-model")
DIRECTIONS = {"support", "opposition"}
GOAL = 200
SAMPLE_SHA256 = "e4f051c5bd05874bf456621dba844b841c2a7d84ef63dbb353b50aceee320a0d"
MODEL_SHA256 = "3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597"
PROMPT_SHA256 = "8c0144a09199ff6bafd2bb60cebe7d7d341f3620286c4028d06ce91fba4b434a"
RUNTIME = "0.3.16"
BUDGET = {"max_calls": 500, "wall_seconds": 2400}


def validation(archive):
    """Use subtask B's keyword-to-domain mapping for reporting only."""
    domains = {}
    with ZipFile(archive) as bundle:
        for name in bundle.namelist():
            if (name.startswith("subtaskB/noun_phrase/") and name.endswith("/raw_test_all_onecol.csv")
                    and name.count("/") == 3):
                domain = name.split("/")[2].removesuffix("_domain")
                with bundle.open(name) as raw:
                    for row in csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8-sig", newline="")):
                        if domains.setdefault(row["Keywords"], domain) != domain:
                            raise ValueError("Ambiguous domain for an upstream keyword")
        data = bundle.read(MEMBER)
    if hashlib.sha256(data).hexdigest() != MEMBER_SHA256:
        raise ValueError("Unexpected validation split")
    rows = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline="")))
    return rows, domains


def select(rows, previous, exposed_targets, domains, goal=GOAL):
    """Sample by text only. Keep the final source's full set of directional pairs."""
    topics, excluded = ez.references(rows, previous)
    wording, keywords = {}, {}
    for row in rows:
        text = row["Text"]
        target = row["Target 1"]
        wording.setdefault((text, base.norm(target)), target)
        if keywords.setdefault(text, row["Keywords"]) != row["Keywords"]:
            raise ValueError("A source cannot be assigned to two keyword clusters")
    sample, selected, matched = [], [], set()
    n = 0
    for text in sorted(topics, key=lambda s: stable_hash(["model-065", s])):
        refs = topics[text]
        pairs = [[wording[text, t], label] for t, label in refs.items() if label is not None]
        if len(pairs) < len(refs):
            excluded["non_directional"] += len(refs) - len(pairs)
        if not pairs:
            continue
        if exposed_targets.intersection(refs):
            excluded["exposed_target_family"] += len(pairs)
        elif n >= goal:
            excluded["outside_sample"] += len(pairs)
        elif matched.intersection(refs) or base.overlaps(text, selected):
            excluded["sample_overlap"] += len(pairs)
        else:
            keyword = keywords[text]
            sample.append({"text": text, "keyword": keyword, "domain": domains[keyword],
                           "pairs": pairs, "other_judged": [t for t, label in refs.items() if label is None]})
            n += len(pairs)
            matched.update(refs)
            selected.append(base.tokens(text))
    if n < goal or n + excluded.total() != len(rows):
        raise ValueError("Insufficient eligible directional judgments or inconsistent counts")
    return sample, excluded


def prepare(archive, ibm, vast):
    test = list(ez.test_rows(archive))  # Also pin-checks the complete archive.
    rows, domains = validation(archive)
    previous = list(ez.previous_texts(ibm, vast))
    previous.extend(r["Text"] for r in test)
    previous.extend(json.loads(line)["text"] for line in DEVELOPMENT.read_text(encoding="utf-8").splitlines())
    previous.extend(r["text"] for r in json.loads(DIAGNOSTIC.read_bytes()))
    sample, excluded = select(rows, previous, {base.norm(r["Target 1"]) for r in test}, domains)
    if stable_hash(sample) != SAMPLE_SHA256:
        raise ValueError("The overlap screen or selected sample differs from MODEL_PROTOCOL.md")
    counts = Counter(label for r in sample for _, label in r["pairs"])
    manifest = {
        "external_sha256": {"archive": ez.ARCHIVE_SHA256, MEMBER: MEMBER_SHA256,
                            ez.MEMBER: ez.MEMBER_SHA256, "ibm": base.UPSTREAM_SHA256, "vast": base.VAST_SHA256},
        "overlap_reference_rows": len(previous), "records": len(rows), "excluded": excluded,
        "eligible": counts.total(), "labels": counts, "texts": len(sample),
        "keywords": len({r["keyword"] for r in sample}),
        "texts_by_domain": Counter(r["domain"] for r in sample),
        "sample_sha256": stable_hash(sample),
        "discovery_input_sha256": stable_hash(inputs(sample)),
    }
    return sample, manifest


def inputs(sample):
    return base.projection(r["text"] for r in sample)


def inspect_record(source, prediction, counts):
    """Validate source alignment and reconstructed fields again during offline scoring."""
    if any(source[k] != prediction[k] for k in ("post_id", "text")):
        raise ValueError("Prediction and input differ")
    counts["status"][prediction["analysis_status"]] += 1
    inference = prediction.get("inference", {})
    if inference:
        counts["mode"][inference["mode"]] += 1
    error = inference.get("error")
    if not error and prediction["analysis_status"] not in {"analyzed", "partial", "abstained"}:
        error = prediction["analysis_status"]
    if error:
        counts["errors"][error] += 1
        if prediction["stances"] or prediction["claims"]:
            raise ValueError("Failed prediction contains annotations")
    targets = set()
    authors = defaultdict(set)
    for item in prediction["stances"] + prediction["claims"]:
        for key in ("evidence", "target_evidence"):
            span = item[key]
            if key == "target_evidence" and span is None:
                counts["fields"]["absent_target"] += 1
                continue
            a, b = span["start"], span["end"]
            if (span["field"] != "text" or type(a) is not int or type(b) is not int or
                    not 0 <= a < b <= len(source["text"]) or span["text"] != source["text"][a:b]):
                raise ValueError("Unreconstructable source evidence")
            counts["fields"][key] += 1
    for item in prediction["stances"]:
        target = base.norm(item["target"])
        targets.add(target)
        if item["speaker_role"] == "author":
            authors[target].add(item["label"])
    answers = {t: next(iter(y)) for t, y in authors.items() if len(y) == 1 and y <= DIRECTIONS}
    return targets, answers, error


def overlap(left, right):
    a, b = base.tokens(left), base.tokens(right)
    return 2 * len(a & b) / (len(a) + len(b)) if a and b else 0.0


def article_key(target):
    first, _, rest = target.partition(" ")
    return rest if rest and first in {"a", "an", "the"} else target


def equivalent_matches(refs, targets):
    """Match exact first. Only accept unique one-to-one article variants among leftovers."""
    matched = {t: t for t in refs & targets}
    for key in {article_key(t) for t in refs - targets}:
        source = [t for t in refs - targets if article_key(t) == key]
        dest = [t for t in targets - refs if article_key(t) == key]
        if len(source) == len(dest) == 1:
            matched[source[0]] = dest[0]
    return matched


def classify(pairs):
    result = base.classification(pairs)
    result["correct_coverage"] = base.ratio(result["correct"], result["n"])
    return result


def statistics():
    return {k: Counter() for k in ("status", "mode", "errors", "fields")}


def discovery(sample, records):
    stats, issues, texts = statistics(), Counter(), []
    pairs, relaxed = [], []
    exact = emitted = unjudged = emitting = equivalents = 0
    similarity = 0.0
    for source, case, row in zip(inputs(sample), sample, records, strict=True):
        targets, answers, error = inspect_record(source, row, stats)
        refs = {base.norm(t) for t, _ in case["pairs"]}
        matches = equivalent_matches(refs, targets)
        emitting += bool(targets)
        emitted += len(targets)
        unjudged += len(targets - refs - set(case["other_judged"]))
        equivalents += len(matches)
        text_pairs = []
        for topic, gold in case["pairs"]:
            target = base.norm(topic)
            exact += target in targets
            guess = answers.get(target, base.MISSING)
            best = max((overlap(target, t) for t in targets), default=0.0)
            similarity += best
            if error:
                issues[error] += 1
            elif target not in targets:
                issues["partial_token_overlap" if best else "target_missed"] += 1
            elif guess == base.MISSING:
                issues["stance_abstention"] += 1
            elif guess != gold:
                issues["wrong_direction"] += 1
            else:
                issues["correct"] += 1
            text_pairs.append((gold, guess))
            relaxed.append((gold, answers.get(matches.get(target), base.MISSING)))
        texts.append(text_pairs)
        pairs.extend(text_pairs)
    result = {
        **stats, "emitting_texts": emitting, "text_coverage": emitting / len(sample),
        "emitted_targets": emitted, "unjudged_targets": unjudged, "exact_topics": exact,
        "topic_recall": exact / len(pairs), "mean_best_token_f1": similarity / len(pairs),
        "joint": classify(pairs), "outcomes": issues,
        "article_diagnostic": {"topics": equivalents, "recall": equivalents / len(pairs),
                               "joint": classify(relaxed)},
    }
    return result, texts


def supplied(sample, rows):
    stats, pairs, labels = statistics(), [], Counter()
    requests = ((source, target, gold) for source, case in zip(inputs(sample), sample)
                for target, gold in case["pairs"])
    for (source, target, gold), row in zip(requests, rows, strict=True):
        targets, answers, _ = inspect_record(source, row, stats)
        if targets - {base.norm(target)}:
            raise ValueError("Supplied-target prediction has changed the target")
        pairs.append((gold, answers.get(base.norm(target), base.MISSING)))
        labels.update(s["label"] for s in row["stances"])
    return {**stats, **classify(pairs), "returned_labels": labels}, pairs


def intervals(clusters):
    """Paired percentile intervals. The sampling unit is an entire collection keyword."""
    rng = random.Random(650)
    samples = {"joint_gain": [], "model_correct_coverage": [], "model_conditional_accuracy": []}
    for _ in range(2000):
        rows = rng.choices(clusters, k=len(clusters))
        n, old, new, answered = map(sum, zip(*rows))
        samples["joint_gain"].append((new - old) / n)
        samples["model_correct_coverage"].append(new / n)
        if answered:
            samples["model_conditional_accuracy"].append(new / answered)
    def bounds(values):
        values.sort()
        return [values[int(q*len(values))-1] for q in (.025, .975)] if values else None
    return {k: bounds(v) for k, v in samples.items()}


def score(sample, predictions):
    results, by_text = {}, {}
    for key in PROFILES:
        results[key], by_text[key] = discovery(sample, predictions[key])
    results["supplied"], given = supplied(sample, predictions["supplied"])
    clusters = defaultdict(lambda: [0, 0, 0, 0])
    groups, transitions = defaultdict(Counter), Counter()
    start = 0
    for case, old, new in zip(sample, *by_text.values(), strict=True):
        domain = groups[case["domain"]]
        domain["texts"] += 1
        n = len(new)
        pre, post, known = [classify(xs) for xs in (old, new, given[start:start+n])]
        start += n
        cluster = clusters[case["keyword"]]
        for i, count in enumerate([n, pre["correct"], post["correct"], post["answered"]]):
            cluster[i] += count
        domain["pairs"] += n
        for name, part in zip((*PROFILES, "supplied"), (pre, post, known)):
            domain[name + "_answered"] += part["answered"]
            domain[name + "_correct"] += part["correct"]
        for (gold, a), (_, b) in zip(old, new, strict=True):
            if a == b:
                transitions["both" if gold == a else "neither"] += 1
            elif gold in (a, b):
                transitions["grammar_only" if gold == a else "model_only"] += 1
            else:
                transitions["neither"] += 1
    old, new = (results[key]["joint"] for key in PROFILES)
    gain = new["correct_coverage"] - old["correct_coverage"]
    results.update({
        "by_domain": groups, "correct_on_same_pairs": transitions,
        "joint_gain": gain, "keyword_bootstrap_95": intervals(list(clusters.values())),
        "practical_target_met": (new["n"] >= GOAL and new["correct_coverage"] >= .20 and
                                 (new["conditional_accuracy"] or 0) >= .80 and gain > 0),
        "requires_independent_review": {"wrong_sense": None, "wrong_speaker": None,
                                        "unsupported_inference": None, "extra_target_precision": None},
    })
    return results


def save_once(path, data):
    if path.exists():
        if json.loads(path.read_bytes()) != data:
            raise ValueError(f"Refusing to replace {path.name}. Choose a new study directory.")
        return
    encoded = json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(encoded)


def source_hashes():
    paths = [Path(__file__).resolve(), Path(base.__file__), Path(ez.__file__),
             *ez.LOCAL_POSTS, base.CHALLENGE, DEVELOPMENT, DIAGNOSTIC]
    paths.extend(ROOT / "influence_observatory" / f"{name}.py" for name in
                 ("narrative", "open_analysis", "open_english", "model_grounding", "local_model",
                  "model_worker", "ingest"))
    return {str(p.relative_to(ROOT)): file_hash(p) for p in paths}


def infer(sample, session):
    """Both discovery batches finish before the first supplied target is passed."""
    posts = inputs(sample)
    prediction, runs = {}, {}
    for key in PROFILES:
        start = time.monotonic()
        options = {"model_session": session} if key == "open-model" else {}
        run = analyze_narratives(posts, stable_hash(posts), profile=key, **options)
        if run["scope"]["truncated"]:
            raise ValueError("Evaluation requires all input rows")
        prediction[key] = run["records"]
        runs[key] = {k: run[k] for k in ("backend", "schema_version", "config", "run_id")}
        runs[key]["seconds"] = round(time.monotonic() - start, 6)
        print(f"{key} discovery finished on {len(posts)} inputs.", flush=True)
    start = time.monotonic()
    supplied_rows = []
    for source, case in zip(posts, sample, strict=True):
        for target, _ in case["pairs"]:
            supplied_rows.append(session.classify(source, target))
            if len(supplied_rows) % 50 == 0:
                print(f"Processed {len(supplied_rows)} supplied targets.", flush=True)
    prediction["supplied"] = supplied_rows
    runs["supplied"] = {"seconds": round(time.monotonic() - start, 6)}
    return {"measurements": runs, "model_usage": session.stats(), "rows": prediction}


def run_model(directory, sample, model, manifest):
    if not model.is_file() or file_hash(model) != MODEL_SHA256:
        raise ValueError("Model missing or unexpected digest. Use the exact GGUF in MODEL_PROTOCOL.md.")
    try:
        runtime = metadata.version("llama-cpp-python")
    except metadata.PackageNotFoundError:
        runtime = None
    if runtime != RUNTIME:
        raise ValueError(f"This study requires llama-cpp-python {RUNTIME}. No calls were made.")
    from influence_observatory.local_model import ModelSession
    session = ModelSession(model, checkpoint=directory / "checkpoint.jsonl", replay=False, **BUDGET)
    try:
        if (session.identity["digest"] != MODEL_SHA256 or
                session.identity["prompt_sha256"] != PROMPT_SHA256 or
                session.identity["runtime"] != f"llama-cpp-python {RUNTIME}"):
            raise ValueError("Model session does not match the study protocol")
        # Freeze configuration before either extractor runs. Refuse partial runs
        # under a different prompt, source, runtime, protocol or model.
        lock = {**manifest, "model": session.identity, "budget": BUDGET,
                "environment": {"python": platform.python_version(), "platform": platform.platform()}}
        save_once(directory / "run.json", lock)
        result = infer(sample, session)
        result["run_sha256"] = stable_hash(lock)
        save_once(directory / "predictions.json", result)
    finally:
        session.close()


def study(directory, model):
    sample = json.loads((directory / "inputs.json").read_bytes())
    summary = json.loads((directory / "sample.json").read_bytes())
    if (stable_hash(sample) != SAMPLE_SHA256 or summary["sample_sha256"] != SAMPLE_SHA256
            or stable_hash(inputs(sample)) != summary["discovery_input_sha256"]):
        raise ValueError("Unexpected evaluation inputs")
    manifest = {"sample": summary, "protocol_sha256": {"MODEL_PROTOCOL.md": file_hash(ROOT / "MODEL_PROTOCOL.md")},
                "source_sha256": source_hashes()}
    if model is not None:
        if (directory / "predictions.json").exists():
            raise ValueError("Study has finished. Use --score to verify it or choose a fresh output directory.")
        run_model(directory, sample, model, manifest)
    lock = json.loads((directory / "run.json").read_bytes())
    raw = json.loads((directory / "predictions.json").read_bytes())
    if any(lock[key] != value for key, value in manifest.items()) or raw["run_sha256"] != stable_hash(lock):
        raise ValueError("Source files, protocol or run manifest differ from the saved study")
    result = {**lock, "predictions_sha256": stable_hash(raw), "measurements": raw["measurements"],
              "model_usage": raw["model_usage"], "results": score(sample, raw["rows"])}
    save_once(directory / "model_evaluation.json", result)
    print("Verified aggregate results from saved predictions." if model is None else "Saved model_evaluation.json.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--prepare", action="store_true", help="Select sources without running a model")
    mode.add_argument("--run", action="store_true", help="Run or resume a bounded study on the local machine")
    mode.add_argument("--score", action="store_true", help="Recompute results offline from private predictions")
    parser.add_argument("--archive", type=Path, help="Unmodified EZ-STANCE ZIP")
    parser.add_argument("--ibm", type=Path, help="Pinned IBM test CSV for overlap screening")
    parser.add_argument("--vast", type=Path, help="Pinned VAST test CSV for overlap screening")
    parser.add_argument("--model", type=Path, help="Local model file for --run only")
    parser.add_argument("--output", type=Path, required=True, help="Private study directory with restricted text")
    args = parser.parse_args()
    files = (args.archive, args.ibm, args.vast)
    if bool(args.model) != args.run or (args.score and any(files)):
        parser.error("Only --run requires and accepts --model. --score takes only --output.")
    directory = args.output
    if args.prepare or any(files):
        if not all(files):
            parser.error("Supply --archive, --ibm and --vast together")
        sample, manifest = prepare(*files)
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        save_once(directory / "inputs.json", sample)
        save_once(directory / "sample.json", manifest)
        print(f"Selected {manifest['eligible']} pairs on {len(sample)} texts across "
              f"{len(manifest['texts_by_domain'])} domains.", flush=True)
    if not args.prepare:
        study(directory, args.model)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as exc:
        raise SystemExit(str(exc)) from exc
