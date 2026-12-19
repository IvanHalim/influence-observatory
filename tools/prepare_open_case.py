"""Recreate the offline English sample from three supplied Hansard API responses."""
import argparse
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
FILES = {
    "4a05fe7e-8dad-4d80-be56-e312539ceeec": "484e9e8183ea4adf5a854893812c307d66dde53342344dee967610d88ad79e1f",
    "72CBA6C1-26BC-4EC2-956F-05EC512C11A7": "148dae81fc48a23cc628f3dce35864238c3b946bdf820919b138746b8744240b",
    "D04D1360-E0F8-4D80-B4B4-E9EF69FA9B39": "9f5c32b1099ccacb6f84ef20236d91dfeb5a0703566d5152f555b640ccb07b20",
}
POSITION = re.compile(r"\bI (?:do not |strongly )?(?:support|oppose)\b", re.I)
CLAUSE = re.compile(POSITION.pattern + r" (?:\w+ ){0,2}new clause (\d+)\b", re.I)
DESCRIPTION = re.compile(r"(?:^|[.!?]\s+)new clause (\d+) would\b", re.I)


def select(data):
    if data["ChildDebates"]:
        data, = [d for d in data["ChildDebates"] if d["Overview"]["Title"].strip() == "Crown Estate Bill [Lords]"]
    section = data["Overview"]
    date = section["Date"][:10]
    url = f'https://hansard.parliament.uk/Commons/{date}/debates/{section["ExtId"]}/details'
    for item in data["Items"]:
        if item["ItemType"] != "Contribution" or not (item["MemberId"] and item["AttributedTo"]):
            continue
        for index, paragraph in enumerate(re.split(r"\r?\n\r?\n", item["Value"] or "")):
            if POSITION.search(paragraph) or DESCRIPTION.search(paragraph):
                yield {"platform_namespace": "hansard", "post_id": f'{item["ExternalId"]}.{index}',
                       "account_id": str(item["MemberId"]), "display_name": item["AttributedTo"],
                       "timestamp": item["Timecode"], "language": "en", "post_type": "original",
                       "text": paragraph, "source_url": f'{url}#contribution-{item["ExternalId"]}',
                       "debate": section["Title"].strip(), "sitting_date": date, "paragraph": index}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="Folder with io-hansard-<external-id>.json responses")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    rows, context = [], []
    for key, digest in FILES.items():
        raw = (args.directory / f"io-hansard-{key}.json").read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError(f"Hansard response changed for {key}. Review before changing the frozen sample.")
        all_rows = list(select(json.loads(raw)))
        primary = [r for r in all_rows if POSITION.search(r["text"])][:6]
        rows.extend(primary)
        clauses = {n for r in primary for n in CLAUSE.findall(r["text"])}
        for r in all_rows:
            described = clauses.intersection(DESCRIPTION.findall(r["text"]))
            if described and r not in primary:
                # The API can append a non-spoken page locator to the paragraph.
                clean = re.sub(r'<span [^>]*class="column-number"[^>]*></span>$', "", r["text"])
                if clean != r["text"]:
                    r["source_value"], r["text"] = r["text"], clean
                context.append(r)
                clauses -= described
    social = ROOT / "data/parliament_bluesky/posts.jsonl"
    posts = [json.loads(line) for line in social.read_text(encoding="utf-8").splitlines()]
    rows.extend([p for p in posts if p.get("language") == "en"][:6])
    for path, subset in [(args.out, rows), (args.out.with_name("context.jsonl"), context)]:
        path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in subset), encoding="utf-8")


if __name__ == "__main__":
    main()
