"""Shared instruction/source manifest and reproducible version fingerprints.

Fingerprinting records which installed files accompany a command. It is not proof
that an AI read or followed those files. No personal data or model API is involved.
"""

from hashlib import sha256

from . import __version__
from .catalog import REPO_ROOT

PROMPT_FILES = (
    "companion/system-prompt.md", "companion/ai-conduct.md", "system/voice.md",
    "companion/dogfood/driver.md", "companion/dogfood/skills/session-open.md",
    "companion/dogfood/skills/story-first-open.md",
    "companion/dogfood/skills/nti-assessment.md",
    "companion/dogfood/skills/corpus-next.md", "companion/dogfood/skills/dev-note.md",
    "companion/dogfood/skills/iam-anchor.md", "companion/dogfood/skills/session-handoff.md",
    "companion/dogfood/skills/cadence-read.md",
    "companion/dogfood/adapters/claude-code.md", "companion/dogfood/adapters/codex.md",
)
BOOKS = (
    ("Coin", "corpus/coin/book-of-the-coin.md"),
    ("Brother", "corpus/brother-philosophy/book-of-the-brother.md"),
    ("Field Manual", "corpus/brother-fieldmanual/brothers-field-manual.md"),
    ("Nosce Te Ipsum", "corpus/nosce-te-ipsum/nosce-te-ipsum.md"),
    ("Father", "corpus/father/book-of-the-father.md"),
    ("Big Brother", "corpus/big-brother/book-of-the-big-brother.md"),
)
CONTENT_FILES = tuple(path for _, path in BOOKS) + (
    "operations/instruments/self-assessment.md", "system/brothers-journey.md",
    "companion/reference/living-coin.md", "companion/reference/coin-symbols.md",
    "companion/dogfood/content/sections.json",
    "companion/dogfood/content/aspects.json", "companion/dogfood/content/ladders.json",
    "companion/dogfood/content/symbols.json", "companion/dogfood/coin/symbols.svg",
)
AVAILABLE = ("catalog", "session lifecycle", "NTI assessment", "discovery confirmation", "coin boxes", "corpus progression", "draft symbol lighting", "dev feedback capture", "I AM anchor capture", "resume handoff digest", "cadence/drift read")
PENDING = ("symbol pixel placement", "journal", "commitments",
           "milestone delivery", "guided reset")


class RuntimeContractError(ValueError):
    pass


def hash_documents(documents):
    digest = sha256()
    for name, data in documents:
        text = data.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
        digest.update(name.encode("utf-8") + b"\0" + text.encode("utf-8") + b"\0")
    return digest.hexdigest()


def fingerprint(paths):
    try:
        return hash_documents((path, (REPO_ROOT / path).read_bytes()) for path in paths)
    except (OSError, UnicodeError) as exc:
        raise RuntimeContractError("Required shared instruction/source file is unavailable") from exc


def runtime_versions():
    return {"runtime": __version__, "prompt": fingerprint(PROMPT_FILES), "content": fingerprint(CONTENT_FILES)}


def context_info(state=None):
    """Startup metadata only. Assessment words require an explicit read command."""
    result = {
        "versions": runtime_versions(), "driver": "companion/dogfood/driver.md",
        "instruction_files": list(PROMPT_FILES),
        "books": [{"title": title, "path": path} for title, path in BOOKS],
        "available": list(AVAILABLE), "pending": list(PENDING), "state": None,
    }
    if state is not None:
        from .assessment import _next_question
        active = state["active_session"]
        focus = active["focus_aspect_id"] if active else None
        segment = next((s for s in state["segments"] if s["id"] == focus), None)
        result["state"] = {
            "instance_id": state["instance_id"], "revision": state["revision"],
            "journey_stage": state["profile"]["journey_stage"],
            "discovered": sum(s["discovery"] is not None for s in state["segments"]),
            "progression": {"section_id": state['progression']['section_id'],
                            "completed_sections": len(state['section_completions']),
                            "guide_method_authorized": state['profile']['guide_method_authorized_at'] is not None},
            "session": None if active is None else {
                "id": active["id"], "opened_at": active["opened_at"], "producer": active["producer"],
                "time_budget_minutes": active["time_budget_minutes"], "focus_aspect_id": focus,
                "next_question": _next_question(segment) if segment else None,
                "awaiting_confirmation": segment is not None and _next_question(segment) is None and segment["discovery"] is None,
                "section_id": active['checkpoint']['section_id'],
            },
        }
    return result
