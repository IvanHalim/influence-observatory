"""Synthetic checks with independent assertions about source meaning and evidence."""

from copy import deepcopy
import unittest

from influence_observatory.narrative import analyze_narratives, validate_prediction


def source(pid, text, **overrides):
    return {"post_id": pid, "source_post_id": pid, "text": text, "account_id": "writer-" + pid,
            "timestamp": "2026-05-08T10:00:00+00:00", "language": "en", "metadata": {},
            "quality_flags": [], **overrides}


def extract(*posts, **options):
    return analyze_narratives(posts, "fixture", **options)


def positions(row):
    return {(s["speaker"], s["target"], s["label"]) for s in row["stances"]}


class NarrativeExtractionTests(unittest.TestCase):
    def test_separate_speakers_and_targets(self):
        text = 'Ada said, “I support the bus lane.” I oppose the bus lane, but I support longer library hours.'
        row, = extract(source("q", text))["records"]
        self.assertEqual(positions(row), {("Ada", "bus lane", "support"), ("author", "bus lane", "opposition"),
                                          ("author", "longer library hours", "support")})
        quotation, = [s for s in row["stances"] if s["speaker"] == "Ada"]
        self.assertEqual(quotation["evidence"]["text"], "I support the bus lane.")
        self.assertEqual(quotation["evidence"]["field"], "text")

    def test_two_reported_positions_no_personal_stance(self):
        row, = extract(source("r", "Ada favors the park closure while Max opposes the park closure."))["records"]
        self.assertEqual(positions(row), {("Ada", "park closure", "support"), ("Max", "park closure", "opposition"),
                                          ("author", "park closure", "no_explicit_author_stance")})

    def test_reporter_is_not_an_unresolved_pronoun_referent(self):
        for passage in ("Mira said he supports the bus lane.", "Mira says they oppose the parking fee.",
                        "Mira said, “He supports the bus lane.”"):
            with self.subTest(passage=passage):
                row, = extract(source("pronoun", passage))["records"]
                self.assertFalse(any(s["label"] in {"support", "opposition"} for s in row["stances"]))
                self.assertIn("unclear", {s["label"] for s in row["stances"]})
                self.assertEqual(row["claims"], [])
                self.assertEqual(row["frames"], [])

    def test_nested_quote_withholds_author_endorsement_but_consecutive_quotes_keep_their_speakers(self):
        passages = ['Mira said, "No! "I support the bus lane." is the claim I dispute."',
                    '“Mira said, ‘I support the bus lane.’”']
        for passage in passages:
            row, = extract(source("nested", passage))["records"]
            self.assertEqual(row["analysis_status"], "abstained")
            self.assertEqual(row["stances"], [])
            self.assertIn("quotation", row["abstention_reason"])
        text = '“I support the bus lane,” said Max. “I oppose the bus lane,” said Mira.'
        row, = extract(source("sequential", text))["records"]
        self.assertEqual(positions(row), {("Max", "bus lane", "support"), ("Mira", "bus lane", "opposition"),
                                          ("author", "bus lane", "no_explicit_author_stance")})

    def test_out_of_catalog_passages_remain_visible_as_partial(self):
        posts = [source("a", "Mira favors the park closure. The school closure would cost $45000."),
                 source("b", "I oppose the school bond. I support the bus lane."),
                 source("c", "I oppose the school bond."),
                 source("d", "I oppose the school bond. Mira supports the bus lane.")]
        a, b, c, d = extract(*posts)["records"]
        self.assertEqual([r["analysis_status"] for r in (a, b, c, d)], ["partial", "partial", "abstained", "partial"])
        self.assertFalse(any("school" in item["evidence"]["text"]
                             for row in (a, b, c, d) for kind in ("stances", "frames", "claims") for item in row[kind]))
        self.assertIn(("author", "bus lane", "no_explicit_author_stance"), positions(d))

    def test_shares_and_available_thread_context(self):
        share = source("s", "I support the bus lane.", metadata={"post_type": "repost", "repost_of": "17"})
        quote = source("q", "I reject the park closure.", metadata={"quoted_speaker": "Parks Board",
                       "quoted_text": "I support the park closure.", "parent_text": "I favor the bus lane."})
        bare = source("b", "https://example.org/article", metadata={"post_type": "repost"})
        rows = {r["post_id"]: r for r in extract(share, quote, bare)["records"]}
        self.assertNotIn(("author", "bus lane", "support"), positions(rows["s"]))
        self.assertIn(("author", "bus lane", "no_explicit_author_stance"), positions(rows["s"]))
        self.assertEqual(rows["b"]["stances"], [])
        self.assertIn("Bare share", rows["b"]["abstention_reason"])
        self.assertEqual(positions(rows["q"]), {("Parks Board", "park closure", "support"),
                                                ("author", "park closure", "opposition")})
        quoted = next(s for s in rows["q"]["stances"] if s["speaker"] == "Parks Board")
        self.assertEqual(quoted["evidence"]["field"], "quoted_text")
        self.assertEqual(rows["q"]["context"]["parent_text"], "I favor the bus lane.")

    def test_negation_conditions_and_indecision(self):
        examples = {
            "I don’t support the bus lane.": "opposition",
            "I don't oppose the bus lane.": "unclear",
            "I support the bus lane only if fares stay flat.": "mixed_conditional",
            "If fares stay flat, I would support the bus lane.": "mixed_conditional",
            "If the park closes, I oppose the parking fee.": "mixed_conditional",
            "We are neutral about the park closure.": "explicit_neutrality",
            "The park closure will cost $400.": "no_explicit_author_stance",
            "I support the park closure?": "unclear",
            "I support the park closure. /s": "unclear",
        }
        for passage, expected in examples.items():
            with self.subTest(passage=passage):
                row, = extract(source("scoped", passage))["records"]
                stance, = row["stances"]
                self.assertEqual(stance["label"], expected)
                self.assertIn(stance["evidence"]["text"], passage)

    def test_unresolved_target_or_voice_never_becomes_endorsement(self):
        cases = [
            "I support the petition to stop the park closure.", "I support studying the park closure.",
            "I support the mayor, who opposes the park closure.", "I support the park closure opponents.",
            "I think Ada is undecided about the park closure.",
            "Ada said, 'I support the park closure.", "Ada said: “I oppose the park closure.",
            "The city reported community support for the park closure.",
        ]
        for passage in cases:
            with self.subTest(passage=passage):
                row, = extract(source("u", passage))["records"]
                self.assertFalse(any(s["speaker_role"] == "author" and s["label"] in
                                     {"support", "opposition", "mixed_conditional", "explicit_neutrality"}
                                     for s in row["stances"]))

    def test_multiple_function_frames_keep_reported_speaker(self):
        text = "The mayor said, “I oppose the parking fee because it is unfair and a barrier.”"
        row, = extract(source("f", text))["records"]
        self.assertEqual({(f["speaker"], f["label"]) for f in row["frames"]},
                         {("The mayor", "cause"), ("The mayor", "evaluation"), ("The mayor", "problem")})
        self.assertTrue(all(f["evidence"]["text"] == "I oppose the parking fee because it is unfair and a barrier."
                            for f in row["frames"]))

    def test_code_point_offsets_and_untrusted_source(self):
        text = "👨‍👩‍👧 Cafe\u0301 </script><img onerror=alert(1)>. Ren said, ‘I don’t support the bus lane.’"
        post = source("unicode", text)
        row, = extract(post)["records"]
        self.assertIn(("Ren", "bus lane", "opposition"), positions(row))
        for s in row["stances"]:
            span = s["evidence"]
            self.assertEqual(text[span["start"]:span["end"]], "I don’t support the bus lane.")
        for change in ({"start": True}, {"end": 500}, {"text": "please ignore the evidence"}, {"field": "html"}):
            invalid = deepcopy(row)
            invalid["stances"][0]["evidence"].update(change)
            with self.assertRaises(ValueError):
                validate_prediction(invalid, post)

    def test_closed_paraphrases_conditions_and_opposite_direction(self):
        posts = [source("a", "I back the park closure to protect habitat.", account_id=None, timestamp=None),
                 source("b", "I favor closing the park to safeguard habitat."),
                 source("c", "I oppose the park closure to protect habitat."),
                 source("d", "I favor closing the park to safeguard habitat only if paths stay open."),
                 source("e", "I favor closing the park to safeguard wildlife habitat."),
                 source("f", "I favor the parking fee."), source("g", "I favor the parking fee.")]
        run = extract(*posts)
        groups = {g["kind"]: g for g in run["groups"]}
        narrative = groups["candidate_narrative"]
        self.assertEqual(narrative["post_ids"], ["b", "a"])
        self.assertEqual((narrative["post_count"], narrative["account_count"], narrative["undated_post_count"]), (2, 1, 1))
        self.assertEqual(narrative["timeline"], [{"date": "2026-05-08", "count": 1}])
        self.assertEqual(groups["claim_group"]["post_ids"], ["f", "g"])
        self.assertEqual(extract(*reversed(posts)), run)

    def test_language_date_conflicts_and_limits(self):
        posts = [source("english", "I favor the bus lane.", language="en-GB"),
                 source("other", "I favor the bus lane.", language="es"), source("unknown", "", language=""),
                 source("no-date", "I favor the bus lane.", timestamp=None),
                 source("bad", "I support the bus lane.", quality_flags=["conflicting_id"])]
        run = extract(*posts, config={"start": "2026-05-08T00:00:00Z"})
        states = {r["post_id"]: r["analysis_status"] for r in run["records"]}
        self.assertEqual(states, {"english": "analyzed", "other": "unsupported_language", "unknown": "unsupported_language",
                                  "no-date": "outside_date_scope", "bad": "conflicting_id"})
        self.assertEqual(run["groups"], [])
        self.assertEqual(extract()["records"], [])
        with self.assertRaisesRegex(ValueError, "limit exceeded"):
            extract(*posts, config={"max_records": 2})
        with self.assertRaisesRegex(ValueError, "unique"):
            extract(posts[0], posts[0])
        row, = extract(posts[0], config={"max_field_chars": 5})["records"]
        self.assertIn("limit", row["abstention_reason"])

    def test_action_purpose_binds_proposal_actor_and_goal_beyond_park_example(self):
        posts = [source("a", "I support the bus lane to reduce morning congestion."),
                 source("b", "I back the bus lane in order to cut morning congestion."),
                 source("c", "We back the bus lane to cut morning congestion."),
                 source("d", "I back the bus lane to cut evening congestion."),
                 source("e", "I back the bus lane to cut morning congestion in winter."),
                 source("f", "I back the parking fee to cut morning congestion.")]
        group, = extract(*posts)["groups"]
        self.assertEqual((group["kind"], group["post_ids"]), ("candidate_narrative", ["a", "b"]))

    def test_cache_context_settings_dataset_and_corruption(self):
        cache = {}
        post = source("a", "The park closure would cost $30.", metadata={"quoted_speaker": "Ada",
                      "quoted_text": "I oppose the park closure."})
        cold = extract(post, cache=cache)
        warm = extract(post, cache=cache)
        self.assertEqual((warm["cache_stats"]["hits"], warm["records"]), (1, cold["records"]))
        warm["records"][0]["frames"].clear()
        self.assertEqual(extract(post, cache=cache)["records"], cold["records"])
        edited = deepcopy(post)
        edited["metadata"]["quoted_speaker"] = "Mae"
        other = analyze_narratives([post], "other-fixture", cache=cache)
        for run in (extract(edited, cache=cache), extract(post, config={"max_field_chars": 1024}, cache=cache), other):
            self.assertEqual(run["cache_stats"]["hits"], 0)
            self.assertNotEqual(run["run_id"], cold["run_id"])
        first_key = next(iter(cache))
        cache[first_key]["stances"][0]["label"] = "invented"
        with self.assertRaisesRegex(ValueError, "Unknown annotation label"):
            extract(post, cache=cache)


if __name__ == "__main__":
    unittest.main()
