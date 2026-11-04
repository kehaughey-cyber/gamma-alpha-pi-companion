"""Drift and cadence: a read-only movement report over the event log.

This watches one thing only: is he still moving. Time since last contact, the rhythm
of his appearances, what has landed lately (seals, discoveries, anchors), and where he
has gone quiet or sat without sealing. It reads only event metadata (types, timestamps,
ids, sanitized categories) and anchor/handoff file timestamps -- never his words, never
a rating's meaning. It renders no verdict on his honesty, worth, or readiness. The flags
are scheduling facts for a human to notice, not judgments; the thresholds are tunable.
"""

from datetime import datetime, timezone

from .storage import decode, utc_now

# Movement thresholds (days / hours). Heuristics for the alpha; tune from real walks.
NO_CONTACT_DAYS = 10.0
STALL_DAYS = 14.0
STALE_SESSION_HOURS = 36.0

# Event types that mean the walk advanced (he did work that landed).
PROGRESS_TYPES = ("section_completed", "discovery_completed", "section_checkpoint", "assessment_saved")
# Event types that mean he showed up.
APPEARANCE_TYPES = ("session_open", "session_resume")


def _parse(ts):
    if not isinstance(ts, str):
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None


def _days_between(earlier, later):
    if earlier is None or later is None:
        return None
    return round((later - earlier).total_seconds() / 86400.0, 2)


def _load_events(store):
    log = store.path("events.jsonl")
    if not log.exists():
        return []
    events = []
    for line in log.read_bytes().splitlines():
        event = decode(line)
        event["_when"] = _parse(event.get("ts"))
        events.append(event)
    return [e for e in events if e["_when"] is not None]


def _anchor_times(store):
    log = store.path("anchors.jsonl")
    if not log.exists():
        return []
    return sorted(t for t in (_parse(decode(line).get("ts")) for line in log.read_bytes().splitlines()) if t)


def _handoff_time(store):
    latest = store.path("handoff/latest.md")
    if not latest.exists():
        return None
    return datetime.fromtimestamp(latest.stat().st_mtime, tz=timezone.utc)


def _gaps(moments):
    ordered = sorted(moments)
    return [round((b - a).total_seconds() / 86400.0, 2) for a, b in zip(ordered, ordered[1:])]


def _median(values):
    if not values:
        return None
    ordered = sorted(values)
    mid = len(ordered) // 2
    return round((ordered[mid] if len(ordered) % 2 else (ordered[mid - 1] + ordered[mid]) / 2), 2)


def _latest(events, types):
    chosen = [e["_when"] for e in events if e.get("type") in types]
    return max(chosen) if chosen else None


def _count(events, event_type):
    return sum(1 for e in events if e.get("type") == event_type)


def read(store, now=None):
    """Return the movement report. Metadata only; no verdict on the man."""
    moment = _parse(now) if now else _parse(utc_now())
    state = store.load()
    events = _load_events(store)
    anchors = _anchor_times(store)
    handoff_at = _handoff_time(store)

    last_contact = max((e["_when"] for e in events), default=None)
    last_contact_event = next((e for e in reversed(events) if e["_when"] == last_contact), None)

    appearances = [e["_when"] for e in events if e.get("type") in APPEARANCE_TYPES]
    gaps = _gaps(appearances)
    last_progress = max([t for t in (_latest(events, PROGRESS_TYPES), (anchors[-1] if anchors else None)) if t],
                        default=None)

    active = state["active_session"]
    active_opened = _parse(active["opened_at"]) if active else None
    hours_open = None if active_opened is None else round((moment - active_opened).total_seconds() / 3600.0, 2)

    section = state["progression"]["section_id"]
    if section and section in state["section_completions"]:
        section = None  # the pointer sits on a sealed section; he is between sections

    report = {
        "now": moment.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "events": len(events),
        "last_contact": None if last_contact is None else {
            "ts": last_contact.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "type": last_contact_event.get("type") if last_contact_event else None,
            "days_since": _days_between(last_contact, moment)},
        "appearances": {
            "count": len(appearances),
            "gaps_days": gaps,
            "median_gap_days": _median(gaps),
            "last": None if not appearances else max(appearances).strftime("%Y-%m-%dT%H:%M:%SZ")},
        "active_session": None if active is None else {
            "id": active["id"], "opened_at": active["opened_at"], "hours_open": hours_open,
            "stale": hours_open is not None and hours_open >= STALE_SESSION_HOURS},
        "movement": {
            "sections_completed": _count(events, "section_completed"),
            "discoveries": _count(events, "discovery_completed"),
            "assessments_saved": _count(events, "assessment_saved"),
            "anchors": len(anchors),
            "last_section_completed": _opt(_latest(events, ("section_completed",))),
            "last_discovery": _opt(_latest(events, ("discovery_completed",))),
            "last_anchor": _opt(anchors[-1] if anchors else None),
            "last_handoff": _opt(handoff_at),
            "last_progress": _opt(last_progress),
            "days_since_progress": _days_between(last_progress, moment)},
        "current_section": section,
        "days_on_current_section": _days_between(last_progress, moment) if section else None,
    }
    report["flags"] = _flags(report)
    report["summary"] = _summary(report)
    return report


def _opt(when):
    return when.strftime("%Y-%m-%dT%H:%M:%SZ") if when else None


def _flags(report):
    flags = []
    contact = report["last_contact"]
    if contact and contact["days_since"] is not None and contact["days_since"] >= NO_CONTACT_DAYS:
        flags.append(f"no_contact_{int(contact['days_since'])}d")
    progress = report["movement"]["days_since_progress"]
    if report["current_section"] and progress is not None and progress >= STALL_DAYS:
        flags.append(f"on_section_{int(progress)}d_without_seal")
    if report["active_session"] and report["active_session"]["stale"]:
        flags.append("session_left_open")
    return flags


def _summary(report):
    lines = []
    contact = report["last_contact"]
    if contact is None:
        lines.append("No recorded contact yet.")
    else:
        lines.append(f"Last contact {contact['days_since']} days ago ({contact['type']}).")
    movement = report["movement"]
    lines.append(f"{movement['sections_completed']} sections sealed, "
                 f"{movement['discoveries']} discoveries, {movement['anchors']} I AM anchors.")
    if movement["last_progress"]:
        lines.append(f"Last work landed {movement['days_since_progress']} days ago.")
    if report["current_section"]:
        lines.append(f"Currently on {report['current_section']}, "
                     f"{report['days_on_current_section']} days without a seal.")
    median = report["appearances"]["median_gap_days"]
    if median is not None:
        lines.append(f"Typical gap between showings: {median} days.")
    if report["active_session"] and report["active_session"]["stale"]:
        lines.append("A session has been left open; resume or close it.")
    return lines
