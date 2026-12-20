"""Rebuild the fictional consumer example and separate structural test oracle."""

from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
START = datetime(2026, 5, 1, tzinfo=timezone.utc)
GROUPS = [["ABCD", "EF", "GH"], ["AB", "CD", "EF", "GH"], ["ABCD", "EF", "GH"], [], ["EF", "GH"]]


def stamp(when):
    return when.isoformat().replace("+00:00", "Z")


def build(root=ROOT):
    output = root / "data/community_demo"
    output.mkdir(parents=True, exist_ok=True)
    rows = []

    def post(pid, actor, text, day, minute=0, second=0, *, platform="town", language="en", **extra):
        when = START + timedelta(days=day, minutes=minute, seconds=second)
        rows.append(dict(platform_namespace=platform, post_id=pid, account_id=actor,
                         display_name=f"Resident {actor}", text=text, language=language,
                         timestamp=stamp(when), observed_at=stamp(when + timedelta(minutes=13)),
                         collected_at=stamp(when + timedelta(minutes=26)),
                         source_url=f"https://{platform}.example/posts/{pid}", **extra))

    # Two distinct announcements per group. The repeated publication times are deliberate.
    for week, groups in enumerate(GROUPS):
        for members, event in zip(groups, ["plant swap", "book fair", "pottery class", "orchard walk"]):
            date = (START + timedelta(days=7 * week + 5)).strftime("%Y-%m-%d")
            for line in [f"The {event} on {date} opens at nine.", f"Meet by the oak for the {event} on {date}."]:
                for index, actor in enumerate(members):
                    post(f"note-{len(rows)+1:03}", actor, line, 7 * week, 0 if line.startswith("The") else 15, index * 5)

    # Common news is a single shared event. Repeated unique bulletins make A more active.
    for index, actor in enumerate("ABCDEFGH"):
        post(f"weather-{index+1}", actor, "Heavy rain has delayed the morning ferries.", 1, 450 + index * 3)
    for number in range(12):
        post(f"ferry-{number+1}", "A", f"Pier {number+1} has {48-number} seats available.", 1, 452 + number * 2)
    post("park-1", "A", "I support the park closure.", 2, 600,
         links=["https://town.example/zoning", "https://town.example/agenda#item4"])
    post("park-2", "E", "I back the park closure to protect habitat.", 8, 655,
         relations=[dict(type="reply", platform_namespace="town", post_id="park-1",
                         actor_id="E", action_at="2026-05-09T10:55:00Z")])
    post("park-3", "G", "I oppose the park closure.", 16, 690)
    post("park-4", "C", "The board meets tomorrow.", 17, 510, quoted_text="I support the park closure.",
         quoted_speaker="Resident A", relations=[dict(type="quote", platform_namespace="town", post_id="park-1")])
    post("park-5", "H", "I support the park renovation.", 16, 692)
    post("notice", "B", "I support the park closure.", 18, 460, post_type="repost",
         relations=[dict(type="repost", platform_namespace="town", post_id="park-1",
                         actor_id="B", action_at="2026-05-19T07:39:54Z")])
    post("reply", "D", "I agree with this.", 9, 360,
         relations=[dict(type="reply", platform_namespace="town", post_id="not-exported")])
    post("clause-river", "G", "I support new clause 1.", 9, 370, parent_speaker="River Board",
         parent_text="The river bill has a new clause 1 about boat traffic.")
    post("clause-road", "A", "I oppose new clause 1.", 9, 375, parent_speaker="Road Board",
         parent_text="The road bill has a new clause 1 about truck traffic.")
    post("park-1", "A", "Pameran buku dimulai hari Sabtu.", 4, 452, platform="radio", language="id")
    post("gate", "B", "Meet at the north gate.", 34, 1439, 59, language=None)
    post("undated", "E", "The spring map lists two walks.", 30)
    rows[-1]["timestamp"] = None
    rows.append(dict(rows[0]))
    observed = "2026-06-03T11:00:00+00:00"
    observations = [
        dict(kind="post_metric", id="measurement-1", post_id="park-1", metric="reposts", value=9,
             definition="Cumulative reposts visible to the fictional town feed", observed_at=observed),
        dict(kind="list", id="scope-1", account_id="A", direction="following", coverage="partial",
             scope="Visible contacts on the first page", snapshot_id="june", observed_at=observed),
        dict(kind="follow", id="follow-1", source_account_id="A", target_account_id="G",
             snapshot_id="june", observed_at=observed),
        dict(kind="interaction", id="like-1", actor_id="H", object_id="park-3", action="like",
             occurred_at="2026-05-18T09:00:00+07:00", observed_at="2026-05-20T00:00:00Z"),
    ]
    observations.append(dict(observations[0]))
    files = {}
    for name, records in [("posts", rows), ("observations", [dict(o, namespace="town") for o in observations])]:
        data = "".join(json.dumps(r, sort_keys=True) + "\n" for r in records).encode()
        path = output / f"{name}.jsonl"
        path.write_bytes(data)
        files[name] = {"path": path.name, "bytes": len(data), "sha256": sha256(data).hexdigest()}
    manifest = {
        "schema_version": "observatory-dataset/1", "dataset_id": "fictional-harbour-1",
        "producer": {"name": "Observatory consumer fixture", "version": "1"},
        "files": files, "query": "Fictional public town and radio announcements",
        "period": {"start": stamp(START), "end": "2026-06-04T23:59:59.999999Z"},
        "completeness": "partial", "exclusions": ["Private notices omitted"],
        "gaps": [{"start": "2026-05-22T00:00:00Z", "end": "2026-05-28T23:59:59.999999Z",
                  "reason": "Simulated feed outage"}],
        "provenance": "Generated offline by tools/build_community_fixture.py. Every post and account is fictional.",
        "redistribution": "Fictional public teaching fixture, no platform data.",
    }
    oracle = root / "tests/fixtures/community_expected.json"
    oracle.parent.mkdir(parents=True, exist_ok=True)
    expected = {"town_groups": GROUPS, "ordinary_news": [f"town:weather-{i+1}" for i in range(8)],
                "synchronized": ["town:" + row["post_id"] for row in rows[:-1] if row["post_id"].startswith("note-")]}
    for path, obj in [(output / "manifest.json", manifest), (oracle, expected)]:
        path.write_bytes((json.dumps(obj, indent=2) + "\n").encode())


if __name__ == "__main__":
    build()
