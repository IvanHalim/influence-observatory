"""Case-profile regressions, including the regular importer and portable evidence spans."""

import json
from pathlib import Path
import tempfile
import unittest

from influence_observatory.ingest import import_dataset
from influence_observatory.narrative import analyze_narratives
from influence_observatory.report import build_import_payload


LORDS = "houseoflords.parliament.uk"
COMMONS = "houseofcommons.parliament.uk"
BLUESKY_MIRROR = "commonslibrary.bsky.social"
MASTODON_MIRROR = "commonslibrary@mastodon.me.uk"


def post(pid, text, author=LORDS, **changes):
    return {"post_id": pid, "source_post_id": pid, "account_id": author, "timestamp": "2026-12-01T14:00:00Z",
            "language": "en", "text": text, "metadata": {}, "quality_flags": [], **changes}


def run_profile(*posts, **options):
    return analyze_narratives(posts, "test-input", profile="parliament-business", **options)


class ParliamentBusinessTests(unittest.TestCase):
    def test_chamber_agenda_recurrence_and_evidence(self):
        first = post("1", "🕒 #HouseOfLords from 3pm includes:\n\n🟥 energy bills\n🟥 #HealthBill\n🟥 #RailwaysBill")
        second = post("2", "🕙 #HouseOfLords from 10am includes:\n🟥 #HealthBill.", language=None,
                      timestamp="2026-12-03T10:00:00Z")
        result = run_profile(first, second)
        group, = result["groups"]
        self.assertEqual((group["target"], group["post_count"], group["account_count"]), ("Health Bill", 2, 1))
        self.assertEqual(group["kind"], "claim_group")
        self.assertEqual([t["date"] for t in group["timeline"]], ["2026-12-01", "2026-12-03"])
        self.assertEqual(result["records"][0]["topics"], ["Health Bill", "Railways Bill"])
        self.assertIsNone(result["records"][1]["language"])
        self.assertIn("missing", result["records"][1]["analysis_language_basis"])
        for row in result["records"]:
            for item in row["claims"] + row["stances"]:
                span = item["evidence"]
                self.assertEqual(row["text"][span["start"]:span["end"]], span["text"])
                self.assertIn("includes:", span["text"])

    def test_named_stages_decisions_negation_and_scope(self):
        rows = [
            post("a", "MPs will be debating:\n• Health Bill: Second reading", COMMONS),
            post("b", "MPs will be debating:\n• Health Bill: Third reading", COMMONS),
            post("c", "The House of Commons passed the Health Bill.", COMMONS),
            post("d", "The Commons rejected the Health Bill.", COMMONS),
            post("e", "If the Commons passed the Health Bill, what would happen?", COMMONS),
            post("f", "The Commons rejected the amendment to the Health Bill.", COMMONS),
            post("g", "The Commons did not agree to the Health Bill.", COMMONS),
            post("h", "The Commons rejected the Health Bill.", LORDS),
        ]
        run = run_profile(*rows)
        claims = {row["post_id"]: row["claims"] for row in run["records"]}
        self.assertEqual([(claims[key][0]["procedure"]["notice"], claims[key][0]["procedure"]["stage"])
                          for key in ("a", "b", "c", "d", "g")],
                         [("scheduled", "second reading"), ("scheduled", "third reading"),
                          ("reported decision", "passed"), ("reported decision", "rejected"),
                          ("reported decision", "did not agree to")])
        for key in ("e", "f", "h"):
            self.assertFalse(claims[key])
        self.assertFalse(run["groups"])
        self.assertEqual({s["label"] for row in run["records"] for s in row["stances"]}, {"no_explicit_author_stance"})
        self.assertTrue(all(not row["frames"] for row in run["records"]))

    def test_weekly_notice_assigns_each_named_object_its_own_stage(self):
        text = ("📃 In bills, members scrutinise Health Bill and Railways Bill. Further examination of "
                "Health Bill and Railways Bill, tidy up of Courts and Tribunals Bill, and consideration of "
                "Commons amendments to Cyber Security and Resilience Bill are also scheduled.")
        row, = run_profile(post("p", text))["records"]
        self.assertEqual([(c["target"], c["procedure"]["stage"]) for c in row["claims"]],
                         [("Health Bill", "scrutiny"), ("Railways Bill", "scrutiny"),
                          ("Health Bill", "further examination"), ("Railways Bill", "further examination"),
                          ("Courts and Tribunals Bill", "tidy up"),
                          ("Cyber Security and Resilience Bill", "Commons amendments")])
        bad = "Further examination of Health Bill and amendments opposing Railways Bill are scheduled."
        self.assertFalse(run_profile(post("p", bad))["records"][0]["claims"])

    def test_two_mirrors_require_same_briefing_not_only_same_bill(self):
        prefix = "Highways (Financing) Bill 2026-27"
        url = "https://commonslibrary.parliament.uk/research-briefings/cbp-12402/"
        a = post("a", f"{prefix} - Progress of the bill {url}", BLUESKY_MIRROR)
        b = post("b", f"{prefix}: Progress of the Bill {url}", MASTODON_MIRROR)
        c = post("c", f"{prefix}: Progress of the Bill {url.replace('12402','12345')}", BLUESKY_MIRROR)
        d = post("d", f"{prefix} {url}", BLUESKY_MIRROR)
        run = run_profile(a, b, c, d)
        group, = run["groups"]
        self.assertEqual((group["post_ids"], group["account_count"]), (["a", "b"], 2))
        self.assertIn("CBP-12402", group["label"])

    def test_registered_sources_only_and_separate_civic_cache(self):
        text = "MPs will be debating:\n• Health Bill: Second reading"
        rows = [
            post("1", text, json.dumps(["bluesky", COMMONS])),
            post("2", text, json.dumps(["other-platform", COMMONS])),
            post("3", text, "somebody.example"),
            post("4", text, COMMONS, metadata={"post_type": "repost"}),
            post("5", text, COMMONS, language="cy"),
            post("6", text, COMMONS, quality_flags=["conflicting_id"]),
            post("7", "Health Bill", COMMONS, language=None),
        ]
        cache = {}
        civic = analyze_narratives(rows, "test-input", cache=cache)
        result = run_profile(*rows, cache=cache)
        self.assertEqual([r["analysis_status"] for r in result["records"]],
                         ["analyzed", "abstained", "abstained", "abstained", "unsupported_language",
                          "conflicting_id", "unsupported_language"])
        self.assertNotEqual(result["run_id"], civic["run_id"])
        self.assertEqual(result["cache_stats"]["hits"], 0)
        self.assertEqual(run_profile(*rows, cache=cache)["cache_stats"]["hits"], len(rows))
        self.assertFalse(any(r["claims"] for r in civic["records"]))
        self.assertFalse(any(r["topics"] for r in result["records"][1:]))

    def test_curated_reading_requires_the_original_text_and_speaker(self):
        sample = Path(__file__).resolve().parents[1] / "data/parliament_bluesky/posts.jsonl"
        imported = import_dataset([sample], namespace="bluesky", account_mode=True)
        record = next(r for r in imported.records if "increasingly complex early years system" in r["text"])
        original = run_profile(record)["records"][0]
        self.assertIn("Curated", original["reading_basis"])
        self.assertEqual({f["label"] for f in original["frames"]}, {"problem", "cause", "remedy"})
        cause = next(f for f in original["frames"] if f["label"] == "cause")
        self.assertEqual((cause["speaker_role"], cause["speaker"]), ("attributed", "Education Committee"))
        for change in ({"text": record["text"] + " Update."}, {"account_id": COMMONS}):
            modified = run_profile({**record, **change})["records"][0]
            self.assertNotIn("reading_basis", modified)
            self.assertFalse(modified["frames"])

    def test_integrated_import_report(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "input.jsonl"
            record = post("source1", "MPs will be debating:\n• Finance Bill: Committee (Day 2)", COMMONS)
            record.update(platform_namespace="bluesky")
            path.write_text(json.dumps(record) + "\n", encoding="utf-8")
            result = import_dataset([path], account_mode=True)
            report = build_import_payload(result, narrative_profile="parliament-business", include_accounts=True,
                                          run_references=False)
            run = report["narrative"]
            self.assertEqual(run["backend"]["name"], "parliament-business")
            self.assertEqual(run["records"][0]["claims"][0]["procedure"]["stage"], "committee (day 2)")
            self.assertEqual(run["queue"]["orders"]["priority"], [run["records"][0]["post_id"]])
            self.assertIn("accounts", report)


if __name__ == "__main__":
    unittest.main()
