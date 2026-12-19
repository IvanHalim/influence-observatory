"""Synthetic model responses check grounding contracts, never model quality."""
import unittest

from influence_observatory.model_grounding import GroundingError, ground
from influence_observatory.narrative import DEFAULT_CONFIG, _prepare, analyze_narratives


def source(text, **metadata):
    return {"post_id": "demo", "language": "en", "text": text, "metadata": metadata}


def grammar(text):
    return analyze_narratives([source(text)], "demo", profile="open-en")["records"][0]


def model(text, raw, *, supplied=None, key="test", **metadata):
    base = _prepare(source(text, **metadata), DEFAULT_CONFIG)
    return ground(base, raw, key, supplied_target=supplied)[0]


def reading(target="wind power", label="support", who="author", evidence="text", basis="explicit"):
    return [target, label, basis, who, evidence]


class AttributionTests(unittest.TestCase):
    def test_conflicting_and_matching_trailing_speakers_both_orders(self):
        for tail in ("said {}", "{} said"):
            with self.subTest(tail=tail):
                text = 'Ann said, “I support wind power,” ' + tail + '.'
                conflict = text.format("Jo")
                self.assertFalse(grammar(conflict)["claims"])
                for who in ("Ann", "Jo", "author"):
                    with self.assertRaisesRegex(GroundingError, "wrong_speaker"):
                        model(conflict, [reading(who=who, evidence="I support wind power")])
                matching = text.format("Ann")
                for row in (grammar(matching), model(matching, [reading(who="Ann")])):
                    claim, = row["claims"]
                    self.assertEqual((claim["speaker"], claim["stance"]), ("Ann", "support"))

    def test_adjacent_independent_quotes_keep_their_speakers(self):
        for punctuation in (", ", ": "):
            text = 'Ann said, “I support wind power.” Jo said' + punctuation + '“I oppose wind power.”'
            readings = [reading(who="Ann", evidence="I support wind power."),
                        reading(who="Jo", label="opposition", evidence="I oppose wind power.")]
            for row in (grammar(text), model(text, readings)):
                self.assertEqual([(c["speaker"], c["stance"]) for c in row["claims"]],
                                 [("Ann", "support"), ("Jo", "opposition")])
            # Jo introduces the second quote even if the first voice is unknown.
            unknown = text.removeprefix("Ann said, ")
            for row in (grammar(unknown), model(unknown, readings[1:])):
                claim, = row["claims"]
                self.assertEqual((claim["speaker"], claim["stance"]), ("Jo", "opposition"))

    def test_attribution_is_checked_outside_the_requested_evidence(self):
        response = [reading(evidence="wind power")]
        for text in ("Rae said she supports wind power.", "Rae supports wind power.",
                     '“I support wind power.”', 'Rae said, “I support wind power.”', '“I support wind power.'):
            with self.subTest(text=text), self.assertRaisesRegex(GroundingError, "wrong_speaker"):
                model(text, response)
        for who in ("unattributed", "Lee", "she"):
            with self.assertRaisesRegex(GroundingError, "wrong_speaker"):
                model("Rae supports wind power.", [reading(who=who)])
        reported = model("Rae supports wind power.", [reading(who="Rae")])
        self.assertEqual(reported["claims"][0]["speaker_role"], "attributed")

    def test_quoted_fields_and_copies_cannot_become_author_endorsements(self):
        text = "I support wind power."
        context = dict(quoted_text=text, quoted_speaker="Ann")
        for data in ({"post_type": "repost"}, {"repost_of": "origin"}, {"post_type": "quote"},
                     {"parent_text": text}, {"linked_context": {"quote_of": {"text": text}}}):
            with self.assertRaisesRegex(GroundingError, "wrong_speaker"):
                model(text, [reading()], **data)
        for speaker in ("author", "Jo"):
            with self.assertRaisesRegex(GroundingError, "wrong_speaker"):
                model("Discuss.", [reading(who=speaker, evidence="quoted_text")], **context)
        row = model("Discuss.", [reading(who="Ann", evidence="quoted_text")], **context)
        self.assertEqual(row["claims"][0]["evidence"]["field"], "quoted_text")


class GroundingTests(unittest.TestCase):
    def test_evaluative_multiple_targets_and_negation(self):
        text = "Night buses save lives, but I do not support the toll."
        raw = [reading("night buses", basis="evaluative"), reading("toll", "opposition")]
        row = model(text, raw)
        self.assertEqual([(c["target"], c["stance"], c["basis"]) for c in row["claims"]],
                         [("night buses", "support", "evaluative"), ("toll", "opposition", "explicit")])
        self.assertEqual(row["claims"][0]["target_evidence"]["text"], "Night buses")
        self.assertEqual({item["label"] for item in row["claims"]}, {text})
        conditional = model("I support wind power only if the bid is fair.",
                            [reading(label="mixed_conditional")])
        self.assertEqual(conditional["claims"][0]["stance"], "mixed_conditional")

    def test_ambiguous_unicode_target_requires_unique_passage(self):
        passage = "I oppose Cafe\u0301\r\n  LEVY."
        text = "🧑🏽‍💻 I support café levy. " + passage
        with self.assertRaisesRegex(GroundingError, "invalid_evidence"):
            model(text, [reading("café levy")])
        with self.assertRaisesRegex(GroundingError, "invalid_evidence"):
            model(passage + " " + passage, [reading("café levy", evidence=passage)])
        row = model(text, [reading("café levy", "opposition", evidence=passage)])
        claim, = row["claims"]
        self.assertEqual(claim["target"], "café levy")
        for field in ("evidence", "target_evidence"):
            span = claim[field]
            self.assertEqual(text[span["start"]:span["end"]], span["text"])
        self.assertEqual(claim["target_evidence"]["start"], text.index("Cafe"))
        self.assertEqual(claim["target_evidence"]["text"], "Cafe\u0301\r\n  LEVY")

    def test_context_and_supplied_target_never_invent_a_mention(self):
        text = "I agree with that."
        raw = [reading(basis="contextual")]
        with self.assertRaisesRegex(GroundingError, "invalid_evidence"):
            model(text, raw, reply_to="missing")
        for data in ({"parent_text": "Let's adopt wind power."},
                     {"linked_context": {"reply_to": {"text": "Expand wind power."}}}):
            row = model(text, raw, **data)
            self.assertIsNone(row["claims"][0]["target_evidence"])
            self.assertEqual(row["claims"][0]["evidence"]["text"], text)
        supplied = model("Build offshore turbines!", raw, supplied="wind power")
        self.assertIsNone(supplied["stances"][0]["target_evidence"])
        with self.assertRaisesRegex(GroundingError, "malformed_output"):
            model("Build offshore turbines!", raw, supplied="solar farms")

    def test_unresolved_position_retains_target_without_a_claim(self):
        for label in ("unclear", "no_explicit_author_stance"):
            row = model("The committee discussed wind power.", [reading(label=label)])
            self.assertEqual(row["analysis_status"], "abstained")
            self.assertEqual(row["topics"], ["wind power"])
            self.assertFalse(row["claims"])
        self.assertEqual(model("No comment.", [])["analysis_status"], "abstained")
        with self.assertRaisesRegex(GroundingError, "unsupported_inference"):
            model("I support it.", [reading("it")])
        with self.assertRaisesRegex(GroundingError, "unsupported_inference"):
            model("Oh great, more wind power. /s", [reading()])

    def test_reject_corrupt_response_without_publishing_partial_results(self):
        text = "I support wind power."
        for raw in (None, {}, [None], [reading() + [0]], [reading(label="bad")], [reading(basis="bad")],
                    [reading(who="")], [reading(), reading()], [reading()] * 9):
            with self.subTest(raw=raw), self.assertRaisesRegex(GroundingError, "malformed_output"):
                model(text, raw)
        base = _prepare(source(text), DEFAULT_CONFIG)
        for invalid in (reading("missing"), reading(evidence="parent_text"),
                        reading(evidence="I support wind power!"), reading("win")):
            with self.assertRaisesRegex(GroundingError, "invalid_evidence"):
                ground(base, [reading(), invalid], "test")
            self.assertEqual(base["stances"], [])

    def test_annotation_identity_includes_model_key_and_basis(self):
        text = "I support wind power."
        ids = {model(text, [reading(basis=basis)], key=key)["stances"][0]["id"]
               for key in ("test", "different") for basis in ("explicit", "evaluative")}
        self.assertEqual(len(ids), 4)
