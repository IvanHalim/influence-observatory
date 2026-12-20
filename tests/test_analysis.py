from collections import Counter
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
import csv
import json
import tempfile
import unittest

from influence_observatory.core import (
    Post, parse_timestamp, canonical_url, load_posts, save_posts, content_key,
    shared_evidence, score_pairs, connected_components, shuffle_authors,
    hour_bucket, null_comparison, evaluate_pairs,
)
from influence_observatory.demo import make_demo
from influence_observatory.report import build_payload, render_html, save_report


BASE = parse_timestamp("2026-01-01T00:00:00Z")


def post(pid, author, seconds, url="https://example.org/a", text="A sufficiently long example sentence."):
    return Post(pid, author, BASE+timedelta(seconds=seconds), text, url)


class InputTests(unittest.TestCase):
    def test_offsets_are_equivalent(self):
        self.assertEqual(BASE, parse_timestamp("2026-01-01T07:00:00+07:00"))

    def test_naive_or_bad_dates_rejected(self):
        for value in ["2026-01-01T00:00:00", "yesterday", "2026-02-31T00:00:00Z"]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_timestamp(value)

    def test_tracking_and_fragments_removed(self):
        self.assertEqual(canonical_url("https://EXAMPLE.org:443/a?id=7&utm_Source=q#part"),
                         "https://example.org/a?id=7")

    def test_content_parameters_and_path_case_retained(self):
        self.assertNotEqual(canonical_url("https://example.org/A?id=7"), canonical_url("https://example.org/a?id=7"))
        self.assertNotEqual(canonical_url("https://example.org/a?id=7"), canonical_url("https://example.org/a?id=8"))
        self.assertNotEqual(canonical_url("http://example.org/a"), canonical_url("https://example.org/a"))

    def test_bad_urls_rejected(self):
        for value in ["javascript:alert(1)", "file:///etc/passwd", "/relative", "https://u:p@example.org", "https://example.org:bad"]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                canonical_url(value)

    def test_csv_roundtrip_and_identical_duplicates(self):
        original = [post("one", "a", 0, text='A comma, a "quote" and\na newline.')]
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"data.csv"
            save_posts(original+original, path)
            loaded, quality=load_posts(path)
        self.assertEqual(loaded, original)
        self.assertEqual(quality["identical_duplicates_removed"], 1)

    def test_conflicting_duplicate_ids_fail(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"data.csv"
            save_posts([post("same", "a", 0), post("same", "b", 0)], path)
            with self.assertRaisesRegex(ValueError, "CSV line 3.*Conflicting"):
                load_posts(path)

    def test_missing_headers_and_empty_files_fail(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"data.csv"
            for text in ["account_id,timestamp\na,now\n", "post_id,account_id,timestamp,text,url\n"]:
                path.write_text(text)
                with self.assertRaises(ValueError):
                    load_posts(path)

    def test_malformed_csv_row_fails(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"data.csv"
            path.write_text("post_id,account_id,timestamp,text,url\np,a,2026-01-01T00:00:00Z,text,https://example.org,extra\n")
            with self.assertRaisesRegex(ValueError, "too many or too few"):
                load_posts(path)

    def test_input_limit_is_explicit(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"data.csv"
            save_posts([post("one", "a", 0),post("two", "b", 1)], path)
            with self.assertRaisesRegex(ValueError, "at most"):
                load_posts(path, max_rows=1)


class EvidenceTests(unittest.TestCase):
    def test_window_boundary_is_inclusive(self):
        rows=[post("a", "a", 0),post("b", "b", 60)]
        self.assertEqual(len(shared_evidence(rows, 60)), 1)
        self.assertEqual(shared_evidence(rows, 59.99), [])

    def test_zero_window_allows_simultaneous_posts(self):
        self.assertEqual(len(shared_evidence([post("a","a",0),post("b","b",0)],0)),1)

    def test_same_author_never_makes_an_edge(self):
        self.assertEqual(shared_evidence([post("a1","a",0),post("a2","a",5)]),[])

    def test_many_reposts_of_one_object_count_once(self):
        rows=[post(f"p{i}", "a" if i%2 else "b", i) for i in range(20)]
        evidence=shared_evidence(rows)
        self.assertEqual(len(evidence),1)
        self.assertEqual(score_pairs(evidence,1)[0]["shared_objects"],1)
        self.assertEqual(score_pairs(evidence,2),[])

    def test_closest_witness_and_order_invariance(self):
        rows=[post("a1","A",0),post("b1","B",20),post("a2","A",19)]
        found=shared_evidence(rows)
        self.assertEqual(found,shared_evidence(list(reversed(rows))))
        self.assertEqual((found[0]["post_a"],found[0]["post_b"],found[0]["delta_seconds"]),("a2","b1",1))

    def test_precomputed_witnesses_filter_exactly(self):
        rows=[post("a1","A",0),post("b1","B",20),post("a2","A",19),
              post("c","C",500),post("d","D",800)]
        broad=shared_evidence(rows,300)
        for window in [0,1,19,20,60,299,300]:
            self.assertEqual(score_pairs(broad,1,window),score_pairs(shared_evidence(rows,window),1))

    def test_invalid_parameters_rejected(self):
        for window in [-1,float('nan'),float('inf')]:
            with self.assertRaises(ValueError): shared_evidence([],window)
        for minimum in [0,-1,1.5,True]:
            with self.assertRaises(ValueError): score_pairs([],minimum)
        with self.assertRaises(ValueError): shared_evidence([],signal="sentiment")

    def test_comparison_guard_is_explicit(self):
        with self.assertRaisesRegex(ValueError,"Too many"):
            shared_evidence([post("a","A",0),post("b","B",1)],comparison_limit=0)

    def test_normalized_text_is_not_semantic_similarity(self):
        a=post("a","A",0,text="THE   public library opens today.")
        b=post("b","B",1,text="the public library opens today.")
        c=post("c","C",2,text="The library is open for readers now.")
        self.assertEqual(content_key(a,"text"),content_key(b,"text"))
        self.assertNotEqual(content_key(a,"text"),content_key(c,"text"))
        self.assertEqual(content_key(replace(a,text="hello"),"text"),"")

    def test_component_is_not_a_clique(self):
        self.assertEqual(connected_components([{"a":"A","b":"B"},{"a":"B","b":"C"}]),[["A","B","C"]])
        self.assertEqual(connected_components([]),[])


class ExperimentTests(unittest.TestCase):
    def test_demo_deterministic_and_gold_separate(self):
        a,t=make_demo(17)
        self.assertEqual((a,t),make_demo(17))
        self.assertNotEqual(a,make_demo(43)[0])
        self.assertEqual(set(a[0].__dict__),{"post_id","account_id","timestamp","text","url"})

    def test_default_finds_both_types_of_coordination(self):
        rows,truth=make_demo()
        found=score_pairs(shared_evidence(rows),3)
        metrics=evaluate_pairs(found,truth)
        self.assertEqual(metrics["true_positive_pairs"],21)
        self.assertEqual(metrics["false_positive_pairs"],0)
        volunteers=set(truth["groups"]["legitimate_volunteers"])
        self.assertEqual(sum({e["a"],e["b"]}<=volunteers for e in found),6)

    def test_one_object_threshold_has_news_burst_false_positives(self):
        rows,truth=make_demo()
        metrics=evaluate_pairs(score_pairs(shared_evidence(rows),1),truth)
        self.assertGreater(metrics["false_positive_pairs"],50)

    def test_empty_prediction_has_undefined_precision(self):
        _,truth=make_demo()
        metrics=evaluate_pairs([],truth)
        self.assertIsNone(metrics["precision"])
        self.assertEqual(metrics["recall"],0)

    def test_shuffle_preserves_hourly_author_counts_and_content(self):
        rows,_=make_demo()
        changed=shuffle_authors(rows,100)
        self.assertEqual(Counter((hour_bucket(p),p.account_id) for p in rows),
                         Counter((hour_bucket(p),p.account_id) for p in changed))
        self.assertEqual([(p.timestamp,p.text,p.url,p.post_id) for p in rows],
                         [(p.timestamp,p.text,p.url,p.post_id) for p in changed])
        self.assertNotEqual([p.account_id for p in rows],[p.account_id for p in changed])

    def test_null_result_is_repeatable(self):
        rows,_=make_demo()
        result=null_comparison(rows,repeats=5)
        self.assertEqual(result,null_comparison(rows,repeats=5))
        self.assertEqual(result["observed_edges"],21)
        self.assertEqual(len(result["shuffled_edge_counts"]),5)

    def test_report_does_not_invent_labels_for_imported_data(self):
        payload=build_payload([post("a","A",0)],repeats=1)
        self.assertFalse(payload["synthetic"])
        self.assertNotIn("ground_truth",payload)
        self.assertNotIn("synthetic_evaluation",payload)

    def test_offline_file_uses_lf_without_changing_source_line_breaks(self):
        payload = build_payload([post("p", "A", 0, text="First\r\nSecond\nThird")], run_references=False)
        with tempfile.TemporaryDirectory() as folder:
            data = save_report(payload, Path(folder) / "report.html").read_bytes()
        self.assertEqual(data, render_html(payload).encode("utf-8"))
        self.assertNotIn(b"\r\n", data)
        self.assertIn(b"First\\r\\nSecond\\nThird", data)

    def test_report_escapes_script_termination_and_quotes(self):
        rows=[post("a","A",0,text='</script><script>window.PWNED=true</script>')]
        payload=build_payload(rows,title='<img src=x onerror=alert(1)>',repeats=1)
        rendered=render_html(payload)
        self.assertNotIn('</script><script>window.PWNED',rendered)
        self.assertIn('\\u003c/script\\u003e',rendered)
        self.assertEqual(rendered.count('</script>'),2)
        segment=rendered.split('<script id="observatory-data" type="application/json">')[1].split('</script>')[0]
        self.assertEqual(json.loads(segment),payload)


if __name__ == "__main__":
    unittest.main()
