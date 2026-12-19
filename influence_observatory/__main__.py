"""Offline analysis, auditable real-data ingestion and review reports."""
import argparse
from contextlib import nullcontext
import json
from pathlib import Path

from .core import load_posts, save_posts
from .demo import make_demo, make_content_demo
from .report import build_payload, build_import_payload, save_report
from .semantic import SentenceEncoder, SemanticUnavailable
from .ingest import import_dataset, save_import, PRESETS


def main():
    parser = argparse.ArgumentParser(description="Build an offline evidence and review explorer.")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--demo", action="store_true", help="Fictional labeled content examples")
    source.add_argument("--legacy-demo", action="store_true")
    source.add_argument("--csv", type=Path, help="Original strict five-column CSV contract")
    source.add_argument("--input", type=Path, nargs="+", help="Auditable CSV/JSONL import, including incomplete records")
    parser.add_argument("--preset", choices=list(PRESETS), default="canonical")
    parser.add_argument("--format", choices=["auto", "csv", "jsonl"], default="auto")
    parser.add_argument("--mapping", type=Path, help="JSON object mapping canonical fields to source columns")
    parser.add_argument("--namespace", default="import", help="Dataset/platform namespace for source IDs")
    parser.add_argument("--timestamp-format", help="iso, epoch-s, epoch-ms, or explicit strptime format")
    parser.add_argument("--assume-timezone", help="Explicit IANA timezone for naive dates; never guessed")
    parser.add_argument("--start", help="Inclusive publication time with UTC offset")
    parser.add_argument("--end", help="Inclusive publication time with UTC offset")
    parser.add_argument("--language", action="append", default=[], help="Exact source language value; repeatable")
    parser.add_argument("--max-records", type=int, default=10000)
    parser.add_argument("--max-scan-rows", type=int, default=1000000)
    parser.add_argument("--source-card", type=Path, help="Dataset provenance/attribution JSON")
    parser.add_argument("--validate-only", action="store_true", help="Save import bundle and quality report without comparisons")
    parser.add_argument("--out", type=Path, default=Path("outputs/Influence_Observatory.html"))
    parser.add_argument("--seed", type=int, default=17)
    parser.add_argument("--accounts", action="store_true", help="Include an offline period-scoped account workspace")
    parser.add_argument("--account-query", type=Path, help="Compute account-view JSON using a local query file and Node.js 18+")
    parser.add_argument("--observations", nargs="+", type=Path, help="Optional typed CSV/JSONL interaction, metric or relationship observations")
    parser.add_argument("--no-contradictions", action="store_true", help="Disable experimental within-account comparison")
    parser.add_argument("--skip-narrative", action="store_true", help="Build an import report with only the original review and relationship views")
    parser.add_argument("--narrative-profile", choices=["civic", "open-en", "open-model", "parliament-business"],
                        help="Use civic proposals (default), open English rules, opt-in local model or UK parliamentary business")
    parser.add_argument("--gguf", type=Path, help="Local pinned Qwen3 weights for open-model. Never downloaded automatically.")
    parser.add_argument("--model-checkpoint", type=Path, help="Private resumable model journal for this input")
    parser.add_argument("--model-replay", action="store_true", help="Read only recorded responses, without loading weights")
    parser.add_argument("--review-weights", type=Path, help="JSON object of ambiguity, attribution and coverage weights for the post queue")
    parser.add_argument("--permutations", type=int, default=31)
    parser.add_argument("--title")
    parser.add_argument("--min-similarity", type=float, help="Export floor: default 70 for --input, 30 otherwise")
    parser.add_argument("--max-window-days", type=float, help="Maximum comparison gap: default 1 for --input, 90 otherwise")
    parser.add_argument("--methods", nargs="+", choices=["url", "text", "exact", "normalized", "jaccard", "tfidf", "semantic"])
    parser.add_argument("--comparison-limit", type=int, default=2000000, help="Per collector candidate guard; never silently truncates")
    reference = parser.add_mutually_exclusive_group()
    reference.add_argument("--references", action="store_true", help="Run fixed randomization references on real imports")
    reference.add_argument("--skip-references", action="store_true", help="Skip reference experiments, explicitly labeled in report")
    parser.add_argument("--semantic-model")
    parser.add_argument("--model-revision")
    parser.add_argument("--allow-model-download", action="store_true")
    parser.add_argument("--embedding-cache", type=Path, default=Path(".cache/observatory/embeddings.sqlite3"))
    args = parser.parse_args()
    if not 1 <= args.permutations <= 200:
        parser.error("--permutations must be between 1 and 200")
    if args.validate_only and not args.input:
        parser.error("--validate-only requires --input")
    if args.narrative_profile == "open-model":
        if args.model_replay and (args.gguf or not args.model_checkpoint):
            parser.error("Replay requires --model-checkpoint and no --gguf")
        if not args.model_replay and not args.gguf:
            parser.error("Live open-model requires an explicit --gguf path")
    elif args.gguf or args.model_replay or args.model_checkpoint:
        parser.error("Model arguments require --narrative-profile open-model")
    if (args.review_weights or args.skip_narrative or args.narrative_profile) and not args.input:
        parser.error("Narrative review options require --input")
    if args.narrative_profile and (args.skip_narrative or args.validate_only):
        parser.error("--narrative-profile requires narrative analysis")
    if args.review_weights and (args.skip_narrative or args.validate_only):
        parser.error("--review-weights requires narrative analysis")
    if args.accounts and not args.input or (args.observations or args.no_contradictions or args.account_query) and not args.accounts:
        parser.error("Use --input with --accounts for account workspace options")
    if args.account_query and args.validate_only:
        parser.error("--account-query requires an analyzed report")
    try:
        optional = None
        if args.accounts:
            from .observations import import_observations
            optional = import_observations(args.observations or (), namespace=args.namespace)
        result = None
        if args.input:
            result = import_dataset(args.input, preset=args.preset,
                mapping=json.loads(args.mapping.read_text(encoding="utf-8")) if args.mapping else None,
                file_format=args.format, namespace=args.namespace, timestamp_format=args.timestamp_format,
                assume_timezone=args.assume_timezone, start=args.start, end=args.end, languages=args.language,
                max_records=args.max_records, max_scan_rows=args.max_scan_rows,
                source_card=json.loads(args.source_card.read_text(encoding="utf-8")) if args.source_card else None, account_mode=args.accounts)
            directory = save_import(result, args.out.parent / (args.out.stem + "_data"))
            print(json.dumps(result.manifest["counts"]))
            print(f"Import records, issues and provenance: {directory.resolve()}")
            if optional is not None:
                (directory / "observations.json").write_text(json.dumps(optional, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            if args.validate_only:
                return
            posts, truth, title = result.posts, None, args.title or "Imported study · " + args.input[0].stem
        elif args.demo or args.legacy_demo:
            posts, truth = (make_demo if args.legacy_demo else make_content_demo)(args.seed)
            title = args.title or "Harborbridge · fictional content and temporal study"
        else:
            posts, quality = load_posts(args.csv)
            truth = None
            title = args.title or args.csv.stem
            print(json.dumps(quality))
        encoder = SentenceEncoder(args.semantic_model, args.embedding_cache, args.model_revision,
                                  args.allow_model_download) if args.semantic_model else None
        floor = args.min_similarity if args.min_similarity is not None else (70 if args.input else 30)
        days = args.max_window_days if args.max_window_days is not None else (1 if args.input else 90)
        options = dict(repeats=args.permutations, minimum_similarity=floor, max_window_seconds=days*86400,
                       comparison_limit=args.comparison_limit, encoder=encoder, methods=args.methods,
                       run_references=not args.skip_references and (not args.input or args.references))
        if result is not None:
            weights = json.loads(args.review_weights.read_text(encoding="utf-8")) if args.review_weights else None
            if args.review_weights and not isinstance(weights, dict):
                raise ValueError("--review-weights must contain a JSON object")
            session = nullcontext()
            if args.narrative_profile == "open-model":
                from .local_model import ModelSession
                budget = {}
                if args.model_replay:
                    # A read-only journal can originate in a smaller pilot. The
                    # session checks the header and hard caps before replay.
                    with args.model_checkpoint.open(encoding="utf-8") as stream:
                        header = json.loads(stream.readline())
                    if not isinstance(header, dict):
                        raise ValueError("Invalid model checkpoint header")
                    budget = {k: header.get(k) for k in ("max_calls", "wall_seconds")}
                session = ModelSession(args.gguf, checkpoint=args.model_checkpoint, replay=args.model_replay, **budget)
            with session as model:
                payload = build_import_payload(result, title, include_narrative=not args.skip_narrative,
                                               review_weights=weights, review_seed=args.seed, include_accounts=args.accounts,
                                               narrative_profile=args.narrative_profile or "civic", model_session=model,
                                               observations=optional, experimental=not args.no_contradictions, **options)
                if model:
                    print("Model results", payload["narrative"]["scope"]["status_counts"])
        else:
            payload = build_payload(posts, title, truth, **options)
        if args.account_query:
            from .accounts import analyze_account_view
            view = analyze_account_view(payload["accounts"], json.loads(args.account_query.read_text(encoding="utf-8")))
            args.out.with_suffix(".account.json").write_text(json.dumps(view, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        save_report(payload, args.out)
        args.out.with_suffix(".json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        if args.demo or args.legacy_demo:
            save_posts(posts, args.out.parent / "demo_posts.csv")
            (args.out.parent / "demo_truth.json").write_text(json.dumps(truth, indent=2) + "\n", encoding="utf-8")
        print(f"Saved {args.out.resolve()}")
        print(f"{len(posts)} analysis-eligible posts. Similarity is not coordination certainty.")
    except (ValueError, OSError, SemanticUnavailable) as exc:
        parser.exit(2, f"Could not create analysis: {exc}\n")


if __name__ == "__main__":
    main()
