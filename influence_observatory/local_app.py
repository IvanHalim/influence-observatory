"""One loopback CSV session. Only the command line can supply a filesystem path."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import signal
from socketserver import TCPServer
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Lock, Thread
from urllib.parse import parse_qs
import webbrowser


MAX_CSV = 16 * 1024 * 1024
MAX_OPTIONS = 64 * 1024
MAX_RESULT = 128 * 1024 * 1024
INPUT_LIMIT = "The CSV exceeds 16 MiB. Select a smaller file or use the expert import command."
INTERRUPTED = "Analysis stopped before it finished. Retry with fewer rows or simpler settings."
BUSY = ("reading", "analyzing")


def _json(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")


def _worker():
    """Private child protocol. Neither filenames nor settings become command arguments."""
    try:
        from .quick_report import analyze
        name, options = json.loads(sys.stdin.buffer.readline())
        result = _json(analyze(sys.stdin.buffer.read(), name, options))
        if len(result) > MAX_RESULT:
            raise ValueError("The report exceeds 128 MiB. Use fewer rows or fewer comparison methods.")
        sys.stdout.buffer.write(result)
    except ValueError as exc:
        sys.stdout.buffer.write(_json({"error": str(exc)}))
    except Exception as exc:
        sys.stdout.buffer.write(_json({"error": INTERRUPTED, "detail": type(exc).__name__}))


class Problem(Exception):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


def _read(path):
    if not path.is_file():
        raise ValueError("File unavailable. Check the path or select a readable CSV in this window.")
    with path.open("rb") as f:
        data = f.read(MAX_CSV + 1)
    if len(data) > MAX_CSV:
        raise ValueError(INPUT_LIMIT)
    return data


class Session:
    """One input, one active job and the latest fully committed run, all in memory."""

    def __init__(self):
        self.lock = Lock()
        self.current = dict(state="idle", job=0, run=None, filename="", preview=None,
                            options={}, message="", detail="")
        self.raw = self.result = self.child = self.thread = None
        self.stopping = self.closed = False

    def status(self):
        with self.lock:
            return dict(self.current)

    def completed(self, run):
        with self.lock:
            if self.result is None or run != self.current["run"]:
                raise Problem(409, "This run is unavailable. Refresh to see the latest completed analysis.")
            return self.result

    def _check(self, job):
        if self.closed or job is not None and self.current["job"] != job:
            raise Problem(409, "The session has changed. Refresh before continuing.")

    def start(self, *, name=None, raw=None, path=None, options=None, job=None):
        with self.lock:
            self._check(job)
            if self.current["state"] in BUSY:
                raise Problem(409, "Analysis is already running. Wait or cancel before starting another.")
            if name is not None:
                self.raw = raw
                self.current.update(filename=name, preview=None)
            elif self.raw is None:
                raise Problem(409, "Select a CSV first.")
            self.stopping = False
            self.current.update(job=self.current["job"] + 1, state="reading", options=options or {},
                                message="", detail="")
            self.thread = Thread(target=self._process, args=(path,), daemon=True)
            self.thread.start()
            return dict(self.current)

    def _execute(self, path):
        raw = _read(path) if path is not None else self.raw
        with self.lock:
            self.raw = raw
            request = _json([self.current["filename"], self.current["options"]]) + b"\n" + raw
        # The parent owns scratch storage so canceling during an import also
        # removes temporary copies that a terminated child cannot clean up.
        with TemporaryDirectory(prefix="observatory-session-") as directory:
            env = dict(os.environ, TMPDIR=directory, TMP=directory, TEMP=directory)
            with self.lock:
                if self.stopping:
                    return None
                self.child = subprocess.Popen(
                    [sys.executable, "-m", "influence_observatory.local_app"],
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                    cwd=Path(__file__).resolve().parents[1], env=env)
                self.current["state"] = "analyzing"
            with self.child as child:
                try:
                    out, _ = child.communicate(request, timeout=300)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.communicate()
                    raise
                if child.returncode:
                    raise RuntimeError("Interrupted worker")
                return out

    def _process(self, path):
        update = dict(state="failed", message=INTERRUPTED)
        try:
            body = self._execute(path)
            if body is not None:
                result = json.loads(body)
                if "error" in result:
                    update.update(message=result["error"], detail=result.get("detail", ""))
                elif "summary" not in result:
                    preview = result["preview"]
                    update.update(state="mapping", preview=preview, message=preview.get("message", ""))
                else:
                    update.update(state="ready", preview=result["preview"], message="")
        except OSError as exc:
            update.update(message="Cannot read the file or use temporary storage. Check access and free space, then retry.",
                          detail=type(exc).__name__)
        except ValueError as exc:
            update.update(message=str(exc))
        except Exception as exc:
            update.update(detail=type(exc).__name__)
        with self.lock:
            self.child = None
            if self.stopping:
                self.current.update(state="canceled", message="Analysis canceled. You can retry or select another file.")
            else:
                if update["state"] == "ready":
                    self.result = body
                    self.current["run"] = self.current["job"]
                self.current.update(update)

    def cancel(self, job=None, *, closing=False):
        with self.lock:
            if closing:
                self.closed = True
            else:
                self._check(job)
            if self.current["state"] not in BUSY:
                if not closing:
                    raise Problem(409, "This job has already stopped. Refresh for its latest status.")
                return
            self.stopping = True
            if self.child is not None:
                self.child.kill()
            monitor = self.thread
        monitor.join()
        return self.status()


class _Handler(BaseHTTPRequestHandler):
    timeout = 15

    def log_message(self, *args):
        # The request line includes the private session key and may include a filename.
        pass

    def _send(self, status, body, media="application/json", download=None):
        self.send_response(status)
        self.send_header("Content-Type", media + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
                         "connect-src 'self'; img-src 'self' data: blob:; frame-src 'self' data: blob:; "
                         "frame-ancestors 'none'; form-action 'none'; base-uri 'none'")
        if download:
            self.send_header("Content-Disposition", f'attachment; filename="{download}"')
        self.end_headers()
        self.wfile.write(body)

    def _route(self):
        host = self.server.host
        origin = self.headers.get_all("Origin", [])
        if (self.headers.get_all("Host") != [host]
                or origin and origin != ["http://" + host]
                or self.headers.get("Sec-Fetch-Site", "none") not in ("none", "same-origin")):
            raise Problem(403, "Use the local address printed in your terminal.")
        if self.command == "POST" and (not origin or self.headers.get_all("X-Session") != [self.server.token]):
            raise Problem(403, "This request needs the current local session.")
        path, _, query = self.path.partition("?")
        if not path.startswith(self.server.prefix):
            raise Problem(404, "Unknown session.")
        route = path[len(self.server.prefix):]
        allowed = ({"upload": {"job", "name"}, "example": {"job"}, "run": {"job"}, "cancel": {"job"}}
                   if self.command == "POST" else {"": set(), "status": set(), "result": {"run"}, "save": {"run"}})
        if route not in allowed:
            raise Problem(404, "Unknown page.")
        try:
            fields = parse_qs(query, errors="strict", strict_parsing=True, max_num_fields=2, keep_blank_values=True)
            if fields.keys() - allowed[route] or any(len(v) != 1 for v in fields.values()):
                raise ValueError
            params = {k: v[0] for k, v in fields.items()}
            for k in ("job", "run"):
                if k in params:
                    if not params[k].isdecimal() or len(params[k]) > 12:
                        raise ValueError
                    params[k] = int(params[k])
            return route, params
        except ValueError as exc:
            raise Problem(400, "Invalid request parameters.") from exc

    def _body(self, limit):
        sizes = self.headers.get_all("Content-Length", [] if limit else ["0"])
        if ("Transfer-Encoding" in self.headers or len(sizes) != 1 or not sizes[0].isdigit()
                or not sizes[0].isascii() or len(sizes[0]) > 12):
            raise Problem(400, "Provide one valid request size.")
        size = int(sizes[0])
        if size > limit:
            raise Problem(413, INPUT_LIMIT if limit == MAX_CSV else "Settings are too large for this request.")
        body = self.rfile.read(size)
        if len(body) != size:
            raise Problem(400, "Transfer interrupted. Try selecting the file again.")
        return body

    def _post(self, route, params):
        session = self.server.session
        job = params.get("job")
        if route == "upload":
            name = params.get("name", "")
            if (not name or name in (".", "..") or len(name) > 1024 or "/" in name or "\\" in name
                    or any(ord(c) < 32 for c in name)):
                raise Problem(400, "Choose a file with a plain filename.")
            return session.start(name=name, raw=self._body(MAX_CSV), job=job)
        if route == "run":
            try:
                options = json.loads(self._body(MAX_OPTIONS))
                if not isinstance(options, dict):
                    raise ValueError
                _json(options)  # Reject non-finite numbers and invalid Unicode.
            except (ValueError, RecursionError) as exc:
                raise Problem(400, "Invalid settings. Check the column selections and retry.") from exc
            return session.start(options=options, job=job)
        self._body(0)
        if route == "cancel":
            return session.cancel(job)
        from .quick_report import example
        raw, name = example()
        return session.start(name=name, raw=raw, job=job)

    def _get(self, route, params):
        from .quick_report import offline, shell
        session = self.server.session
        if route == "":
            return self._send(200, shell(self.server.token).encode("utf-8"), "text/html")
        if route == "status":
            return self._send(200, _json(session.status()))
        run = params.get("run")
        body = session.completed(run)
        if route == "result":
            return self._send(200, body)
        name = f"observatory-{self.server.download_id}-run-{run}.html"
        return self._send(200, offline(json.loads(body)).encode("utf-8"), "text/html", name)

    def _dispatch(self):
        try:
            route, params = self._route()
            if self.command == "POST":
                return self._send(200, _json(self._post(route, params)))
            return self._get(route, params)
        except Problem as exc:
            self._send(exc.code, _json({"message": str(exc)}))
        except (ConnectionError, TimeoutError):
            pass
        except Exception:
            self._send(500, _json({"message": "The local request failed. Retry or restart the application."}))

    do_GET = do_POST = _dispatch


class LocalServer(ThreadingHTTPServer):
    def server_bind(self):
        # HTTPServer normally performs a reverse lookup. The loopback literal
        # is the sole permitted host, so no resolver is needed.
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address

    def __init__(self):
        super().__init__(("127.0.0.1", 0), _Handler)
        self.host = "127.0.0.1:" + str(self.server_port)
        self.token = secrets.token_urlsafe(32)
        self.prefix = "/" + self.token + "/"
        self.url = "http://" + self.host + self.prefix
        self.download_id = secrets.token_hex(6)
        self.session = Session()

    def server_close(self):
        if hasattr(self, "session"):
            self.session.cancel(closing=True)
        super().server_close()


def _open(url):
    try:
        if webbrowser.open_new_tab(url):
            return
    except Exception:
        pass
    print("Could not open your browser. Copy the local address above into your browser.", flush=True)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="influence-observatory analyze",
                                     description="Open an optional CSV in a temporary local browser session.")
    parser.add_argument("csv", type=Path, nargs="?", help="CSV file to analyze. Omit for the file picker.")
    parser.add_argument("--no-open", action="store_true", help="Print the local address without opening a browser")
    args = parser.parse_args(argv)
    try:
        server = LocalServer()
    except OSError as exc:
        parser.exit(2, f"Could not start the loopback service. Check local network permissions and retry ({exc}).\n")
    with server:
        if args.csv is not None:
            server.session.start(name=args.csv.name, path=args.csv)
        print("Open " + server.url, flush=True)
        print("Keep this address private. Press Ctrl+C in this terminal to stop.", flush=True)
        if not args.no_open:
            Thread(target=_open, args=(server.url,), daemon=True).start()
        previous = signal.signal(signal.SIGTERM, signal.default_int_handler)
        try:
            server.serve_forever(poll_interval=0.1)
        except KeyboardInterrupt:
            print("Local session closed.", flush=True)
        finally:
            signal.signal(signal.SIGTERM, previous)


if __name__ == "__main__":
    _worker()
