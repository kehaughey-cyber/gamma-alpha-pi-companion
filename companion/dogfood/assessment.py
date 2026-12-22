"""Session lifecycle and NTI workflow shared by both AI hosts.

Commands accept validated private request files. They save the user's words and
explicit completion declaration; no tool judges whether those words are true.
"""

from copy import deepcopy
from uuid import UUID, uuid5

from .models import ValidationError, _validate_schema
from .runtime import runtime_versions
from .storage import StorageError, decode


def validate_request(request):
    _validate_schema(request, "command.schema.json")
    for field in ("answer", "confirmation", "text", "declaration"):
        if field in request and not request[field].strip():
            raise ValidationError(f"$.{field}: expected nonblank user text")
    return request


def _next_question(segment):
    if segment["discovery"] is not None:
        return None
    return next((q for q in range(1, 6) if segment["answers"][f"q{q}_ref"] is None), None)


def _segment(state, aspect_id):
    segment = next((s for s in state["segments"] if s["id"] == aspect_id), None)
    if segment is None:
        raise StorageError("Unknown aspect ID")
    return segment


def _checkpoint(state, aspect_id):
    return {"aspect_id": aspect_id, "question": _next_question(_segment(state, aspect_id)) if aspect_id else None,
            "section_id": None}


def _response(result, transaction, current):
    session = current["active_session"]
    aspect_id = session["checkpoint"]["aspect_id"] if session else None
    segment = _segment(current, aspect_id) if aspect_id else None
    # Every field here is structured metadata. Answers require an explicit read.
    return {**result, "saved_revision": transaction["sequence"],
            "transaction_id": transaction["id"], "command_id": transaction["command_id"],
            "command_session_id": transaction["session_id"],
            "focus_aspect_id": aspect_id,
            "section_id": session['checkpoint']['section_id'] if session else current['progression']['section_id'],
            "next_question": _next_question(segment) if segment else None,
            "awaiting_confirmation": segment is not None and _next_question(segment) is None and segment["discovery"] is None,
            "record_refs": [{"id": r["id"], "path": r["path"]} for r in transaction["records"]]}


def _build(request, state, stamp, store=None):
    namespace = UUID(request["command_id"])
    ident = lambda purpose: str(uuid5(namespace, purpose))
    tx_id = ident("transaction")
    action = request["action"]
    producer = request["producer"]
    versions = runtime_versions()
    records = []
    payload = {}
    session = state["active_session"]

    if action == "session.open":
        if session is not None:
            raise StorageError("A session is active; resume or explicitly close it")
        focus = request.get("focus_aspect_id")
        session = {"id": ident("session"), "opened_at": stamp, "producer": producer,
                   "mode": "brother", "time_budget_minutes": request["time_budget_minutes"],
                   "focus_aspect_id": focus, "checkpoint": _checkpoint(state, focus), "versions": versions}
        state["active_session"] = session
        event_type = "session_open"
        payload["time_budget_minutes"] = request["time_budget_minutes"]
        if focus:
            payload["aspect_id"] = focus
    else:
        if session is None or session["id"] != request["session_id"]:
            raise StorageError("No matching active session; reload session status")
        session["producer"] = producer
        session["versions"] = versions
        if action == "session.resume":
            focus = request.get("focus_aspect_id", session["focus_aspect_id"])
            session["focus_aspect_id"] = focus
            if "focus_aspect_id" in request or session['checkpoint']['section_id'] is None:
                session["checkpoint"] = _checkpoint(state, focus)
            event_type = "session_resume"
            if focus:
                payload["aspect_id"] = focus
        elif action == "session.close":
            event_type = "session_close"
            payload["sanitized_category"] = "session_" + request["outcome"]
            state["active_session"] = None
        elif action.startswith('corpus.'):
            from .progression import apply_progression, _record, find_reflection, load_manifest
            if action != 'corpus.authorize':
                indexed = {s['id']: s for s in load_manifest()['sections']}
                references = [(key, value['confirmation_record_id'])
                              for key, value in state['section_completions'].items()]
                if state['progression']['checkpoint_record_id']:
                    references.append((state['progression']['section_id'], state['progression']['checkpoint_record_id']))
                for section_id, record_ref in references:
                    saved_source = _record(store, state, record_ref).get('source_hash')
                    if section_id not in indexed or saved_source != indexed[section_id]['source_hash']:
                        raise StorageError('Saved corpus work needs source-version review; preserve history and review migration report')
            if action == 'corpus.complete':
                if find_reflection(store, state, request['section_id'], request['source_hash']) is None:
                    raise StorageError('Save a reflection on this section version before confirming completion')
            event_type = apply_progression(request, state, stamp, records, payload, store)
        else:
            aspect_id = request["aspect_id"]
            if session["focus_aspect_id"] not in (None, aspect_id):
                raise StorageError("Aspect differs from session focus; explicitly resume with a new focus")
            segment = _segment(state, aspect_id)
            if segment["discovery"] is not None:
                raise StorageError("Discovery already recorded; corrections need an explicit future reopen workflow")
            record_id = ident("answer" if action == "assessment.save" else "confirmation")
            descriptor = {"id": record_id, "path": f"records/{record_id}.md", "created_at": stamp}
            state["records"].append(descriptor)
            payload.update(aspect_id=aspect_id, record_id=record_id)
            if action == "assessment.save":
                question = request["question"]
                if any(segment["answers"][f"q{q}_ref"] is None for q in range(1, question)):
                    raise StorageError("Answer the preceding NTI questions first")
                segment["answers"][f"q{question}_ref"] = record_id
                if question in (1, 2):
                    segment["current" if question == 1 else "desired"] = request["rating"]
                elif "rating" in request and request["rating"] is not None:
                    raise StorageError("Only Q1 and Q2 take a rating")
                records.append({**descriptor, "markdown": request["answer"]})
                payload["question"] = question
                event_type = "assessment_saved"
            else:
                if any(ref is None for ref in segment["answers"].values()):
                    raise StorageError("Discovery requires saved Q1 through Q5 before confirmation")
                # validate_request requires the literal boolean true and user words.
                segment["discovery"] = {"completed_at": stamp, "confirmation_record_id": record_id}
                records.append({**descriptor, "markdown": request["confirmation"]})
                payload["confirmation_record_id"] = record_id
                event_type = "discovery_completed"
            session["focus_aspect_id"] = aspect_id
            session["checkpoint"] = _checkpoint(state, aspect_id)

    state["revision"] += 1
    state["last_transaction_id"] = tx_id
    state["versions"] = versions
    session_id = session["id"]
    event = {"schema_version": "1.0", "kind": "event", "id": ident("event"),
             "transaction_id": tx_id, "sequence": state["revision"], "session_id": session_id,
             "ts": stamp, "type": event_type, "producer": producer, "versions": versions,
             "payload": payload}
    return {"schema_version": "1.0", "id": tx_id, "instance_id": state["instance_id"],
            "command_id": request["command_id"], "expected_revision": request["expected_revision"],
            "sequence": state["revision"], "ts": stamp, "producer": producer, "session_id": session_id,
            "versions": versions, "events": [event], "records": records, "state_after": state}


def execute(store, request):
    request = deepcopy(validate_request(request))
    result, transaction, current = store.execute_request(request, lambda state, stamp: _build(request, state, stamp, store))
    return _response(result, transaction, current)


def execute_file(store, action, relative_path):
    target = store.path(relative_path)
    if not relative_path.startswith("pending/") or target.suffix.lower() != ".json":
        raise StorageError("Command input must be a relative pending/*.json file")
    request = validate_request(decode(target.read_bytes()))
    if request["action"] != action:
        raise StorageError("Input action does not match selected command")
    return execute(store, request)


def read_assessment(store, aspect_id):
    state = store.load()
    segment = _segment(state, aspect_id)
    descriptors = {r["id"]: r for r in state["records"]}
    answers = {}
    for question, record_id in segment["answers"].items():
        answers[question] = None if record_id is None else {
            "record_id": record_id,
            "text": store.path(descriptors[record_id]["path"]).read_text(encoding="utf-8")}
    return {"aspect_id": aspect_id, "revision": state["revision"], "current": segment["current"],
            "desired": segment["desired"], "answers": answers, "discovery": segment["discovery"],
            "achievement": segment["achievement"]}
