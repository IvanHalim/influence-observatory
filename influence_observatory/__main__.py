"""Run: python -m influence_observatory --demo --out outputs/report.html"""

import argparse
import json
from pathlib import Path

from .core import load_posts, save_posts
from .demo import make_demo
from .report import build_payload, save_report


def main():
    parser = argparse.ArgumentParser(description="Build an offline coordinated-sharing explorer.")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--demo", action="store_true", help="Use fictional, labeled sample posts")
    source.add_argument("--csv", type=Path, help="Load your own UTF-8 CSV")
    parser.add_argument("--out", type=Path, default=Path("outputs/Influence_Observatory.html"))
    parser.add_argument("--seed", type=int, default=17, help="Synthetic dataset seed")
    parser.add_argument("--permutations", type=int, default=31, help="Reference randomization repetitions")
    parser.add_argument("--title", help="A display title for the dataset")
    args = parser.parse_args()
    if not 1 <= args.permutations <= 200:
        parser.error("--permutations must be between 1 and 200")
    try:
        if args.demo:
            posts, truth = make_demo(args.seed)
            title = args.title or "Harborbridge · synthetic sharing study"
        else:
            posts, quality = load_posts(args.csv)
            truth = None
            title = args.title or args.csv.stem
            print(json.dumps(quality))
        payload = build_payload(posts, title, truth, args.permutations)
        save_report(payload, args.out)
        args.out.with_suffix(".json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        if args.demo:
            save_posts(posts, args.out.parent / "demo_posts.csv")
            (args.out.parent / "demo_truth.json").write_text(json.dumps(truth, indent=2) + "\n")
        print(f"Saved {args.out.resolve()}")
        print(f"{len(posts)} posts; {payload['reference']['observed_edges']} pairs at 60 seconds / 3 shared links.")
    except (ValueError, OSError) as exc:
        parser.exit(2, f"Could not create analysis: {exc}\n")


if __name__ == "__main__":
    main()
