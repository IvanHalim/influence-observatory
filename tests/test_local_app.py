"""The local CSV app, including its real loopback and isolated worker paths."""

from contextlib import redirect_stdout
from http.client import HTTPConnection
from io import StringIO
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event, Thread
import time
import unittest
from unittest.mock import patch
from urllib.parse import quote, urlsplit

from influence_observatory.local_app import MAX_CSV, MAX_OPTIONS, LocalServer, Problem, Session, _open


ROOT = Path(__file__).resolve().parents[1]
CSV = 'body,username,date\n"Fête 🌻\n</script>",river,2026-05-01T12:00:00Z\n'.encode()


class SessionTests(unittest.TestCase):
    def setUp(self):
        self.session = Session()
        self.addCleanup(self.session.cancel, closing=True)

    def finish(self, expected="ready"):
        self.session.thread.join(20)
        status = self.session.status()
        self.assertEqual(status["state"], expected, status)
        return status

    def test_failed_rerun_preserves_prior_output_and_new_choices(self):
        s = self.session
        s.start(raw=CSV, name="user.csv")
        saved = self.finish()
        body = s.completed(saved["run"])
        bad = {"full": True, "methods": ["unsupported"]}
        s.start(job=saved["job"], options=bad)
        failed = self.finish("failed")
        self.assertEqual(failed["options"], bad)
        self.assertEqual(failed["preview"], saved["preview"])
        self.assertNotIn("Traceback", failed["message"])
        self.assertIs(s.completed(saved["run"]), body)
        with self.assertRaises(Problem):
            s.start(job=saved["job"])
        s.start(job=failed["job"], options={"full": True, "references": False})
        rerun = self.finish()
        self.assertNotEqual(rerun["run"], saved["run"])
        with self.assertRaises(Problem):
            s.completed(saved["run"])

    def test_cancellation_terminates_worker_cleans_scratch_and_permits_retry(self):
        s = self.session
        created = Event()
        started = {}
        popen = subprocess.Popen

        def slow_worker(cmd, **kwargs):
            started["dir"] = Path(kwargs["env"]["TMPDIR"])
            started["proc"] = popen([sys.executable, "-c", "import time; time.sleep(30)"], **kwargs)
            created.set()
            return started["proc"]

        with patch("influence_observatory.local_app.subprocess.Popen", side_effect=slow_worker):
            job = s.start(raw=CSV, name="market.csv")
            self.assertTrue(created.wait(5))
            self.assertEqual(s.status()["state"], "analyzing")
            with self.assertRaises(Problem):
                s.start(job=job["job"])
            with self.assertRaises(Problem):
                s.cancel(job=job["job"]-1)
            stopped = s.cancel(job=job["job"])
            self.assertEqual(stopped["state"], "canceled")
            self.assertIsNone(stopped["run"])
            self.assertIsNotNone(started["proc"].poll())
            self.assertFalse(started["dir"].exists())
        s.start(job=stopped["job"])
        self.finish()

    def test_bad_input_and_unwritable_scratch_are_retryable(self):
        s = self.session
        with TemporaryDirectory() as folder:
            s.start(name="missing.csv", path=Path(folder) / "missing.csv")
            msg = self.finish("failed")["message"]
            self.assertIn("select", msg.lower())
            self.assertNotIn(folder, msg)
            with patch("influence_observatory.local_app.TemporaryDirectory", side_effect=PermissionError()):
                s.start(raw=CSV, name="accessible.csv")
                self.assertIn("storage", self.finish("failed")["message"])
            s.start()
            self.finish()

    def test_browser_failure_gives_actionable_guidance(self):
        for failure in (lambda url: False, OSError("No display")):
            with patch("webbrowser.open_new_tab", side_effect=failure), redirect_stdout(StringIO()) as out:
                _open("http://127.0.0.1:1/private/")
                self.assertIn("local address", out.getvalue())


class LocalHTTPTests(unittest.TestCase):
    def setUp(self):
        try:
            self.server = LocalServer()
        except PermissionError:
            self.skipTest("This environment forbids binding loopback HTTP sockets.")
        self.addCleanup(self.server.server_close)
        self.session = self.server.session
        thread = Thread(target=self.server.serve_forever, args=(0.02,), daemon=True)
        thread.start()
        self.addCleanup(thread.join, 5)
        self.addCleanup(self.server.shutdown)

    def request(self, route, *, body=None, headers=None, code=200):
        s = self.server
        path = route if route.startswith("/") else s.prefix + route
        conn = HTTPConnection(s.host, timeout=5)
        h = {"Origin": "http://" + s.host, "X-Session": s.token} if body is not None else {}
        try:
            conn.request("GET" if body is None else "POST", path, body=body, headers={**h, **(headers or {})})
            response = conn.getresponse()
            raw = response.read()
            self.assertEqual(response.status, code, raw[:200])
            self.assertIsNone(response.getheader("Access-Control-Allow-Origin"))
            self.assertEqual(response.getheader("Cache-Control"), "no-store")
            return raw if "text/html" in response.getheader("Content-Type") else json.loads(raw), response
        finally:
            conn.close()

    def test_loopback_only_ephemeral_port_and_request_boundaries(self):
        self.assertEqual(self.server.server_address[0], "127.0.0.1")
        with patch("socket.getfqdn", side_effect=AssertionError("unexpected hostname lookup")), LocalServer() as other:
            self.assertNotEqual(self.server.server_port, other.server_port)
            self.assertNotEqual(self.server.token, other.token)
            self.request(other.prefix + "status", code=404)
        for route in ["/", "/status", "../README.md", "file", "foo.csv", "%2e%2e/anything"]:
            self.request(route, code=404)
        self.request("status?path=README.md", code=400)
        self.request("status", headers={"Host": "other.invalid"}, code=403)
        self.request("status", headers={"Sec-Fetch-Site": "cross-site"}, code=403)
        for bad in [{"Origin": "https://other.invalid"}, {"Origin": "null"}, {"X-Session": "invalid"}]:
            self.request("example", body=b"", headers=bad, code=403)
        self.request("upload?name=..%2Fexample.csv", body=b"abc", code=400)
        self.request("upload?name=too-big.csv", headers={"Content-Length": str(MAX_CSV+1)}, body=b"", code=413)
        self.request("run", body=b" " * (MAX_OPTIONS+1), code=413)
        for invalid in [b"[1]", b"{", b'{"n":NaN}']:
            self.request("run", body=invalid, code=400)
        self.request("run", body=b"{}", code=409)
        self.assertEqual(self.session.status()["state"], "idle")

    def test_refresh_mapping_correction_and_self_contained_save(self):
        page, headers = self.request("")
        self.assertIn(self.server.token.encode(), page)
        self.assertIn("connect-src 'self'", headers.getheader("Content-Security-Policy"))
        self.assertEqual(headers.getheader("Referrer-Policy"), "no-referrer")
        name = "résumé <b> & 雪.csv"
        raw = b'body,text\n"quoted","</script>"\n'
        first, _ = self.request("upload?name=" + quote(name), body=raw)
        self.assertEqual(first["state"], "reading")
        self.session.thread.join(10)
        self.request("")
        preview, _ = self.request("status")
        self.assertEqual(preview["state"], "mapping")
        self.assertEqual(preview["filename"], name)
        self.assertEqual(preview["preview"]["ambiguous"]["text"], ["body", "text"])
        self.request("run?job=0", body=b"{}", code=409)
        self.request("run?job=1", body=b'{"mapping":{"text":"text"}}')
        self.session.thread.join(10)
        done, _ = self.request("status")
        self.assertEqual(done["state"], "ready", done)
        self.request("result?run=1", code=409)
        self.request("save", code=409)
        report, _ = self.request("result?run=2")
        self.assertEqual(report["summary"]["posts"], 1)
        self.assertEqual(report["preview"]["filename"], name)
        offline, headers = self.request("save?run=2")
        self.assertNotIn(self.server.token.encode(), offline)
        self.assertNotIn(name.encode(), offline)  # HTML control characters are escaped.
        self.assertIn(b"overview-data", offline)
        self.assertRegex(headers.getheader("Content-Disposition"), r'^attachment; filename="observatory-[a-f0-9]{12}-run-2.html"$')
        self.request("example?job=2", body=b"")
        self.session.thread.join(10)
        self.assertTrue(self.request("result?run=3")[0]["run"]["fictional"])

    def test_module_entry_with_only_python_runtime(self):
        with TemporaryDirectory() as root:
            path = Path(root) / "café and 雪.csv"
            path.write_bytes(CSV)
            proc = subprocess.Popen([sys.executable, "-m", "influence_observatory", "analyze", str(path), "--no-open"],
                                    cwd=ROOT, env=dict(os.environ, PATH="", NODE_PATH=""), stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, text=True, encoding="utf-8")
            try:
                line = proc.stdout.readline()
                self.assertTrue(line.startswith("Open http://127.0.0.1:"), line)
                self.assertIn("Ctrl+C", proc.stdout.readline())
                url = urlsplit(line.split()[1])
                for _ in range(100):
                    conn = HTTPConnection(url.netloc, timeout=5)
                    try:
                        conn.request("GET", url.path + "status")
                        status = json.loads(conn.getresponse().read())
                    finally:
                        conn.close()
                    if status["state"] not in ("reading", "analyzing"):
                        break
                    time.sleep(.05)
                self.assertEqual(status["state"], "ready", status)
                self.assertEqual(status["filename"], path.name)
                self.assertEqual(status["preview"]["mapping"]["account_id"], "username")
                self.assertEqual(path.read_bytes(), CSV)
            finally:
                if proc.poll() is None:
                    if os.name == "posix":
                        proc.send_signal(signal.SIGINT)
                    else:
                        proc.terminate()
                _, errors = proc.communicate(timeout=10)
            self.assertNotIn(url.path, errors)
            if os.name == "posix":
                self.assertEqual(proc.returncode, 0, errors)

    @unittest.skipUnless(os.name == "posix", "Terminal SIGINT semantics")
    def test_terminal_interrupt_during_analysis_removes_scratch(self):
        with TemporaryDirectory() as root:
            folder = Path(root)
            path = folder / "many rows.csv"
            path.write_bytes(b"text\n" + b"Fictional post\n" * 500000)
            proc = subprocess.Popen([sys.executable, "-m", "influence_observatory", "analyze", str(path), "--no-open"],
                                    cwd=ROOT, env=dict(os.environ, TMPDIR=root, TEMP=root, TMP=root),
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
            try:
                url = urlsplit(proc.stdout.readline().split()[1])
                for _ in range(200):
                    conn = HTTPConnection(url.netloc, timeout=5)
                    try:
                        conn.request("GET", url.path + "status")
                        status = json.loads(conn.getresponse().read())
                    finally:
                        conn.close()
                    if status["state"] == "analyzing":
                        break
                    time.sleep(.005)
                self.assertEqual(status["state"], "analyzing")
                self.assertTrue(list(folder.glob("observatory-session-*")))
            finally:
                proc.send_signal(signal.SIGINT)
                _, errors = proc.communicate(timeout=10)
            self.assertEqual(proc.returncode, 0, errors)
            self.assertEqual(list(folder.iterdir()), [path])
