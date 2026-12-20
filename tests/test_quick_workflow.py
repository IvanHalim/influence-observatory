"""Verify that the overview, evidence, and research workspace share one import."""
import json
import unittest

from influence_observatory.quick_report import analyze, example, offline, shell


def embedded(html, element):
    return json.loads(html.split(f'<script id="{element}" type="application/json">', 1)[1].split('</script>', 1)[0])


class OverviewTests(unittest.TestCase):
    def test_offline_parity_and_raw_coverage(self):
        result = analyze(*example(), {})
        self.assertEqual(embedded(offline(result), 'overview-data'), {"report": result})
        data = embedded(result["advanced"], "observatory-data")
        self.assertEqual(data["overview"], result["run"])
        self.assertEqual(set(data["analyses"]), {"normalized", "url"})
        self.assertEqual(data["community"]["reference"]["status"], "skipped")
        summary = result["summary"]
        self.assertEqual((summary["posts"], summary["accounts"], len(summary["days"])), (49, 12, 7))
        records = {r["post_id"]: r for r in data["ingestion"]["records"]}
        self.assertEqual(set(records), set(summary["ids"]))
        for group in summary["days"] + summary["wording"] + summary["links"]:
            self.assertEqual(group["count"], len(set(group["ids"])))
            for key in group["ids"]:
                row = records[key]
                if "date" in group:
                    self.assertEqual(group["date"], row["timestamp"][:10])
                else:
                    self.assertIn(group["value"], [row["raw"]["link"], row["raw"]["body"]])

    def test_saved_content_is_inert_and_does_not_include_session(self):
        hostile = '<img src=x onerror="throw 1">.csv'
        result = analyze(b'text\n</script><script>throw 1</script>\n', hostile, {})
        page = offline(result)
        self.assertNotIn(hostile, page)
        self.assertNotIn("<script>throw 1", page)
        self.assertNotIn("private-url", page)
        self.assertEqual(embedded(shell("private-url"), 'overview-data'), {"token": "private-url"})
        self.assertEqual(embedded(page, 'overview-data')["report"]["preview"]["filename"], hostile)
        self.assertIn("</script><script>throw 1", result["preview"]["rows"][0][0])

    def test_advanced_settings_are_real_and_reproducible(self):
        raw, name = example()
        view = analyze(raw, name, {})
        opts = dict(view["preview"]["options"], full=True, gap=0.5, score=60,
                    profile="none", methods=["jaccard", "normalized"])
        first = analyze(raw, name, opts)
        self.assertEqual(analyze(raw, name, opts), first)
        self.assertNotEqual(first["run"]["id"], view["run"]["id"])
        self.assertEqual(first["summary"]["ids"], view["summary"]["ids"])
        data = embedded(first["advanced"], "observatory-data")
        self.assertNotIn("narrative", data)
        self.assertIn("accounts", data)
        self.assertEqual(set(data["analyses"]), set(opts["methods"]))
        self.assertEqual(data["scope"]["minimum_similarity"], 60)
        self.assertEqual(data["scope"]["max_window_seconds"], 43200)
        self.assertEqual(data["community"]["reference"]["settings"]["method"], "jaccard")
        self.assertEqual(data["community"]["reference"]["settings"]["repeats"], 19)

    def test_refuse_unapproved_settings_or_paths(self):
        for options in [{"path": "/etc/passwd"}, {"full": 1}, {"score": 50}, {"full": True, "methods": ["semantic"]},
                        {"full": True, "profile": "open-model"}, {"full": True, "references": "yes"},
                        {"full": True, "methods": []}, {"full": True, "gap": -1}, {"full": True, "score": 101}]:
            with self.subTest(options=options), self.assertRaises(ValueError):
                analyze(*example(), options)
