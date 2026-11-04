"""Resume-digest automation: carry the conversational thread across a stretch.

A walk is broken into bounded stretches (hand off at ~50% context, before synthesis
drifts). Durable state already persists; what does not survive a session is the thread
-- the live synthesis, where the man is, his own language for it. This module writes the
private resume digest that carries it, and the next-session launch prompt.

The digest's thread content is authored by the companion from the man's own words and
supplied as input; this module never invents it. The checkpoint facts (next section,
seals, discoveries, anchors, stance) are derived from saved state and stamped in, so a
resumed session always relocates him correctly. Output is private markdown under the
state dir's `handoff/` -- never the repo. Writing a digest touches no brother state.
"""

import os
from datetime import datetime, timezone
from uuid import UUID, uuid4

from .progression import corpus_info
from .anchor import anchors as anchor_metadata
from .storage import StorageError, utc_now

PROVIDERS = ("claude-code", "codex")

# The rules the companion carries across sessions (SESSION-HANDOFF.md). Used when a
# digest does not override them, so the carried standard survives every handoff.
DEFAULT_OPERATING_RULES = (
    "Present each section's full content faithfully before synthesizing; trim repetition, never depth.",
    "Reflect each answer back at depth, tying the man's own threads together.",
    "Offer the between-sections choice in his words as Seal and rest for now / Keep walking; resting seals the work and is never lesser; never pressure.",
    "Capture every honestly-reached I AM into the private I AM file, his words only.",
    "Meet the man where he is on the spectrum (building, not only recovery).",
    "Human-only boundaries and crisis handoff always take precedence.",
)

LIST_FIELDS = ("live_threads", "core_values", "next_steps", "cautions", "operating_rules")
TEXT_FIELDS = ("stance", "note")
SECTION_TITLES = {
    "stance": "Journey stance",
    "live_threads": "Live threads (his language)",
    "core_values": "His core values",
    "next_steps": "Next steps and commitments",
    "cautions": "Open cautions to watch",
    "operating_rules": "Operating rules carried forward",
    "note": "Where he is",
}


class HandoffError(StorageError):
    pass


def _uuid(value, field):
    try:
        if not isinstance(value, str) or str(UUID(value)) != value:
            raise ValueError()
    except (ValueError, AttributeError, TypeError):
        raise HandoffError(f"{field} must be a canonical UUID")


def _validate(raw):
    allowed = {"id", "provider"} | set(LIST_FIELDS) | set(TEXT_FIELDS)
    if not isinstance(raw, dict) or set(raw) - allowed:
        raise HandoffError("Digest accepts only id, provider, stance, note, and the list fields")
    if raw.get("id") is not None:
        _uuid(raw["id"], "id")
    provider = raw.get("provider", "claude-code")
    if provider not in PROVIDERS:
        raise HandoffError("provider must be claude-code or codex")
    clean = {"id": raw.get("id") or str(uuid4()), "provider": provider}
    for field in TEXT_FIELDS:
        value = raw.get(field)
        if value is not None and (not isinstance(value, str) or not value.strip()):
            raise HandoffError(f"{field} must be nonblank text when present")
        clean[field] = value.strip() if isinstance(value, str) else None
    for field in LIST_FIELDS:
        value = raw.get(field)
        if value is None:
            clean[field] = None
            continue
        if not isinstance(value, list) or not all(isinstance(i, str) and i.strip() for i in value):
            raise HandoffError(f"{field} must be a list of nonblank strings")
        clean[field] = [i.strip() for i in value]
    if not (clean["stance"] or clean["note"] or clean["live_threads"] or clean["next_steps"]):
        raise HandoffError("A resume digest needs the thread: stance, live_threads, next_steps, or note")
    if clean["operating_rules"] is None:
        clean["operating_rules"] = list(DEFAULT_OPERATING_RULES)
    return clean


def _checkpoint(store):
    state = store.load()
    corpus = corpus_info(store)
    section = corpus["section"]
    return {
        "section_id": section["id"] if section else None,
        "section_heading": section["heading"] if section else None,
        "completed_sections": corpus["completed_sections"],
        "discovered": sum(s["discovery"] is not None for s in state["segments"]),
        "journey_stage": state["profile"]["journey_stage"],
        "anchors": anchor_metadata(store)["count"],
        "source_review_needed": corpus["source_review"]["review_needed"],
    }


def _render(digest, checkpoint, ts):
    where = (f'section {checkpoint["section_id"]} "{checkpoint["section_heading"]}"'
             if checkpoint["section_id"] else "no active section")
    facts = (f'next: {where}; {checkpoint["completed_sections"]} sections sealed; '
             f'{checkpoint["discovered"]} discoveries; {checkpoint["anchors"]} I AM anchors '
             f'(see iam/i-am.md); journey stage: {checkpoint["journey_stage"]}')
    if checkpoint["source_review_needed"]:
        facts += "; corpus source changed -- review with `corpus next` before advancing"
    lines = [f"# Resume digest -- {ts}", "",
             f"_Checkpoint (from saved state): {facts}._", ""]
    for field in TEXT_FIELDS[:1] + LIST_FIELDS + TEXT_FIELDS[1:]:
        value = digest.get(field)
        if not value:
            continue
        lines.append(f"## {SECTION_TITLES[field]}")
        lines.append("")
        if isinstance(value, list):
            lines.extend(f"- {item}" for item in value)
        else:
            lines.append(value)
        lines.append("")
    return "\n".join(lines).rstrip("\n") + "\n"


def _launch_prompt(store, provider, checkpoint):
    where = checkpoint["section_id"] or "the saved checkpoint"
    return (f"Resume the GAP Companion walk. Load companion/dogfood/adapters/{provider}.md, "
            f"which leads to driver.md. Use --state-dir {store.root}. Read handoff/latest.md "
            f"first, then run `corpus next` and open iam/i-am.md for the saved checkpoint. "
            f"Resume at {where} as the same stance, one question at a time, handing off again "
            f"at ~50% of the window.")


def _atomic_write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.{uuid4()}.tmp")
    try:
        temporary.write_text(content, encoding="utf-8", newline="\n")
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def write(store, raw):
    """Write the private resume digest (latest + dated) and return the launch prompt.

    Reads saved state for the checkpoint; writes only private markdown under the state
    dir's handoff/. No brother transaction, revision, or cadence changes.
    """
    digest = _validate(raw)
    checkpoint = _checkpoint(store)
    ts = utc_now()
    content = _render(digest, checkpoint, ts)
    latest = store.path("handoff/latest.md")
    dated = store.path(f"handoff/{ts[:10]}-{digest['id'][:8]}.md")
    _atomic_write(latest, content)
    _atomic_write(dated, content)
    return {"written": True, "id": digest["id"], "latest": "handoff/latest.md",
            "dated": f"handoff/{ts[:10]}-{digest['id'][:8]}.md", "checkpoint": checkpoint,
            "launch_prompt": _launch_prompt(store, digest["provider"], checkpoint)}


def status(store):
    """Metadata about the current digest and checkpoint; never prints thread text."""
    latest = store.path("handoff/latest.md")
    exists = latest.exists()
    updated_at = None
    if exists:
        moment = datetime.fromtimestamp(latest.stat().st_mtime, tz=timezone.utc)
        updated_at = moment.strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"exists": exists, "latest": "handoff/latest.md" if exists else None,
            "updated_at": updated_at, "checkpoint": _checkpoint(store)}
