"""Build the model review workspace. Default to the recorded fictional pilot."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from influence_observatory.ingest import import_dataset
from influence_observatory.local_model import ModelSession
from influence_observatory.report import build_import_payload, save_report

CASE = ROOT / "data/model_case"
REPLAY = CASE / "recorded.jsonl"


def build(model=None, checkpoint=REPLAY):
    if model is not None and checkpoint.resolve() == REPLAY.resolve():
        raise ValueError("Use a separate --checkpoint for fresh inference")
    data = import_dataset([CASE / "posts.jsonl"], namespace="pilot", account_mode=True)
    with ModelSession(model, checkpoint=checkpoint, replay=model is None, max_calls=16, wall_seconds=720) as session:
        payload = build_import_payload(data, "English stance lab · fictional development posts",
                                       narrative_profile="open-model", model_session=session,
                                       include_accounts=True, methods=["normalized", "jaccard", "tfidf"],
                                       minimum_similarity=0.0, run_references=False)
    run = payload["narrative"]
    if run["inference"]["errors"].get("replay_missing"):
        raise ValueError("Recorded pilot does not match the imported data and model revision")
    return payload


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "outputs/Model_Narrative_Observatory.html")
    parser.add_argument("--model", type=Path, help="Opt in to fresh inference with this local GGUF")
    parser.add_argument("--checkpoint", type=Path, default=REPLAY)
    args = parser.parse_args()
    payload = build(args.model, args.checkpoint)
    print(save_report(payload, args.out), payload["narrative"]["inference"])
    for row in payload["narrative"]["records"]:
        print(row["post_id"], row["analysis_status"], row["inference"]["error"],
              [(s["target"], s["label"], s["speaker"], s["basis"]) for s in row["stances"]])
