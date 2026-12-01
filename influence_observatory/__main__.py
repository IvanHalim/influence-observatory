"""Run: python -m influence_observatory --demo --out outputs/report.html"""

import argparse
import json
from pathlib import Path

from .core import load_posts, save_posts
from .demo import make_demo, make_content_demo
from .report import build_payload, save_report
from .semantic import SentenceEncoder, SemanticUnavailable


def main():
    parser = argparse.ArgumentParser(description="Build an offline coordinated-sharing explorer.")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--demo", action="store_true", help="Use fictional, labeled sample posts")
    source.add_argument("--legacy-demo", action="store_true", help="Use the preserved v0.1 link-sharing fixture")
    source.add_argument("--csv", type=Path, help="Load your own UTF-8 CSV")
    parser.add_argument("--out", type=Path, default=Path("outputs/Influence_Observatory.html"))
    parser.add_argument("--seed", type=int, default=17, help="Synthetic dataset seed")
    parser.add_argument("--permutations", type=int, default=31, help="Reference randomization repetitions")
    parser.add_argument("--title", help="A display title for the dataset")
    parser.add_argument("--min-similarity", type=float, default=30, help="Export floor, 0–100; default 30, use 0 for the full scale")
    parser.add_argument("--max-window-days", type=float, default=90, help="Export maximum gap in days; custom values allowed, capped by dataset span")
    parser.add_argument("--comparison-limit", type=int, default=2000000, help="Explicit per-method candidate guard")
    parser.add_argument("--semantic-model", help="Local sentence-transformers model directory or pinned Hub ID")
    parser.add_argument("--model-revision", help="Immutable 40-character model commit SHA for a Hub ID")
    parser.add_argument("--allow-model-download", action="store_true", help="Explicitly allow an initial pinned model download")
    parser.add_argument("--embedding-cache", type=Path, default=Path(".cache/observatory/embeddings.sqlite3"))
    args = parser.parse_args()
    if not 1 <= args.permutations <= 200:
        parser.error("--permutations must be between 1 and 200")
    try:
        if args.demo or args.legacy_demo:
            posts, truth = (make_demo if args.legacy_demo else make_content_demo)(args.seed)
            title = args.title or "Harborbridge · fictional content and temporal study"
        else:
            posts, quality = load_posts(args.csv)
            truth = None
            title = args.title or args.csv.stem
            print(json.dumps(quality))
        encoder = SentenceEncoder(args.semantic_model, args.embedding_cache, args.model_revision,
                                  args.allow_model_download) if args.semantic_model else None
        payload = build_payload(posts, title, truth, args.permutations,
                                minimum_similarity=args.min_similarity,
                                max_window_seconds=args.max_window_days*86400,
                                comparison_limit=args.comparison_limit, encoder=encoder)
        save_report(payload, args.out)
        args.out.with_suffix(".json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        if args.demo or args.legacy_demo:
            save_posts(posts, args.out.parent / "demo_posts.csv")
            (args.out.parent / "demo_truth.json").write_text(json.dumps(truth, indent=2) + "\n")
        print(f"Saved {args.out.resolve()}")
        print(f"{len(posts)} posts; {payload['reference']['observed_edges']} pairs at 60 seconds / 3 shared links.")
    except (ValueError, OSError, SemanticUnavailable) as exc:
        parser.exit(2, f"Could not create analysis: {exc}\n")


if __name__ == "__main__":
    main()
