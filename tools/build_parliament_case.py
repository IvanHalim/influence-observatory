"""Build the three-desk Parliament case from its frozen public records, offline."""
import argparse
import base64
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from influence_observatory.content import relationship_pairs
from influence_observatory.ingest import file_hash, import_dataset
from influence_observatory.observations import import_observations
from influence_observatory.report import build_import_payload, save_report
from influence_observatory.semantic import unit_vector


class FrozenParliamentEncoder:
    """Replay the pinned model's output only for this snapshot's exact normalized inputs."""

    def __init__(self, path, post_file_hash):
        raw = path.read_bytes()
        snapshot = json.loads(raw)
        if (snapshot["schema_version"] != "parliament-embeddings/1" or snapshot["dimensions"] != 384
                or snapshot["encoding"] != "base64-float32-le"
                or snapshot["source_sha256"] != post_file_hash
                or snapshot["model"] != "sentence-transformers/all-MiniLM-L6-v2"
                or snapshot["revision"] != "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"):
            raise ValueError("Unexpected Parliament embedding model or format")
        self.vectors = {key: unit_vector(struct.unpack("<384f", base64.b64decode(value, validate=True)))
                        for key, value in snapshot["vectors"].items()}
        self.info = {key: snapshot[key] for key in ("model", "revision", "runtime", "dimensions",
                                                    "model_card", "model_license", "max_tokens", "pooling")}
        self.info.update(fingerprint=hashlib.sha256(raw).hexdigest(),
                         score="100 × cosine similarity, clipped to the range 0–100",
                         execution="Stored local CPU model output, keyed by SHA-256 of normalized post text")

    def encode(self, texts):
        keys = [hashlib.sha256(text.encode()).hexdigest() for text in texts]
        if set(keys) != self.vectors.keys():
            raise ValueError("The frozen embeddings do not match the normalized texts in this case")
        return [self.vectors[key] for key in keys]

    def metadata(self):
        return self.info


def build():
    data = ROOT / "data" / "parliament_bluesky"
    source = json.loads((data / "source.json").read_text(encoding="utf-8"))
    for name in ("posts.jsonl", "observations.jsonl", "provenance.json"):
        if file_hash(data / name) != source["files"][name]["sha256"]:
            raise ValueError(f"{name} differs from the frozen source manifest")
    source["collection_receipts"] = json.loads((data / "provenance.json").read_text(encoding="utf-8"))
    imported = import_dataset([data / "posts.jsonl"], namespace="bluesky", account_mode=True,
                              source_card=source)
    observations = import_observations([data / "observations.jsonl"], namespace="bluesky")
    payload = build_import_payload(imported, "UK Parliament across Bluesky and Mastodon",
                                   narrative_profile="parliament-business", include_accounts=True,
                                   observations=observations, minimum_similarity=30,
                                   max_window_seconds=7 * 86400, repeats=19,
                                   encoder=FrozenParliamentEncoder(data / "embeddings.json", source["files"]["posts.jsonl"]["sha256"]))
    # A graded method keeps near matches visible when readers exclude perfect scores.
    payload["defaults"].update(similarity=45, maximum_similarity=100, include_maximum=False, min_events=1)
    records = payload["accounts"]["records"]
    selected = relationship_pairs(payload["analyses"]["jaccard"]["evidence"], min_events=1,
                                  min_similarity=45, window_seconds=7 * 86400, include_maximum=False)
    library_keys = {p["account_id"] for p in records if "commonslibrary" in p["source_account_id"].lower()}
    mirror = next(pair for pair in selected if {pair["a"], pair["b"]} == library_keys)
    chambers = [next(p["account_key"] for p in records if p["source_account_id"] == handle)
                for handle in ("houseofcommons.parliament.uk", "houseoflords.parliament.uk")]
    parliament = next(p["account_key"] for p in records if p["source_account_id"] == "ukparliament.parliament.uk")
    briefing = next(p["post_id"] for p in records if p["platform_namespace"] == "bluesky"
                    and p["url"] == "https://commonslibrary.parliament.uk/research-briefings/cbp-12329/")
    agendas = next(group for group in payload["narrative"]["groups"]
                   if group["target"] == "Courts and Tribunals Bill" and "briefing" not in group["label"].lower())
    scrutiny = next(group for group in payload["narrative"]["groups"] if group["kind"] == "candidate_narrative")
    early_years = next(row for row in payload["narrative"]["records"] if "Early years provision" in row["topics"])
    counts = Counter(o["kind"] for o in observations["records"] if o["eligible"])
    payload["case_study"] = {
        "id": "uk-parliament", "chambers": chambers, "parliament": parliament, "agenda_group": agendas["id"],
        "scrutiny_group": scrutiny["id"], "early_years_post": early_years["post_id"],
        "mirror_pair": [mirror["a"], mirror["b"]], "briefing_post": briefing,
        "posts": len(records), "accounts": len({p["account_key"] for p in records}),
        "follows": counts["follow"], "mirror_matches": mirror["matching_events"],
        "recurring_groups": len(payload["narrative"]["groups"]), "observations": sum(counts.values()),
    }
    return payload


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "reports/UK_Parliament_Observatory.html")
    parser.add_argument("--json", type=Path, help="Also save the complete analysis as JSON")
    args = parser.parse_args()
    payload = build()
    save_report(payload, args.out)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(payload, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Saved {args.out} · {payload['case_study']['posts']} posts · "
          f"{payload['case_study']['observations']} eligible observations")


if __name__ == "__main__":
    main()
