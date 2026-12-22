"""I AM anchors: the man's own words, kept private and verbatim.

An honestly reached, explicitly affirmed I AM statement is recorded two ways under
the single-writer lock. The statement text itself lives only in the private,
gitignored `iam/i-am.md`: his words, never paraphrased, authored, or echoed to
any log. A separate private `anchors.jsonl` holds metadata only (id, timestamp,
optional aspect/section link): the hook the later drift/cadence layer reads to see
that an anchor happened and when, without ever reading his words. Saving an anchor
writes no transaction, bumps no revision, and changes no rating, completion, or
cadence. The companion never fabricates or forces an anchor, and never supplies his
words; that boundary lives in the skill.
"""

import os
from uuid import UUID, uuid4

from .storage import StorageError, decode, encoded, utc_now

IAM_HEADER = (
    "# I AM\n\n"
    "His I AM statements, in his own words, each honestly reached and explicitly\n"
    "affirmed. Recorded by `anchor save`. Nothing here is authored, paraphrased, or\n"
    "edited by the companion; the statement text appears only in this private file.\n"
)


class AnchorError(StorageError):
    pass


def _uuid(value, field):
    try:
        if not isinstance(value, str) or str(UUID(value)) != value:
            raise ValueError()
    except (ValueError, AttributeError, TypeError):
        raise AnchorError(f"{field} must be a canonical UUID")


def _text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise AnchorError(f"{field} must be nonblank text")


def _validate(raw):
    allowed = {"id", "statement", "aspect", "section", "session_id", "producer"}
    required = {"id", "statement"}
    if not isinstance(raw, dict) or set(raw) - allowed or not required <= set(raw):
        raise AnchorError("Anchor requires id and statement")
    _uuid(raw["id"], "id")
    _text(raw["statement"], "statement")
    for field in ("aspect", "section", "producer"):
        if raw.get(field) is not None:
            _text(raw[field], field)
    if raw.get("session_id") is not None:
        _uuid(raw["session_id"], "session_id")
    return {"id": raw["id"], "statement": raw["statement"],
            "aspect": raw.get("aspect"), "section": raw.get("section"),
            "session_id": raw.get("session_id"), "producer": raw.get("producer")}


def _render_entry(entry, ts):
    marker = f"<!-- anchor:{entry['id']} -->"
    meta = []
    if entry.get("aspect"):
        meta.append(f"aspect: {entry['aspect'].strip()}")
    if entry.get("section"):
        meta.append(f"section: {entry['section'].strip()}")
    head = f"\n## {ts}  {marker}\n"
    if meta:
        head += f"\n_{'; '.join(meta)}_\n"
    # His words, verbatim, quoted line by line; quoting is structure, not a rewrite.
    quoted = "\n".join(f"> {line}" for line in entry["statement"].splitlines() or [""])
    return head + "\n" + quoted + "\n"


def save(store, raw):
    """Record one I AM statement to the private iam/i-am.md, idempotent by id.

    His words go only into iam/i-am.md. A metadata-only line (no statement text)
    is appended to anchors.jsonl. Neither write touches the transaction log, so
    brother revision, ratings, completions, and cadence are unchanged.
    """
    entry = _validate(raw)
    marker = f"<!-- anchor:{entry['id']} -->"
    with store.writer():
        iam = store.path("iam/i-am.md")
        existing = iam.read_text(encoding="utf-8") if iam.exists() else IAM_HEADER
        if marker in existing:
            return {"saved": False, "id": entry["id"]}
        ts = utc_now()
        content = existing.rstrip("\n") + "\n" + _render_entry(entry, ts)
        iam.parent.mkdir(parents=True, exist_ok=True)
        temporary = iam.with_name(f"{iam.name}.{uuid4()}.tmp")
        try:
            temporary.write_text(content, encoding="utf-8", newline="\n")
            os.replace(temporary, iam)
        finally:
            temporary.unlink(missing_ok=True)
        meta = {"kind": "anchor", "ts": ts, "id": entry["id"], "aspect": entry["aspect"],
                "section": entry["section"], "session_id": entry["session_id"],
                "producer": entry["producer"]}
        log = store.path("anchors.jsonl")
        with log.open("ab") as stream:
            stream.write(encoded(meta))
            stream.flush()
            os.fsync(stream.fileno())
        return {"saved": True, "id": entry["id"], "ts": ts}


def anchors(store):
    """Return anchor metadata for review and the drift/cadence layer.

    Metadata only: id, timestamp, and optional aspect/section links. The statement
    text is never returned here; it lives only in iam/i-am.md, read directly.
    """
    log = store.path("anchors.jsonl")
    items = [decode(line) for line in log.read_bytes().splitlines()] if log.exists() else []
    return {"count": len(items), "anchors": items}
