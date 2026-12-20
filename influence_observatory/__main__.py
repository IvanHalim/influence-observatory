"""Offline analysis, auditable real-data ingestion and review reports."""
import argparse
from contextlib import nullcontext
import json
from pathlib import Path
import sys

from .core import load_posts, save_posts
from .demo import make_demo, make_content_demo
from .report import build_payload, build_import_payload, save_report
from .semantic import SentenceEncoder, SemanticUnavailable
from .ingest import import_dataset, save_import, PRESETS


def _import_guidance(result):
    if not result.records:
        print("No records retained. Check the file format, filters and --mapping for text or url. "
              "See import.json for rejected rows.", file=sys.stderr)
    elif not result.manifest["counts"]["analysis_eligible"]:
        print("Review only. Check account_id, timestamp, UTC offsets and conflicts in import.json "
              "before comparing posts.", file=sys.stderr)


def _model_guidance(run):
    errors = run["inference"]["errors"]
    print("Model results", run["scope"]["status_counts"])
    if errors.get("missing_dependency"):
        print("Model unavailable for some or all records. Check the [model] extra, the pinned "
              "llama-cpp-python build and --gguf file digest. Use a new --model-checkpoint "
              "to retry recorded failures. See docs/SETUP.md.", file=sys.stderr)
    if errors.get("replay_missing"):
        print("Missing replay entries. Check the input, namespace, settings and --model-checkpoint. "
              "No new predictions were made.", file=sys.stderr)


def main():
    if sys.argv[1:2] == ["analyze"]:
        from .local_app import main as analyze
        return analyze(sys.argv[2:])
    parser = argparse.ArgumentParser(description='For a quick CSV overview, run influence-observatory analyze "my_posts.csv". '
                                                 'Advanced offline report options follow.')
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--demo", action="store_true", help="Fictional labeled content examples")
    source.add_argument("--legacy-demo", action="store_true")
    source.add_argument("--csv", type=Path, help="Original strict five-column CSV contract")
    source.add_argument("--input", type=Path, nargs="+", help="Auditable CSV/JSONL import, including incomplete records")
    source.add_argument("--bundle", type=Path, help="Local dataset or Social Confluence export manifest. Includes community and account views")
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
    parser.add_argument("--communities", action="store_true", help="Add community snapshots, claim comparison and a fixed reference to --input")
    parser.add_argument("--snapshot-days", type=int, default=7)
    parser.add_argument("--community-method", default="normalized", choices=["normalized", "url", "text", "exact", "jaccard", "tfidf"])
    parser.add_argument("--community-gap", type=int, default=3600, help="Maximum match gap in seconds")
    parser.add_argument("--community-min-events", type=int, default=2, help="Distinct matches per edge")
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
    importing = bool(args.input or args.bundle)
    if args.bundle and (args.mapping or args.preset != "canonical" or args.namespace != "import" or
                        args.timestamp_format or args.assume_timezone or args.format != "auto" or
                        args.observations or args.source_card):
        parser.error("--bundle obtains field mappings, namespaces, observations and provenance from the manifest")
    args.communities = bool(args.communities or args.bundle)
    args.accounts = args.accounts or args.communities
    if args.validate_only and not importing:
        parser.error("--validate-only requires --input or --bundle")
    if args.communities and not args.validate_only:
        if not 1 <= args.snapshot_days <= 3660 or args.community_min_events < 1 or args.community_gap < 0:
            parser.error("Use 1–3660 days, positive distinct events and a nonnegative gap")
        if args.methods and args.community_method not in args.methods:
            parser.error("Include the --community-method in --methods")
        if args.community_gap > (args.max_window_days if args.max_window_days is not None else 1) * 86400:
            parser.error("--community-gap exceeds --max-window-days")
        if not args.skip_references and args.permutations > 99:
            parser.error("Community references support up to 99 permutations")
    if args.narrative_profile == "open-model":
        if args.model_replay and (args.gguf or not args.model_checkpoint):
            parser.error("Replay requires --model-checkpoint and no --gguf")
        if not args.model_replay and not args.gguf:
            parser.error("Live open-model requires an explicit --gguf path")
    elif args.gguf or args.model_replay or args.model_checkpoint:
        parser.error("Model arguments require --narrative-profile open-model")
    if (args.review_weights or args.skip_narrative or args.narrative_profile) and not importing:
        parser.error("Narrative review options require --input")
    if args.narrative_profile and (args.skip_narrative or args.validate_only):
        parser.error("--narrative-profile requires narrative analysis")
    if args.review_weights and (args.skip_narrative or args.validate_only):
        parser.error("--review-weights requires narrative analysis")
    if args.accounts and not importing or (args.observations or args.no_contradictions or args.account_query) and not args.accounts:
        parser.error("Use --input with --accounts for account workspace options")
    if args.account_query and args.validate_only:
        parser.error("--account-query requires an analyzed report")
    if args.methods and "semantic" in args.methods and not args.semantic_model and not args.validate_only:
        parser.error("The semantic method requires --semantic-model and the [semantic] extra")
    try:
        optional = None
        if args.accounts and not args.bundle:
            from .observations import import_observations
            optional = import_observations(args.observations or (), namespace=args.namespace)
        result = None
        if args.bundle:
            from .bundle import load_bundle
            result, optional = load_bundle(args.bundle, start=args.start, end=args.end, languages=args.language,
                                           max_records=args.max_records, max_scan_rows=args.max_scan_rows)
        elif args.input:
            result = import_dataset(args.input, preset=args.preset,
                mapping=json.loads(args.mapping.read_text(encoding="utf-8")) if args.mapping else None,
                file_format=args.format, namespace=args.namespace, timestamp_format=args.timestamp_format,
                assume_timezone=args.assume_timezone, start=args.start, end=args.end, languages=args.language,
                max_records=args.max_records, max_scan_rows=args.max_scan_rows,
                source_card=json.loads(args.source_card.read_text(encoding="utf-8")) if args.source_card else None, account_mode=args.accounts)
        if importing:
            directory = save_import(result, args.out.parent / (args.out.stem + "_data"))
            print(json.dumps(result.manifest["counts"]))
            print(f"Import records, issues and provenance: {directory.resolve()}")
            _import_guidance(result)
            if optional is not None:
                (directory / "observations.json").write_text(json.dumps(optional, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            if args.communities:
                from .bundle import capabilities
                evidence = capabilities(result, optional)
                (directory / "capabilities.json").write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                print("Study capabilities", directory / "capabilities.json")
            if args.validate_only:
                return
            posts, truth, title = result.posts, None, args.title or "Imported study · " + (args.bundle or args.input[0]).stem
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
        floor = args.min_similarity if args.min_similarity is not None else (70 if importing else 30)
        days = args.max_window_days if args.max_window_days is not None else (1 if importing else 90)
        options = dict(repeats=args.permutations, minimum_similarity=floor, max_window_seconds=days*86400,
                       comparison_limit=args.comparison_limit, encoder=encoder, methods=args.methods,
                       run_references=not args.skip_references and (not importing or args.references))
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
                    _model_guidance(payload["narrative"])
            if args.communities:
                from .report import attach_community
                attach_community(payload, result, evidence, days=args.snapshot_days, method=args.community_method,
                                 minimum=args.community_min_events, gap=args.community_gap, score=floor,
                                 repeats=0 if args.skip_references else args.permutations, seed=args.seed,
                                 comparison_limit=args.comparison_limit)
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
        print(f"{len(posts)} analysis-eligible posts. Similarity alone cannot establish coordination.")
    except (ValueError, OSError, SemanticUnavailable) as exc:
        parser.exit(2, f"Could not create analysis: {exc}\n")


if __name__ == "__main__":
    main()
