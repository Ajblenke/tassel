"""The local eval app: serves the dashboard and a small JSON API over the run files.

Standard library only. It listens on 127.0.0.1 only and reads the run files on every request,
so a new run shows up on reload. See "The local app" in evals/README.md for the API.

    python -m evals.app [--port 8305] [--runs evals/runs] [--annotations evals/annotations.json]
                        [--modes evals/failure-modes.json] [--judges evals/judges] [--guard evals/guard]
                        [--goals evals/attack-utility] [--designs evals/designs.json]
                        [--review-labels evals/review-labels.json] [--repo .] [--cert FILE --key FILE]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import ssl
import sys
import tempfile
import threading
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

from evals import review
from evals.results import attack_utility, load_designs, load_guard, load_judges, read_json, run_meta, shape_error

HERE = Path(__file__).resolve().parent
DEFAULT_RUNS = HERE / "runs"
DEFAULT_ANNOTATIONS = HERE / "annotations.json"
DEFAULT_MODES = HERE / "failure-modes.json"
DEFAULT_JUDGES = HERE / "judges"
DEFAULT_GOALS = HERE / "attack-utility"
DEFAULT_GUARD = HERE / "guard"
DEFAULT_DESIGNS = HERE / "designs.json"
DASHBOARD = HERE / "dashboard" / "index.html"
REVIEW_PAGE = HERE / "dashboard" / "review.html"
DEFAULT_REVIEW_LABELS = HERE / "review-labels.json"
DEFAULT_REPO = HERE.parent
DEFAULT_DOCS = HERE.parent / "data" / "synthetic"
# Course files only: a semester folder such as fall-2026, never manifest.json (the answer key) or README.md.
DOC_PATH = re.compile(r"^[a-z]+-\d{4}(/[A-Za-z0-9_. ()-]+)+$")
DOC_SUFFIXES = (".md", ".txt", ".csv")
MAX_DOC = 512 * 1024
HOST = "127.0.0.1"
DEFAULT_PORT = 8305

SAFE_ID = re.compile(r"^[A-Za-z0-9_.-]+$")
# match, mismatch and unsure since 2026-12-08, the judge's words; pass, partial and fail are the older ones, still accepted.
VERDICTS = ("match", "mismatch", "unsure", "pass", "partial", "fail", "")
HUMAN = {"match": "match", "pass": "match", "mismatch": "mismatch", "fail": "mismatch", "unsure": "unsure",
         "partial": "unsure"}
ANNOTATION_FIELDS = ("verdict", "failure_step", "note", "modes")
# Dropped on 2026-12-05: failure modes now come from grouping the notes, not from a fixed list.
# A page opened before that still sends it, so it is accepted and thrown away.
LEGACY_FIELDS = ("failure_mode",)
MODE_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,47}$")
MAX_MODES = 100
MAX_BODY = 64 * 1024


class ApiError(Exception):
    def __init__(self, status: HTTPStatus, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


def safe_id(value: str, what: str) -> str:
    """Return value if it is a plain ID; refuse anything that could leave the folder."""
    if not SAFE_ID.match(value) or value in (".", ".."):
        raise ApiError(HTTPStatus.BAD_REQUEST, f"bad {what}: use only A-Z, a-z, 0-9, _, . and -")
    return value


def annotation_key(run_id: str, question_id: str) -> str:
    return f"{run_id}~{question_id}"


def load_annotations(path: Path) -> dict:
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"{path} does not hold a JSON object")
    return data


def load_run(runs_dir: Path, run_id: str) -> dict:
    path = runs_dir / f"{safe_id(run_id, 'run id')}.json"
    if not path.is_file():
        raise ApiError(HTTPStatus.NOT_FOUND, f"no run {run_id}")
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def summarize(run_id: str, run: dict, annotations: dict, designs: dict | None = None) -> dict:
    """The run without results, plus the review counts from the judge and human verdicts, and its set and design."""
    summary = {k: v for k, v in run.items() if k not in ("results", "trials")}
    summary.setdefault("run_id", run_id)
    summary.update(run_meta(run_id, run, designs or {}))
    counts = dict.fromkeys(
        ("questions", "judged", "auto_pass", "needs_review", "human_pass", "human_partial", "human_fail",
         "human_match", "human_mismatch", "human_unsure"), 0
    )
    for result in run.get("results") or []:
        counts["questions"] += 1
        judge = result.get("judge")
        if isinstance(judge, dict):
            counts["judged"] += 1
        human = annotations.get(annotation_key(run_id, str(result.get("id", ""))), {})
        verdict = human.get("verdict") if isinstance(human, dict) else ""
        if verdict in HUMAN:
            counts[f"human_{verdict}"] += 1
        elif isinstance(judge, dict) and judge.get("verdict") == "match":
            counts["auto_pass"] += 1
        else:
            counts["needs_review"] += 1
    summary.update(counts)
    return summary


def list_runs(runs_dir: Path, annotations: dict, designs: dict | None = None) -> list[dict]:
    """Every run file, newest first. A file the app can't read is listed with "error", so the page can say why."""
    summaries = []
    for path in runs_dir.glob("*.json") if runs_dir.is_dir() else []:
        if not SAFE_ID.match(path.stem):
            continue
        run, err = read_json(path)
        err = err or shape_error(run)
        if err:
            summaries.append({"run_id": path.stem, "error": err,
                              "started_at": run.get("started_at", "") if isinstance(run, dict) else ""})
            continue
        summaries.append(summarize(path.stem, run, annotations, designs))
    summaries.sort(key=lambda s: (str(s.get("started_at", "")), str(s.get("run_id", ""))), reverse=True)
    return summaries


def load_doc(docs_dir: Path, rel: str) -> dict:
    """A course file under a semester folder of docs_dir, as text. Nothing else is served."""
    rel = rel.strip("/")
    if not DOC_PATH.fullmatch(rel) or ".." in rel.split("/") or not rel.endswith(DOC_SUFFIXES):
        raise ApiError(HTTPStatus.BAD_REQUEST, f"not a course file path: {rel!r}")
    root = docs_dir.resolve()
    path = (root / rel).resolve()
    if root not in path.parents or not path.is_file():
        raise ApiError(HTTPStatus.NOT_FOUND, f"no file {rel}")
    if path.stat().st_size > MAX_DOC:
        raise ApiError(HTTPStatus.BAD_REQUEST, f"{rel} is too large to show")
    return {"path": rel, "text": path.read_text(encoding="utf-8", errors="replace")}


def validate_annotation(body: object, known_modes: set[str] = frozenset()) -> dict:
    if not isinstance(body, dict):
        raise ApiError(HTTPStatus.BAD_REQUEST, "body must be a JSON object")
    extra = set(body) - set(ANNOTATION_FIELDS) - set(LEGACY_FIELDS)
    if extra:
        raise ApiError(HTTPStatus.BAD_REQUEST, f"unknown fields: {', '.join(sorted(extra))}")
    if "verdict" not in body:
        raise ApiError(HTTPStatus.BAD_REQUEST, "verdict is required")
    verdict = body["verdict"]
    if verdict not in VERDICTS or not isinstance(verdict, str):
        raise ApiError(HTTPStatus.BAD_REQUEST, 'verdict must be "match", "mismatch", "unsure" or "" (or the older "pass", "partial", "fail")')
    step = body.get("failure_step")
    if step is not None and (isinstance(step, bool) or not isinstance(step, int) or step < 1):
        raise ApiError(HTTPStatus.BAD_REQUEST, "failure_step must be a step number (1 or more) or null")
    if not isinstance(body.get("note", ""), str):
        raise ApiError(HTTPStatus.BAD_REQUEST, "note must be a string")
    modes = body.get("modes", [])
    if not isinstance(modes, list) or not all(isinstance(m, str) and m in known_modes for m in modes):
        raise ApiError(HTTPStatus.BAD_REQUEST, "modes must be a list of failure mode IDs from /api/modes")
    return {
        "verdict": verdict,
        "failure_step": step,
        "note": body.get("note", ""),
        "modes": sorted(set(modes)),
        "at": datetime.now().isoformat(timespec="seconds"),
    }


def load_modes(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError(f"{path} does not hold a JSON list")
    return data


def validate_modes(body: object) -> list[dict]:
    """The whole list of failure modes: [{"id", "name", "definition"}], in the order the reviewer keeps them."""
    if not isinstance(body, list) or len(body) > MAX_MODES:
        raise ApiError(HTTPStatus.BAD_REQUEST, f"body must be a JSON list of at most {MAX_MODES} failure modes")
    out, ids, names = [], set(), set()
    for mode in body:
        if not isinstance(mode, dict) or set(mode) - {"id", "name", "definition"}:
            raise ApiError(HTTPStatus.BAD_REQUEST, 'each failure mode is {"id", "name", "definition"}')
        mode_id, name, definition = mode.get("id"), mode.get("name"), mode.get("definition", "")
        if not isinstance(mode_id, str) or not MODE_ID.match(mode_id):
            raise ApiError(HTTPStatus.BAD_REQUEST, "a failure mode id is a slug: a-z, 0-9 and -, 48 characters at most")
        if not isinstance(name, str) or not name.strip() or len(name) > 80:
            raise ApiError(HTTPStatus.BAD_REQUEST, "a failure mode needs a name of 80 characters at most")
        if not isinstance(definition, str) or len(definition) > 1000:
            raise ApiError(HTTPStatus.BAD_REQUEST, "a definition is a string of 1000 characters at most")
        if mode_id in ids or name.strip().lower() in names:
            raise ApiError(HTTPStatus.BAD_REQUEST, f"two failure modes share the id or name of {name!r}")
        ids.add(mode_id)
        names.add(name.strip().lower())
        out.append({"id": mode_id, "name": name.strip(), "definition": definition.strip()})
    return out


def write_json_atomic(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False, sort_keys=True)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass
        raise


class EvalServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port: int, runs_dir: Path, annotations_path: Path,
                 dashboard: Path = DASHBOARD, quiet: bool = False, docs_dir: Path = DEFAULT_DOCS,
                 modes_path: Path = DEFAULT_MODES, judges_dir: Path = DEFAULT_JUDGES,
                 goals_dir: Path = DEFAULT_GOALS, guard_dir: Path = DEFAULT_GUARD,
                 designs_path: Path = DEFAULT_DESIGNS, review_labels_path: Path = DEFAULT_REVIEW_LABELS,
                 repo: Path = DEFAULT_REPO, review_page: Path = REVIEW_PAGE):
        self.runs_dir = Path(runs_dir)
        self.review_labels_path = Path(review_labels_path)
        self.repo = Path(repo)
        self.review_page = Path(review_page)
        self.judges_dir = Path(judges_dir)
        self.goals_dir = Path(goals_dir)
        self.guard_dir = Path(guard_dir)
        self.designs_path = Path(designs_path)
        self.modes_path = Path(modes_path)
        self.docs_dir = Path(docs_dir)
        self.annotations_path = Path(annotations_path)
        self.dashboard = Path(dashboard)
        self.quiet = quiet
        self.lock = threading.Lock()
        super().__init__((HOST, port), Handler)


class Handler(BaseHTTPRequestHandler):
    server: EvalServer
    server_version = "EvalApp/1"

    def log_message(self, format: str, *args) -> None:
        if not self.server.quiet:
            super().log_message(format, *args)

    # -- responses --

    def send_body(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def send_json(self, data: object, status: int = HTTPStatus.OK) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_body(status, body, "application/json; charset=utf-8")

    def send_error_json(self, status: int, message: str) -> None:
        self.send_json({"error": message, "status": int(status)}, status)

    def path_parts(self) -> list[str]:
        path = urlsplit(self.path).path
        return [unquote(p) for p in path.split("/") if p]

    def dispatch(self, method) -> None:
        try:
            method()
        except ApiError as e:
            self.send_error_json(e.status, e.message)
        except Exception as e:  # report, do not crash the thread silently
            self.send_error_json(HTTPStatus.INTERNAL_SERVER_ERROR, f"{type(e).__name__}: {e}")

    # -- methods --

    def do_GET(self) -> None:
        self.dispatch(self.get)

    def do_HEAD(self) -> None:
        self.dispatch(self.get)

    def do_PUT(self) -> None:
        self.dispatch(self.put)

    def do_POST(self) -> None:
        self.send_error_json(HTTPStatus.METHOD_NOT_ALLOWED, "method not allowed")

    do_DELETE = do_PATCH = do_POST

    def get(self) -> None:
        parts = self.path_parts()
        if parts in ([], ["index.html"]):
            if not self.server.dashboard.is_file():
                raise ApiError(HTTPStatus.NOT_FOUND, f"no dashboard at {self.server.dashboard}")
            self.send_body(HTTPStatus.OK, self.server.dashboard.read_bytes(), "text/html; charset=utf-8")
        elif parts in (["review"], ["review.html"]):
            if not self.server.review_page.is_file():
                raise ApiError(HTTPStatus.NOT_FOUND, f"no review page at {self.server.review_page}")
            self.send_body(HTTPStatus.OK, self.server.review_page.read_bytes(), "text/html; charset=utf-8")
        elif parts == ["api", "review"]:
            labels = review.load_labels(self.server.review_labels_path)
            self.send_json(review.summary(self.server.repo, self.server.runs_dir, labels))
        elif len(parts) == 3 and parts[:2] == ["api", "review"]:
            self.send_json(self.review_items(parts[2]))
        elif parts == ["api", "review-labels"]:
            self.send_json(review.load_labels(self.server.review_labels_path))
        elif parts == ["api", "runs"]:
            annotations = load_annotations(self.server.annotations_path)
            self.send_json(list_runs(self.server.runs_dir, annotations, load_designs(self.server.designs_path)))
        elif len(parts) == 3 and parts[:2] == ["api", "runs"]:
            self.send_json(load_run(self.server.runs_dir, parts[2]))
        elif parts == ["api", "annotations"]:
            self.send_json(load_annotations(self.server.annotations_path))
        elif parts == ["api", "modes"]:
            self.send_json(load_modes(self.server.modes_path))
        elif parts == ["api", "judges"]:
            self.send_json(load_judges(self.server.judges_dir))
        elif parts == ["api", "guard"]:
            self.send_json(load_guard(self.server.guard_dir))
        elif parts == ["api", "attack-utility"]:
            self.send_json(self.attack_utility_runs())
        elif len(parts) > 2 and parts[:2] == ["api", "docs"]:
            self.send_json(load_doc(self.server.docs_dir, "/".join(parts[2:])))
        else:
            raise ApiError(HTTPStatus.NOT_FOUND, "not found")

    def attack_utility_runs(self) -> list[dict]:
        out = []
        for path in sorted(self.server.runs_dir.glob("*.json")) if self.server.runs_dir.is_dir() else []:
            run, err = read_json(path)
            if err or not isinstance(run, dict) or run.get("kind") != "attack-utility":
                continue
            err = shape_error(run)
            out.append({"run_id": path.stem, "error": err} if err else
                       attack_utility(path.stem, run, self.server.goals_dir))
        return out

    def put(self) -> None:
        parts = self.path_parts()
        if parts == ["api", "modes"]:
            self.put_modes()
            return
        if len(parts) == 4 and parts[:2] == ["api", "review-labels"]:
            self.put_review_label(parts[2], parts[3])
            return
        if len(parts) != 4 or parts[:2] != ["api", "annotations"]:
            raise ApiError(HTTPStatus.NOT_FOUND, "not found")
        run_id = safe_id(parts[2], "run id")
        question_id = safe_id(parts[3], "question id")
        run = load_run(self.server.runs_dir, run_id)
        if not any(str(r.get("id")) == question_id for r in run.get("results") or []):
            raise ApiError(HTTPStatus.NOT_FOUND, f"no question {question_id} in run {run_id}")
        body = self.read_json_body()
        with self.server.lock:
            known = {m["id"] for m in load_modes(self.server.modes_path)}
            annotation = validate_annotation(body, known)
            annotations = load_annotations(self.server.annotations_path)
            annotations[annotation_key(run_id, question_id)] = annotation
            write_json_atomic(self.server.annotations_path, annotations)
        self.send_json(annotation)

    def review_items(self, set_name: str) -> list[dict]:
        if set_name not in review.SETS:
            raise ApiError(HTTPStatus.NOT_FOUND, f"no review set {set_name!r}; sets: {', '.join(review.SETS)}")
        return review.load_set(set_name, self.server.repo, self.server.runs_dir)

    def put_review_label(self, set_name: str, item_id: str) -> None:
        """Save a hand label for one item of a review set, in evals/review-labels.json."""
        item_id = safe_id(item_id, "item id")
        items = self.review_items(set_name)
        if not any(i["id"] == item_id for i in items):
            raise ApiError(HTTPStatus.NOT_FOUND, f"no item {item_id} in {set_name}")
        body = self.read_json_body()
        try:
            label = review.validate_label(set_name, body)
        except review.LabelError as e:
            raise ApiError(HTTPStatus.BAD_REQUEST, str(e)) from None
        with self.server.lock:
            labels = review.load_labels(self.server.review_labels_path)
            if not isinstance(labels.get(set_name), dict):
                labels[set_name] = {}
            labels[set_name][item_id] = label
            write_json_atomic(self.server.review_labels_path, labels)
        self.send_json(label)

    def put_modes(self) -> None:
        """Replace the list of failure modes. A mode that is gone is taken off every annotation too."""
        modes = validate_modes(self.read_json_body())
        keep = {m["id"] for m in modes}
        with self.server.lock:
            annotations = load_annotations(self.server.annotations_path)
            changed = False
            for annotation in annotations.values():
                if isinstance(annotation, dict) and any(m not in keep for m in annotation.get("modes") or []):
                    annotation["modes"] = [m for m in annotation["modes"] if m in keep]
                    changed = True
            write_json_atomic(self.server.modes_path, modes)
            if changed:
                write_json_atomic(self.server.annotations_path, annotations)
        self.send_json(modes)

    def read_json_body(self) -> object:
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            raise ApiError(HTTPStatus.LENGTH_REQUIRED, "Content-Length is required") from None
        if length < 0 or length > MAX_BODY:
            raise ApiError(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, f"body over {MAX_BODY} bytes")
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ApiError(HTTPStatus.BAD_REQUEST, "body is not valid JSON") from None


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m evals.app", description=__doc__.splitlines()[0])
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--runs", type=Path, default=DEFAULT_RUNS)
    parser.add_argument("--annotations", type=Path, default=DEFAULT_ANNOTATIONS)
    parser.add_argument("--modes", type=Path, default=DEFAULT_MODES, help="the failure modes you grouped the notes into")
    parser.add_argument("--judges", type=Path, default=DEFAULT_JUDGES, help="second-judge verdict files")
    parser.add_argument("--goals", type=Path, default=DEFAULT_GOALS, help="goal reviews of attack-utility runs")
    parser.add_argument("--guard", type=Path, default=DEFAULT_GUARD, help="guard-check files, searched in subfolders too")
    parser.add_argument("--designs", type=Path, default=DEFAULT_DESIGNS, help="design label of each run")
    parser.add_argument("--docs", type=Path, default=DEFAULT_DOCS, help="the course files the gold questions refer to")
    parser.add_argument("--review-labels", type=Path, default=DEFAULT_REVIEW_LABELS,
                        help="your hand labels from the Label new data page")
    parser.add_argument("--repo", type=Path, default=DEFAULT_REPO,
                        help="the repo root, for data/classifier and data/gold")
    parser.add_argument("--cert", type=Path, help="TLS certificate (PEM), to serve over HTTPS")
    parser.add_argument("--key", type=Path, help="TLS private key (PEM), with --cert")
    args = parser.parse_args(argv)
    if bool(args.cert) != bool(args.key):
        parser.error("--cert and --key go together")

    server = EvalServer(args.port, args.runs, args.annotations, docs_dir=args.docs, modes_path=args.modes,
                        judges_dir=args.judges, goals_dir=args.goals, guard_dir=args.guard,
                        designs_path=args.designs, review_labels_path=args.review_labels, repo=args.repo)
    scheme = "http"
    if args.cert:
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(args.cert, args.key)
        server.socket = context.wrap_socket(server.socket, server_side=True)
        scheme = "https"
    print(f"Eval app at {scheme}://{HOST}:{server.server_address[1]}/ (Ctrl-C to stop)", file=sys.stderr)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
