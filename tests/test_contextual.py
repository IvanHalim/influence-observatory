"""Development cases only. Held-out scenarios live in tools/evaluate_contextual.py."""

from collections import Counter
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from influence_observatory import contextual
from influence_observatory.content import content_evidence, relationship_pairs
from influence_observatory.experiments import content_null
from influence_observatory.ingest import import_dataset


def row(i, account, text, minute=0, language="en", platform="p", hour=1):
    return dict(post_id=str(i), account_id=account, text=text, language=language,
                platform_namespace=platform, timestamp=f"2025-02-18T{hour:02}:{minute:02}:00Z",
                url=f"https://example.invalid/{i % 3}?utm_source={account}")


def load(rows, **kwargs):
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "dev.jsonl"
        path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        return import_dataset([path], account_mode=True, **kwargs)


class ContextTests(unittest.TestCase):
    def test_strata_and_utc_boundaries(self):
        rows = []
        for platform, language, hour in (("p", "en", 1), ("p", "fr", 1),
                                         ("q", "en", 1), ("p", "en", 2)):
            for author in "abcd":
                rows.append(row(len(rows), author, "notice", 59, language, platform, hour))
        rows[0]["timestamp"] = "2025-02-18T08:00:00+07:00"  # 01:00 UTC
        for author in "abc":
            rows.append(row(len(rows), author, "notice", hour=3))
        for language, authors in (("und", "abcd"), ("", "abcd"), ("id", "aaaa")):
            for author in authors:
                rows.append(row(len(rows), author, "notice", language=language))
        imported = load(rows)
        posts = imported.posts
        metadata = {r["post_id"]: contextual._context(r, "") for r in imported.records}
        contexts = [metadata[p.post_id] for p in posts]
        _, groups = contextual._strata(posts, contexts)
        self.assertEqual(len(groups), 4)
        self.assertEqual(sum(map(len, groups)), 16)
        authors = tuple(p.account_id for p in posts)
        for seed in range(5):
            draw = contextual._shuffle(authors, groups, seed)
            self.assertNotEqual(draw, authors)
            for group in groups:
                self.assertEqual(len({(contexts[i], posts[i].timestamp.hour) for i in group}), 1)
                self.assertEqual(Counter(draw[i] for i in group), Counter(authors[i] for i in group))
            for i in set(range(len(posts))).difference(*groups):
                self.assertEqual(draw[i], authors[i])
        report = contextual.compare(imported)
        self.assertEqual(report["unknown_context_posts"], 8)
        self.assertEqual(report["contextual"]["movable_posts"], 16)

    def test_candidate_cache_matches_direct_collectors_and_legacy(self):
        texts = ["Tower plans accepted today", "Tower plans ACCEPTED today",
                 "Tower plans announced today", "Council meeting this afternoon"]
        rows = [row(i, account, texts[i % 4], minute=i // 2)
                for i, account in enumerate("bbacbcacccbaabca")]
        imported = load(rows)
        posts = imported.posts
        authors = tuple(p.account_id for p in posts)
        for method in ("normalized", "exact", "text", "url", "jaccard", "tfidf"):
            with self.subTest(method=method):
                options = dict(method=method, min_events=2, min_similarity=40,
                               window_seconds=180, repeats=7, seed=6)
                oracle = content_null(posts, **options)
                with patch.object(contextual, "content_evidence", wraps=content_evidence) as collect:
                    report = contextual.compare(imported, **options)
                    collect.assert_called_once()
                self.assertEqual(report["observed"], oracle["observed_edges"])
                self.assertEqual(report["legacy"]["counts"], oracle["shuffled_edge_counts"])
                self.assertEqual(report["legacy"]["mean"], oracle["shuffled_mean"])
                self.assertLessEqual(report["comparisons"], report["comparison_bound"])
                for index, value in enumerate(report["contextual"]["counts"]):
                    changed = contextual._shuffle(authors, [range(len(posts))], 6 + index)
                    permuted = [replace(p, account_id=author) for p, author in zip(posts, changed)]
                    evidence = content_evidence(permuted, method, 40, 180)
                    self.assertEqual(value, len(relationship_pairs(evidence["evidence"], 2, 40, 180)))
                self.assertEqual(imported.posts, posts)

    def test_full_import_ties_and_distinct_events(self):
        rows = [row(1, "a", "red"), row(2, "b", "Red", hour=2),
                row(3, "a", "red"), row(4, "b", "red"),
                row(5, "a", "blue", hour=11), row(6, "b", "blue", hour=12),
                row(7, "", "notice"), row(8, "c", "alone")]
        report = contextual.compare(load(rows + [rows[0]]))
        self.assertEqual(report["observed"], 1)
        self.assertEqual(report["eligible"], 7)
        self.assertEqual(report["accounts"], 3)
        self.assertEqual(contextual.compare(load(rows), window_seconds=3599)["observed"], 0)
        self.assertEqual(contextual.compare(load(rows), min_events=3)["observed"], 0)

    def test_sparse_unknown_coarse_and_missing(self):
        rows = [row(i, a, "red") for i, a in enumerate("abca")]
        for override in ({"platform_namespace": ""}, {"language": "unknown"}, {"language": "und-Latn"},
                         {"timestamp_precision": "days"}, {"timestamp_precision": "coarse"}):
            with self.subTest(override=override):
                report = contextual.compare(load([dict(r, **override) for r in rows]))
                model = report["contextual"]
                self.assertTrue(model["degenerate"])
                self.assertIn("fixed", model["reason"])
                self.assertEqual((model["effective"], model["movable_posts"]), (0, 0))
                self.assertEqual(model["counts"], [0] * 19)
                self.assertEqual(model["difference"], 0)
                self.assertGreater(report["legacy"]["effective"], 0)
        coarse = load([dict(r, timestamp="2025-02-18") for r in rows], assume_timezone="UTC")
        self.assertEqual(contextual.compare(coarse)["contextual"]["movable_posts"], 0)
        self.assertEqual(contextual.compare(load(rows), method="text")["status"], "unavailable")
        punctuation = load([dict(r, text="!") for r in rows])
        self.assertEqual(contextual.compare(punctuation, method="tfidf")["status"], "unavailable")
        for records in (rows[:1], [], [dict(r, text="") for r in rows]):
            report = contextual.compare(load(records))
            self.assertEqual(report["status"], "unavailable")
            self.assertIsNone(report["observed"])
            self.assertIsNone(report["legacy"])

    def test_unique_draws_constant_statistic_and_identity(self):
        imported = load([row(i, a, "red") for i, a in enumerate("aaab")])
        result = contextual.compare(imported, repeats=40)
        self.assertEqual(result, contextual.compare(imported, repeats=40))
        self.assertEqual(result, contextual.compare(imported, repeats=40, min_similarity=70.0, window_seconds=3600.0))
        model = result["contextual"]
        self.assertTrue(model["degenerate"])
        self.assertIn("constant", model["reason"])
        self.assertEqual((model["valid"], model["effective"], model["sd"]), (40, 3, 0))
        self.assertLess(result["comparisons"], result["comparison_bound"])
        self.assertNotEqual(result["run_id"], contextual.compare(imported, repeats=40, seed=2)["run_id"])
        imported.records[0]["language"] = "fr"
        self.assertNotEqual(result["run_id"], contextual.compare(imported, repeats=40)["run_id"])
        json.dumps(result, allow_nan=False)

    def test_preflight_cumulative_and_hard_limits_no_partial_distribution(self):
        imported = load([row(i, a, "red") for i, a in enumerate("aabb")])
        # Six slots, even though the observed collector would compare only four.
        result = contextual.compare(imported, comparison_limit=30, repeats=2)
        self.assertEqual(result["status"], "complete")
        self.assertEqual(result["comparison_bound"], 30)
        with patch.object(contextual, "relationship_pairs") as match:
            for args in (dict(comparison_limit=29, repeats=2), dict(repeats=100)):
                report = contextual.compare(imported, **args)
                self.assertEqual(report["status"], "limited")
                self.assertTrue(report["reason"])
                for field in ("observed", "contextual", "legacy"):
                    self.assertIsNone(report[field])
            match.assert_not_called()
        with patch.object(contextual, "MAX_CANDIDATES", 5):
            self.assertEqual(contextual.compare(imported)["status"], "limited")
        with patch.object(contextual, "MAX_TOTAL", 29):
            self.assertEqual(contextual.compare(imported, repeats=2, comparison_limit=999)["status"], "limited")
        with patch.object(contextual, "MAX_CHARACTERS", 11):
            self.assertEqual(contextual.compare(imported)["status"], "limited")
        with patch.object(contextual, "MAX_POSTS", 3):
            self.assertEqual(contextual.compare(imported)["status"], "limited")
        for args in (dict(repeats=True), dict(method="semantic"), dict(comparison_limit=-1),
                     dict(min_similarity=float("nan")), dict(window_seconds=-1), dict(min_events=0)):
            with self.assertRaises(ValueError):
                contextual.compare(imported, **args)
