"""CSV decisions, provenance and exact scoped findings for the local overview."""
from hashlib import sha256
import unittest

from influence_observatory.accounts import account_bundle
from influence_observatory.quick import prepare, summarize, FULL_LIMIT, QUICK_LIMIT
from influence_observatory.quick_report import analyze


class QuickInputTests(unittest.TestCase):
    def load(self, text, *, full=False, **settings):
        raw = text.encode() if isinstance(text, str) else text
        preview, result = prepare(raw, "新しい notes.csv", settings, full=full)
        self.assertEqual(preview["source_sha256"], sha256(raw).hexdigest())
        self.assertEqual(preview["message"], "")
        self.assertIsNotNone(result)
        summary = summarize(result, preview)
        self.assertEqual(summary["posts"] + summary["excluded"] + summary["duplicates"], preview["selected"])
        return preview, result, summary

    def blocked(self, text, expected, **settings):
        raw = text.encode() if isinstance(text, str) else text
        preview, result = prepare(raw, "sample.csv", settings)
        self.assertIsNone(result)
        self.assertIn(expected, preview["message"])
        return preview

    def test_aliases_bom_delimiters_and_raw_context(self):
        for delim in (",", ";", "\t", "|"):
            with self.subTest(separator=delim):
                headings = ["ID", "Platform", "username", "Created At", "BODY", "lang", "Link",
                            "quoted_text", "quoted_speaker", "permalink", "observed_at"]
                values = ["99", "news", "z", "2026-05-09T00:10:00+01:00", '"café, "":"" 📖\r\nHello"',
                          "en", "https://x.example", "My quote.", "Ann", "https://source.example/z", "2026-12-01"]
                content = "\ufeff" + delim.join(headings) + "\r\n" + delim.join(values) + "\r\n"
                p, result, s = self.load(content)
                self.assertEqual(p["options"]["delimiter"], delim)
                self.assertEqual(p["mapping"]["text"], "BODY")
                self.assertEqual(s["days"], [dict(date="2026-05-08", count=1, ids=["news:99"])])
                r = result.records[0]
                self.assertEqual(r["text"], 'café, ":" 📖\r\nHello')
                self.assertEqual(r["origins"][0], dict(file_index=0, file="新しい notes.csv", line=3, start_line=2))
                self.assertEqual(r["metadata"]["quoted_speaker"], "Ann")
                self.assertEqual(r["metadata"]["post_type"], "quote")
                self.assertEqual(r["metadata"]["source_url"], "https://source.example/z")
                self.assertEqual(r["url"], "https://x.example")
                self.assertEqual(r["raw"]["observed_at"], "2026-12-01")
                self.assertEqual(list(r["raw"]), headings)
                self.assertEqual(result.manifest["sources"][0]["sha256"], p["source_sha256"])

    def test_ambiguous_text_and_optional_aliases(self):
        text = "body,content,username,author,date,created_at\none,two,A,B,2024-01-02,2024-04-01\n"
        p = self.blocked(text, "post text")
        self.assertEqual(p["ambiguous"]["text"], ["body", "content"])
        self.assertEqual(p["rows"][0][:2], ["one", "two"])
        p, result, s = self.load(text, mapping={"text": "content"})
        self.assertEqual(set(p["ambiguous"]), {"account_id", "timestamp"})
        self.assertEqual((s["accounts"], s["dated"], s["eligible"]), (0, 0, 0))
        self.assertEqual(result.records[0]["text"], "two")
        p, result, other = self.load(text, mapping={"text": "body", "account_id": "author"})
        self.assertNotEqual(s["run_id"], other["run_id"])
        self.assertEqual(result.records[0]["account_id"], "B")
        self.assertEqual(result.records[0]["text"], "one")
        self.blocked(text, "different column", mapping={"text": "author", "account_id": "author"})

    def test_explicit_ignore_disables_canonical_fallback(self):
        text = "account_id,body,timestamp,language,quote_of\nabc,hello,2026-01-02T12:00Z,en,x\n"
        ignore = {"account_id": "", "timestamp": "", "language": "", "quote_of": ""}
        p, result, s = self.load(text, mapping=ignore)
        self.assertEqual(p["mapping"], {"text": "body"})
        self.assertEqual(s["missing_language"], 1)
        self.assertEqual((s["dated"], s["accounts"]), (0, 0))
        self.assertNotIn("quote_of", result.records[0]["metadata"])
        self.assertEqual(result.records[0]["raw"]["account_id"], "abc")
        self.assertEqual(prepare(text.encode(), p["filename"], p["options"])[1].as_dict(), result.as_dict())

    def test_headerless_duplicate_headings_and_ambiguous_separator(self):
        p, result, _ = self.load("row one\nrow two\n", header=False, mapping={"text": "Column 1"})
        self.assertEqual([r["text"] for r in result.records], ["row one", "row two"])
        self.assertEqual(result.records[0]["origins"][0]["line"], 1)
        ambiguous = "text,text,\nfirst,second,third\n"
        self.blocked(ambiguous, "More than one")
        p, result, _ = self.load(ambiguous, mapping={"text": "text (2)"})
        self.assertEqual(p["original_headers"], ["text", "text", ""])
        self.assertEqual(result.records[0]["text"], "second")
        self.assertEqual(list(result.records[0]["raw"].values()), ["first", "second", "third"])
        self.blocked("text,body;id\nuser,a;1\n", "separators")
        self.assertEqual(self.load("text,body;id\nuser,a;1\n", delimiter=",", mapping={"text": "body;id"})[1]
                         .records[0]["text"], "a;1")

    def test_undecodable_data_needs_correction(self):
        text = "text\nCafé — west\n"
        raw = text.encode("cp1252")
        p = self.blocked(raw, "encoding")
        self.assertEqual(p["decoded_prefix"], "text\nCaf")
        self.assertEqual(self.load(raw, encoding="cp1252")[1].records[0]["text"], "Café — west")
        self.assertEqual(self.load(text.encode("utf-16"))[1].records[0]["text"], "Café — west")
        self.blocked(b"text\x00", "null bytes")
        self.blocked(text, "encoding", encoding="utf-16")

    def test_no_guessed_clock_account_or_language(self):
        _, result, s = self.load("content,observed_at\nA,2026-01-01T00:00Z\na,2026-01-02T00:00Z\n")
        self.assertEqual((s["posts"], s["accounts"], s["dated"], s["missing_language"]), (2, 0, 0, 2))
        self.assertFalse(result.posts)
        self.assertEqual(s["wording"], [dict(value="A", count=2, accounts=0, ids=s["ids"])])
        self.assertTrue(all(r["timestamp"] is None and r["account_id"] == "" for r in result.records))
        _, _, account = self.load("content,author\nA,joe\na,anna\n")
        self.assertEqual(account["wording"][0]["accounts"], 2)
        self.assertEqual(account["eligible"], 0)
        _, _, time = self.load("body,timestamp\nA,2026-05-02T00:00Z\nB,2026-05-01T01:02Z\n")
        self.assertEqual((time["dated"], time["accounts"], time["eligible"]), (2, 0, 0))
        self.assertEqual([d["date"] for d in time["days"]], ["2026-05-01", "2026-05-02"])

    def test_zone_and_format_corrections(self):
        csv = "body,date\nA,2026-05-02T02:00\nB,2026-05-01T12:00Z\nC,bad\n"
        _, _, first = self.load(csv)
        self.assertEqual((first["dated"], first["needs_timezone"], first["undated"]), (1, 1, 2))
        _, _, after = self.load(csv, timezone="Asia/Jakarta")
        self.assertNotEqual(first["run_id"], after["run_id"])
        self.assertEqual(after["days"], [dict(date="2026-05-01", count=2, ids=first["ids"][:2])])
        self.blocked(csv, "time zone", timezone="not/a/real/zone")
        self.blocked(csv, "time zone", timezone="/etc/passwd")
        self.blocked(csv, "numeric date format", date_format="%m/%d")
        civil = "text,date\nCalendar,02/03/2026\nOpening,02/03/2026 11:37\n"
        self.assertEqual(self.load(civil, timezone="UTC")[2]["dated"], 0)
        for code, date in [("dmy", "2026-03-02"), ("mdy", "2026-02-03")]:
            _, r, s = self.load(civil, date_format=code, timezone="UTC")
            self.assertEqual(s["days"][0]["date"], date)
            self.assertEqual([v["timestamp_precision"] for v in account_bundle(r)["records"]], ["day", "minute"])
            self.assertEqual(r.records[0]["raw"]["date"], "02/03/2026")
        gap = "body,date\nA,2026-03-08T02:30\nB,2026-11-01T01:30\n"
        self.assertEqual(self.load(gap, timezone="America/New_York")[2]["dated"], 0)
        unix = "text,timestamp\nHello,1576857900000\n"
        self.assertEqual(self.load(unix)[2]["dated"], 0)
        self.assertEqual(self.load(unix, date_format="epoch-ms")[2]["days"][0]["date"], "2019-12-20")

    def test_missing_ids_retain_identical_source_rows(self):
        text = "body\nClockwork\nClockwork\n"
        preview, r, s = self.load(text)
        self.assertEqual(s["duplicates"], 0)
        self.assertTrue(all(row["source_row_id"] for row in r.records))
        self.assertEqual(len(set(s["ids"])), 2)
        self.assertEqual([row["raw"] for row in r.records], [{"body": "Clockwork"}]*2)
        self.assertEqual(r.manifest["counts"]["generated_ids"], 2)
        self.assertEqual(self.load(text, full=True)[2]["ids"], s["ids"])
        self.assertEqual(self.load(text, **preview["options"])[2], s)

    def test_conflict_and_duplicate_origins(self):
        csv = ("id,body,author,date,aux\n"
               "1,News,A,2026-01-01,foo\n1,News,A,2026-01-01,foo\n"
               "2,News,B,2026-01-02,x\n2,News,B,2026-01-02,y\n"
               "3,News,B,2026-01-03,x\n4,bad width\n5,,Z,,x\n")
        _, r, s = self.load(csv)
        self.assertEqual((s["posts"], s["duplicates"], s["excluded"], s["conflicts"]), (2, 1, 4, 1))
        self.assertEqual([v["line"] for v in r.records[0]["origins"]], [2, 3])
        self.assertEqual(s["needs_timezone"], 2)
        self.assertEqual(s["wording"][0]["ids"], ["import:1", "import:3"])
        self.assertEqual(s["wording"][0]["accounts"], 2)
        self.assertEqual(next(i for i in r.issues if i["code"] == "conflicting_id")["raw"]["aux"], "y")
        self.assertEqual(next(i for i in r.issues if i["code"] == "malformed_record")["line"], 7)
        self.assertEqual(s["eligible"], 0)

    def test_link_only_and_distinct_platforms(self):
        csv = ("id,platform,account,link\n1,T,A,https://a.example/x#abc\n"
               "1,B,A,https://A.example/x?utm_source=b\n2,T,A,javascript:alert(1)\n")
        _, _, s = self.load(csv)
        self.assertEqual((s["posts"], s["accounts"], s["with_url"], s["with_text"]), (2, 2, 2, 0))
        self.assertEqual(s["links"], [dict(value="https://a.example/x", count=2, accounts=2, ids=["T:1", "B:1"])])
        self.assertEqual(s["wording"], [])
        self.assertEqual(s["excluded"], 1)

    def test_malformed_empty_and_long_values(self):
        self.blocked("", "No data")
        self.blocked("body\n", "No data")
        self.blocked("count,score\n1,4\n", "post text")
        self.blocked("text,id\n,1\n", "No usable")
        self.blocked('text\n"unclosed', "quotes")
        self.blocked("text\n" + "z"*20001, "No usable")
        p, r, _ = self.load("text\n" + "🌷"*20000)
        self.assertEqual(len(p["rows"][0][0]), 160)
        self.assertEqual(len(r.records[0]["text"]), 20000)

    def test_consistent_sample_and_refusal_to_truncate_full_run(self):
        csv = "body,username\n" + "word,A\n"*(QUICK_LIMIT-1) + "word,B\nlate,C\n"
        p, _, s = self.load(csv)
        self.assertEqual((p["selected"], p["total"], p["sampled"]), (QUICK_LIMIT, QUICK_LIMIT+1, True))
        self.assertEqual((s["accounts"], s["wording"][0]["count"]), (2, QUICK_LIMIT))
        self.assertEqual(len(p["rows"]), 5)
        full, _, deeper = self.load(csv, full=True)
        self.assertFalse(full["sampled"])
        self.assertEqual(deeper["accounts"], 3)
        self.assertEqual(s["ids"], deeper["ids"][:-1])
        self.assertNotEqual(s["run_id"], deeper["run_id"])
        preview, result = prepare(("body\n" + "a\n"*(FULL_LIMIT+1)).encode(), "x.csv", {}, full=True)
        self.assertIsNone(result)
        self.assertIn("full run", preview["message"])

    def test_empty_selection_identifies_its_scope_and_allows_a_full_retry(self):
        text = "body,id\n" + "".join(f",{i}\n" for i in range(500)) + "Fresh text,500\n"
        preview = self.blocked(text, "first 500 of 501")
        self.assertTrue(preview["offer_full"])
        _, _, summary = self.load(text, full=True, **preview["options"])
        self.assertEqual((summary["ids"], summary["excluded"]), (["import:500"], 500))
        too_large = self.blocked("body,id\n" + ",x\n"*FULL_LIMIT + "Later,y\n", "smaller file")
        self.assertNotIn("offer_full", too_large)

    def test_mapped_day_first_precision_ignores_offset_minutes(self):
        values = ["09:23-07:00", "09:23+07:00", "09:23:34.021-07:00", "09:23:34.021987Z"]
        text = "body,date\n" + "".join(f"Notice,01/02/2026 {t}\n" for t in values)
        _, result, _ = self.load(text, date_format="dmy")
        self.assertEqual([r["timestamp_precision"] for r in account_bundle(result)["records"]],
                         ["minute", "minute", "millisecond", "microsecond"])

    def test_same_effective_mapping_preserves_reviews(self):
        raw = b"body,author,username,language\nI support the park closure.,A,B,en\n"
        quick = analyze(raw, "review.csv", {})
        options = quick["preview"]["options"]
        options["mapping"].update(account_id="", post_id="", url="", timestamp="")
        deeper = analyze(raw, "review.csv", dict(options, full=True))
        self.assertEqual(quick["summary"]["run_id"], deeper["summary"]["run_id"])
        self.assertEqual(quick["run"]["analysis"]["narrative_run_id"], deeper["run"]["analysis"]["narrative_run_id"])
        options["mapping"]["account_id"] = "username"
        changed = analyze(raw, "review.csv", options)
        self.assertNotEqual(quick["run"]["analysis"]["narrative_run_id"], changed["run"]["analysis"]["narrative_run_id"])

    def test_dense_layer_refusal_leaves_honest_scoped_overview(self):
        raw = ("author,body,date\n" + "".join(f"user{i},Hello,2026-01-01T00:00Z\n" for i in range(450))).encode()
        run = analyze(raw, "crowded.csv", {})
        self.assertEqual(run["summary"]["wording"][0]["count"], 450)
        self.assertEqual(set(run["run"]["analysis"]["omitted"]), {"normalized"})
        self.assertEqual(run["run"]["analysis"]["completed_methods"], ["url"])
        with self.assertRaisesRegex(ValueError, "Too many pairs"):
            analyze(raw, "crowded.csv", {"full": True, "methods": ["normalized"]})

    def test_bad_header_and_optional_field_recovery(self):
        raw = ",,\nhello,a,invalid\nthere,b,invalid\n"
        preview = self.blocked(raw, "Choose a column")
        mapping = dict(zip(["text", "account_id", "timestamp"], preview["headers"]))
        _, r, s = self.load(raw, mapping=mapping)
        self.assertEqual((s["posts"], s["accounts"], s["dated"]), (2, 2, 0))
        self.assertEqual(r.records[0]["raw"]["Column 3"], "invalid")
        self.blocked(raw, "columns have changed", mapping={"text": "no such field"})
        h = self.blocked("text,,\nvalue,xx,yy\n", "column", mapping={"text": "typo"})
        self.assertEqual(h["rows"], [["value", "xx", "yy"]])
