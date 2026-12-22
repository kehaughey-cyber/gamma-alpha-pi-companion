"""Versioned JSON contracts plus semantic validation using only the standard library.

The schema walker deliberately supports only the keywords used in our checked-in
contracts. Unknown keywords fail closed: this is not a general JSON Schema engine.
Validation never writes files or echoes private field values in error messages.
"""

from datetime import datetime
import json
import math
from pathlib import PurePosixPath
import re
from uuid import UUID, uuid4

from . import __version__
from .catalog import PACKAGE_ROOT, load_catalog

SCHEMA_ROOT = PACKAGE_ROOT / "schemas"
SCHEMA_VERSION = "1.0"


class ValidationError(ValueError):
    pass


def _fail(path, message):
    raise ValidationError(f"{path}: {message}")


def _format(value, kind, path):
    try:
        if kind == "uuid":
            if str(UUID(value)) != value:
                raise ValueError()
        elif kind == "date-time":
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z", value):
                raise ValueError()
            datetime.fromisoformat(value.replace("Z", "+00:00"))
        else:
            _fail(path, "unsupported format in contract")
    except (ValueError, TypeError, AttributeError):
        _fail(path, f"expected canonical {kind}")


def _walk(value, schema, document, filename, path="$"):
    supported = {"$schema", "$id", "$defs", "title", "description", "$ref", "type",
                 "properties", "required", "additionalProperties", "items", "minItems",
                 "maxItems", "uniqueItems", "minLength", "maxLength", "pattern", "format",
                 "minimum", "maximum", "enum", "const", "oneOf"}
    if set(schema) - supported:
        _fail(path, "unsupported schema keyword")
    if "$ref" in schema:
        filepart, _, fragment = schema["$ref"].partition("#")
        if filepart:
            if filepart not in {"state.schema.json", "transaction.schema.json", "projection.schema.json"}:
                _fail(path, "external schema reference forbidden")
            filename = filepart
            document = json.loads((SCHEMA_ROOT / filename).read_text(encoding="utf-8"))
        target = document
        for part in fragment.lstrip("/").split("/") if fragment else []:
            target = target[part.replace("~1", "/").replace("~0", "~")]
        _walk(value, target, document, filename, path)
        return
    if "oneOf" in schema:
        successes = 0
        for option in schema["oneOf"]:
            try:
                _walk(value, option, document, filename, path)
                successes += 1
            except ValidationError:
                pass
        if successes != 1:
            _fail(path, "expected exactly one contract variant")
        return
    kinds = schema.get("type", [])
    if isinstance(kinds, str):
        kinds = [kinds]
    matches = {"null": value is None, "boolean": type(value) is bool,
               "integer": type(value) is int,
               "number": type(value) in (int, float) and math.isfinite(value),
               "string": isinstance(value, str), "object": isinstance(value, dict),
               "array": isinstance(value, list)}
    if kinds and not any(matches.get(kind, False) for kind in kinds):
        _fail(path, "wrong JSON type")
    if "const" in schema and value != schema["const"]:
        _fail(path, "unsupported version or constant")
    if "enum" in schema and value not in schema["enum"]:
        _fail(path, "value not in allowed set")
    if value is None:
        return
    if isinstance(value, dict):
        if any(not isinstance(key, str) for key in value):
            _fail(path, "object keys must be strings")
        props = schema.get("properties", {})
        if set(schema.get("required", [])) - set(value):
            _fail(path, "required field missing")
        for key, item in value.items():
            child = props.get(key, schema.get("additionalProperties", {}))
            if child is False:
                _fail(path, "unexpected field")
            # Do not include user-controlled map keys in error messages.
            _walk(item, child if isinstance(child, dict) else {}, document, filename,
                  f"{path}.{key}" if key in props else f"{path}.*")
    elif isinstance(value, list):
        if len(value) < schema.get("minItems", 0) or len(value) > schema.get("maxItems", math.inf):
            _fail(path, "invalid item count")
        if schema.get("uniqueItems") and len({json.dumps(x, sort_keys=True) for x in value}) != len(value):
            _fail(path, "duplicate items")
        for index, item in enumerate(value):
            _walk(item, schema.get("items", {}), document, filename, f"{path}[{index}]")
    elif isinstance(value, str):
        if len(value) < schema.get("minLength", 0) or len(value) > schema.get("maxLength", math.inf):
            _fail(path, "invalid string length")
        if "pattern" in schema and re.search(schema["pattern"], value) is None:
            _fail(path, "string does not match contract")
        if "format" in schema:
            _format(value, schema["format"], path)
    elif type(value) in (int, float):
        if not math.isfinite(value) or value < schema.get("minimum", -math.inf) or value > schema.get("maximum", math.inf):
            _fail(path, "number outside allowed range")


def _validate_schema(value, filename):
    schema = json.loads((SCHEMA_ROOT / filename).read_text(encoding="utf-8"))
    _walk(value, schema, schema, filename)


def _unique_ids(items, path):
    ids = [item["id"] for item in items]
    if len(ids) != len(set(ids)):
        _fail(path, "duplicate IDs")


def _record_references(value):
    if isinstance(value, dict):
        for key, item in value.items():
            if (key.endswith("_record_id") or key in {"record_id", "q1_ref", "q2_ref", "q3_ref", "q4_ref", "q5_ref"}) and item is not None:
                yield item
            elif key.endswith("_record_ids"):
                yield from item
            else:
                yield from _record_references(item)
    elif isinstance(value, list):
        for item in value:
            yield from _record_references(item)


def _migrate_legacy_answers(state):
    """Accept pre-Q4/Q5 snapshots so existing private instances still load."""
    if not isinstance(state, dict) or not isinstance(state.get("segments"), list):
        return state
    for segment in state["segments"]:
        answers = segment.get("answers") if isinstance(segment, dict) else None
        if isinstance(answers, dict):
            answers.setdefault("q4_ref", None)
            answers.setdefault("q5_ref", None)
    return state


def validate_state(state):
    state = _migrate_legacy_answers(state)
    _validate_schema(state, "state.schema.json")
    aspects = load_catalog()["aspects"]
    if [s["id"] for s in state["segments"]] != [a["id"] for a in aspects]:
        _fail("$.segments", "expected all 45 canonical IDs in order")
    records = state["records"]
    _unique_ids(records, "$.records")
    record_ids = {r["id"] for r in records}
    for record in records:
        path = PurePosixPath(record["path"])
        if ("\\" in record["path"] or ":" in record["path"] or path.is_absolute()
                or ".." in path.parts or not path.parts or path.parts[0] not in {"records", "journal"}
                or path.suffix != ".md"):
            _fail("$.records.*.path", "expected private relative Markdown path")
    if len({r["path"] for r in records}) != len(records):
        _fail("$.records", "duplicate record paths")
    if any(ref not in record_ids for ref in _record_references(state)):
        _fail("$", "missing private record reference")
    if (state["revision"] == 0) != (state["last_transaction_id"] is None):
        _fail("$.last_transaction_id", "revision and transaction pointer disagree")
    for segment in state["segments"]:
        for question, rating in (("q1_ref", "current"), ("q2_ref", "desired")):
            if (segment["answers"][question] is None) != (segment[rating] is None):
                _fail("$.segments", "rating and answer reference disagree")
        answers = segment["answers"]
        if segment["discovery"] is not None:
            legacy = answers.get("q4_ref") is None and answers.get("q5_ref") is None
            required = ("q1_ref", "q2_ref", "q3_ref") if legacy else ("q1_ref", "q2_ref", "q3_ref", "q4_ref", "q5_ref")
            if any(answers[key] is None for key in required):
                _fail("$.segments", "discovery requires the saved NTI answers before confirmation")
        if segment["achievement"] is not None and segment["discovery"] is None:
            _fail("$.segments", "achievement requires a separate discovery record")
        if segment["achievement"] is not None and (segment["achievement"]["confirmation_record_id"]
                == segment["discovery"]["confirmation_record_id"]):
            _fail("$.segments", "achievement requires its own confirmation record")
    for collection in ("goals", "commitments"):
        _unique_ids(state[collection], f"$.{collection}")
    for goal in state["goals"]:
        if (goal["status"] == "achieved") != (goal["completion"] is not None):
            _fail("$.goals", "achievement status and completion record disagree")
    for commitment in state["commitments"]:
        resolved = commitment["status"] != "open"
        if resolved != (commitment["resolved_at"] is not None) or resolved != (commitment["resolution_record_id"] is not None):
            _fail("$.commitments", "resolution status and records disagree")
    goal_ids = {goal["id"] for goal in state["goals"]}
    for commitment in state["commitments"]:
        if commitment["goal_id"] is not None and commitment["goal_id"] not in goal_ids:
            _fail("$.commitments", "missing goal reference")
    return state


def validate_projection(projection):
    _validate_schema(projection, "projection.schema.json")
    if projection["kind"] == "coin":
        if [item["id"] for item in projection["segments"]] != [f"nti-{i:02d}" for i in range(1, 46)]:
            _fail("$.segments", "expected all 45 canonical IDs")
        _unique_ids(projection["symbols"], "$.symbols")
        if any(item["achieved"] and not item["discovered"] for item in projection["segments"]):
            _fail("$.segments", "achievement without discovery")
        if projection["full_discovery"] and (not all(x["discovered"] for x in projection["segments"])
                or not projection["symbol_map_approved"] or not projection["symbols"]
                or not all(x["discovered"] for x in projection["symbols"] if x["required"])):
            _fail("$.full_discovery", "incomplete or unapproved discovery mapping")
    return projection


def validate_transaction(transaction):
    _validate_schema(transaction, "transaction.schema.json")
    after = validate_state(transaction["state_after"])
    if after["revision"] != transaction["expected_revision"] + 1 or transaction["sequence"] != after["revision"]:
        _fail("$.sequence", "transaction revision mismatch")
    if after["last_transaction_id"] != transaction["id"]:
        _fail("$.state_after", "transaction pointer mismatch")
    if after["instance_id"] != transaction["instance_id"]:
        _fail("$.instance_id", "instance mismatch")
    _unique_ids(transaction["events"], "$.events")
    _unique_ids(transaction["records"], "$.records")
    for event in transaction["events"]:
        validate_projection(event)
        if event["transaction_id"] != transaction["id"] or event["sequence"] != transaction["sequence"]:
            _fail("$.events", "event provenance mismatch")
        if event["producer"] != transaction["producer"]:
            _fail("$.events", "producer mismatch")
        if event["versions"] != transaction["versions"]:
            _fail("$.events", "source version mismatch")
        if event["session_id"] is not None and event["session_id"] != transaction["session_id"]:
            _fail("$.events", "session mismatch")
        if any(ref not in {r["id"] for r in after["records"]} for ref in _record_references(event)):
            _fail("$.events", "missing record reference")
    descriptors = {r["id"]: r for r in after["records"]}
    for record in transaction["records"]:
        if record["id"] not in descriptors or any(record[key] != descriptors[record["id"]][key]
                                                 for key in ("path", "created_at")):
            _fail("$.records", "record content lacks matching state descriptor")
    return transaction


def new_state():
    """Return an uninitialized in-memory skeleton; never touches private storage."""
    state = {
        "schema_version": SCHEMA_VERSION, "instance_id": str(uuid4()), "revision": 0,
        "last_transaction_id": None,
        "profile": {"display_name": None, "timezone": "America/Chicago",
                    "journey_stage": "unspecified", "declared_at": None,
                    "guide_method_authorized_at": None},
        "active_session": None, "progression": {"section_id": None, "checkpoint_record_id": None},
        "segments": [{"id": aspect["id"], "current": None, "desired": None,
                      "answers": {"q1_ref": None, "q2_ref": None, "q3_ref": None,
                                  "q4_ref": None, "q5_ref": None},
                      "discovery": None, "achievement": None}
                     for aspect in load_catalog()["aspects"]],
        "section_completions": {}, "symbol_progress": {}, "goals": [], "commitments": [],
        "declared_life_record_ids": [], "records": [],
        "versions": {"runtime": __version__, "prompt": "unimplemented", "content": "unimplemented"},
    }
    return validate_state(state)
