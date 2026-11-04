"""Private developer feedback: a side channel that never touches brother state.

Capturing a dev note appends to a private, gitignored `feedback.jsonl` under the
same single-writer lock as brother state, but writes no transaction, bumps no
revision, and changes no formation record, session, or cadence. Publishing a
reviewed, sanitized observation appends to the committed `DEVLOG.md`; publish
never reads or copies the private note text — the sanitized content is supplied
explicitly by the human reviewer.
"""

import os
from uuid import UUID, uuid4

from . import __version__
from .catalog import REPO_ROOT
from .storage import StorageError, decode, encoded, utc_now

SEVERITIES = ("low", "medium", "high")
PRODUCERS = ("claude-code", "codex")
DEVLOG_PATH = REPO_ROOT / "companion" / "dogfood" / "DEVLOG.md"

DEVLOG_HEADER = (
    "# DEVLOG — reviewed companion observations\n\n"
    "Explicitly reviewed, sanitized system observations promoted from private dev notes\n"
    "(`dev-note publish`). Private note text and personal reflections are never auto-copied\n"
    "here; each entry is human-sanitized before publication.\n"
)


class FeedbackError(StorageError):
    pass


def _uuid(value, field):
    try:
        if not isinstance(value, str) or str(UUID(value)) != value:
            raise ValueError()
    except (ValueError, AttributeError, TypeError):
        raise FeedbackError(f"{field} must be a canonical UUID")


def _text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise FeedbackError(f"{field} must be nonblank text")


def _validate_entry(raw):
    allowed = {"id", "producer", "module", "severity", "note", "repro", "session_id"}
    required = {"id", "producer", "module", "severity", "note"}
    if not isinstance(raw, dict) or set(raw) - allowed or not required <= set(raw):
        raise FeedbackError("Dev note requires id, producer, module, severity, note")
    _uuid(raw["id"], "id")
    if raw["producer"] not in PRODUCERS:
        raise FeedbackError("producer must be claude-code or codex")
    if raw["severity"] not in SEVERITIES:
        raise FeedbackError("severity must be low, medium, or high")
    _text(raw["module"], "module")
    _text(raw["note"], "note")
    repro = raw.get("repro")
    if repro is not None:
        _text(repro, "repro")
    session_id = raw.get("session_id")
    if session_id is not None:
        _uuid(session_id, "session_id")
    return {"id": raw["id"], "producer": raw["producer"], "module": raw["module"].strip(),
            "severity": raw["severity"], "note": raw["note"], "repro": repro,
            "session_id": session_id}


def capture(store, raw):
    """Append one dev note to the private feedback log, idempotent by its id.

    Holds the single-writer lock so a note never races a brother transaction, but
    writes nothing in the transaction log: brother state and cadence are untouched.
    """
    entry = _validate_entry(raw)
    with store.writer():
        log = store.path("feedback.jsonl")
        lines = log.read_bytes().splitlines() if log.exists() else []
        for line in lines:
            if decode(line).get("id") == entry["id"]:
                return {"captured": False, "id": entry["id"], "count": len(lines)}
        record = {"kind": "devnote", "ts": utc_now(), "runtime": __version__, **entry}
        with log.open("ab") as stream:
            stream.write(encoded(record))
            stream.flush()
            os.fsync(stream.fileno())
        return {"captured": True, "id": entry["id"], "count": len(lines) + 1}


def entries(store):
    """Read the private feedback log for human review before publication."""
    log = store.path("feedback.jsonl")
    items = [decode(line) for line in log.read_bytes().splitlines()] if log.exists() else []
    return {"count": len(items), "entries": items}


def _validate_publication(raw):
    allowed = {"id", "title", "body", "severity", "module", "source_ref"}
    if not isinstance(raw, dict) or set(raw) - allowed or not {"id", "title", "body"} <= set(raw):
        raise FeedbackError("Publication requires id, title, body")
    _uuid(raw["id"], "id")
    _text(raw["title"], "title")
    _text(raw["body"], "body")
    if raw.get("severity") is not None and raw["severity"] not in SEVERITIES:
        raise FeedbackError("severity must be low, medium, or high")
    if raw.get("module") is not None:
        _text(raw["module"], "module")
    if raw.get("source_ref") is not None:
        _uuid(raw["source_ref"], "source_ref")
    return raw


def publish(raw):
    """Append one human-sanitized observation to the committed DEVLOG.md.

    Idempotent by publication id. It writes only the supplied sanitized title/body
    and optional metadata; it never reads the private feedback log.
    """
    entry = _validate_publication(raw)
    marker = f"<!-- devlog:{entry['id']} -->"
    existing = DEVLOG_PATH.read_text(encoding="utf-8") if DEVLOG_PATH.exists() else DEVLOG_HEADER
    devlog_rel = "companion/dogfood/DEVLOG.md"
    if marker in existing:
        return {"published": False, "id": entry["id"], "devlog": devlog_rel}
    meta = []
    if entry.get("module"):
        meta.append(f"module: {entry['module'].strip()}")
    if entry.get("severity"):
        meta.append(f"severity: {entry['severity']}")
    if entry.get("source_ref"):
        meta.append(f"source: {entry['source_ref']}")
    byline = utc_now() + (f" — {'; '.join(meta)}" if meta else "")
    section = f"\n## {entry['title'].strip()}  {marker}\n\n_{byline}_\n\n{entry['body'].strip()}\n"
    content = existing.rstrip("\n") + "\n" + section
    temporary = DEVLOG_PATH.with_name(f"{DEVLOG_PATH.name}.{uuid4()}.tmp")
    try:
        temporary.write_text(content, encoding="utf-8", newline="\n")
        os.replace(temporary, DEVLOG_PATH)
    finally:
        temporary.unlink(missing_ok=True)
    return {"published": True, "id": entry["id"], "devlog": devlog_rel}
