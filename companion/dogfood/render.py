"""Offline living-coin rendering from a minimal, validated discovery projection."""

import base64
from hashlib import sha256
from html import escape
import json
import math
import webbrowser

from .catalog import PACKAGE_ROOT, REPO_ROOT, load_catalog
from .models import ValidationError, validate_projection, validate_state
from .storage import StorageError, utc_now
from .symbols import load_symbols, symbol_projection, svg_layer

COIN_ROOT = PACKAGE_ROOT / "coin"


def load_geometry():
    geometry = json.loads((COIN_ROOT / "geometry.json").read_text(encoding="utf-8"))
    slots = geometry["slots"]
    if (geometry["schema_version"] != "1.0" or geometry["slot_count"] != 50
            or geometry["degrees_per_slot"] != 7.2 or len(slots) != 50
            or [s["index"] for s in slots] != list(range(50))):
        raise StorageError("Invalid 50-slot coin geometry")
    visible = [s["aspect_id"] for s in slots if s["aspect_id"] is not None]
    if len(visible) != 45 or set(visible) != {f"nti-{i:02d}" for i in range(1, 46)}:
        raise StorageError("Coin geometry must map each aspect once and obscure five slots")
    if not 0 < geometry["box_width_degrees"] < 7.2 or not 0 < geometry["inner_radius"] < geometry["outer_radius"]:
        raise StorageError("Invalid ring dimensions")
    return geometry


def project_state(state, rendered_at=None, source_review=False):
    validate_state(state)
    # Explicit allowlist: no names, ratings, record IDs, or personal text cross this boundary.
    mapping, symbols, approved = symbol_projection(state)
    if source_review:
        approved = False
        for symbol in symbols:
            rule = next(s['rule'] for s in mapping['symbols'] if s['id'] == symbol['id'])
            if rule != 'all-nti-aspects-confirmed':
                symbol['discovered'] = False
    return validate_projection({
        "schema_version": "1.0", "kind": "coin", "revision": state["revision"],
        "rendered_at": rendered_at or utc_now(),
        "segments": [{"id": s["id"], "discovered": s["discovery"] is not None,
                      "achieved": s["achievement"] is not None} for s in state["segments"]],
        "symbols": symbols, "symbol_map_approved": approved,
        "full_discovery": approved and all(s['discovery'] is not None for s in state['segments'])
                          and all(s['discovered'] for s in symbols if s['required']),
    })


def safe_json(value):
    # application/json does not execute; escaping also prevents closing the script tag.
    return json.dumps(value, ensure_ascii=True, separators=(",", ":"), allow_nan=False).replace(
        "<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def _point(cx, cy, radius, angle):
    radians = math.radians(angle)
    return cx + radius * math.sin(radians), cy - radius * math.cos(radians)


def box_path(geometry, slot):
    cx, cy = geometry["center"]
    inner, outer = geometry["inner_radius"], geometry["outer_radius"]
    center = slot * geometry["degrees_per_slot"]
    a, b = center - geometry["box_width_degrees"] / 2, center + geometry["box_width_degrees"] / 2
    p1, p2 = _point(cx, cy, outer, a), _point(cx, cy, outer, b)
    p3, p4 = _point(cx, cy, inner, b), _point(cx, cy, inner, a)
    return (f"M {p1[0]:.3f},{p1[1]:.3f} A {outer},{outer} 0 0 1 {p2[0]:.3f},{p2[1]:.3f} "
            f"L {p3[0]:.3f},{p3[1]:.3f} A {inner},{inner} 0 0 0 {p4[0]:.3f},{p4[1]:.3f} Z")


def render_document(projection, demo=False):
    validate_projection(projection)
    if projection["kind"] != "coin":
        raise ValidationError("Expected a coin projection")
    geometry = load_geometry()
    source = REPO_ROOT / "brand/assets/coin-front.png"
    image_bytes = source.read_bytes()
    if sha256(image_bytes).hexdigest() != geometry["source_image_sha256"]:
        raise StorageError("Canonical coin image changed; review geometry before rendering")
    catalog = load_catalog()["aspects"]
    flags = {s["id"]: s["discovered"] for s in projection["segments"]}
    labels = {a["id"]: a for a in catalog}
    paths = []
    for slot in geometry["slots"]:
        aspect_id = slot["aspect_id"]
        if aspect_id is None:
            continue
        label = labels[aspect_id]
        title = f"{label['tenet']} / {label['subject']} / {label['label']}: " + (
            "discovery recorded" if flags[aspect_id] else "discovery not recorded")
        state_class = "discovered" if flags[aspect_id] else "unrecorded"
        paths.append(f'<a href="#aspect-{aspect_id}" tabindex="-1"><path id="segment-{aspect_id}" '
                     f'data-aspect-id="{aspect_id}" data-slot="{slot["index"]}" class="box {state_class}" '
                     f'd="{box_path(geometry, slot["index"])}"><title>{escape(title)}</title></path></a>')
    groups, meters = [], []
    for tenet in ("Love", "Strength", "Vision"):
        aspects = [a for a in catalog if a["tenet"] == tenet]
        count = sum(flags[a["id"]] for a in aspects)
        meters.append(f'<div class="tenet-meter"><div><span>{tenet}</span><span>{count}<i> / 15</i></span></div>'
                      f'<meter min="0" max="15" value="{count}" aria-label="{tenet} discovery">{count} of 15</meter></div>')
        rows = []
        for aspect in aspects:
            aspect_id = aspect["id"]
            recorded = flags[aspect_id]
            rows.append(f'<li id="aspect-{aspect_id}" class="aspect {"recorded" if recorded else "pending"}">'
                        f'<a href="#segment-{aspect_id}"><span class="dot" aria-hidden="true"></span>'
                        f'<span><small>{escape(aspect["subject"])}</small>{escape(aspect["label"])}</span>'
                        f'<span class="sr-only">: {"discovery recorded" if recorded else "discovery not recorded"}</span>'
                        '</a></li>')
        groups.append(f'<section class="aspect-group"><h3>{tenet}<span>{count} / 15</span></h3><ol>{"".join(rows)}</ol></section>')
    discovered = sum(flags.values())
    mapping = load_symbols()
    from .progression import source_report
    reviewed = (mapping['approved'] and not source_report()['review_needed']
                and all(s['placement'] == 'reviewed' and s['section_ids']
                        for s in mapping['symbols'] if s['required']))
    if projection['symbol_map_approved'] and not reviewed:
        raise StorageError('Projection cannot approve an unreviewed or unresolved symbol map')
    known_ids = {s['id'] for s in mapping['symbols']}
    if projection['symbols'] and {s['id'] for s in projection['symbols']} != known_ids:
        raise StorageError('Projection symbols do not match installed symbol map')
    symbol_flags = {s['id']: s['discovered'] for s in projection['symbols']}
    # Older projections may omit symbol flags; they remain unlit rather than inferred.
    symbol_flags = {s['id']: symbol_flags.get(s['id'], False) for s in mapping['symbols']}
    back_bytes = (REPO_ROOT / 'brand/assets/coin-back.png').read_bytes()
    for face, data in [('front', image_bytes), ('back', back_bytes)]:
        if sha256(data).hexdigest() != mapping['images'][face]:
            raise StorageError('Canonical coin artwork changed; review symbol placement')
    symbol_rows = []
    for symbol in mapping['symbols']:
        status = ('placement/source unresolved' if symbol['placement'] == 'unresolved'
                  else 'discovery recorded' if symbol_flags[symbol['id']] else 'discovery not recorded')
        symbol_rows.append('<li><strong>' + escape(symbol['label']) + '</strong> · '
                           + escape(symbol['face']) + ' · ' + status + '</li>')
    tokens = {
        "@@PREVIEW@@": "Synthetic preview" if demo else "Private snapshot",
        "@@IMAGE@@": base64.b64encode(image_bytes).decode("ascii"),
        "@@BACK_IMAGE@@": base64.b64encode(back_bytes).decode('ascii'),
        "@@FRONT_SYMBOLS@@": svg_layer('front', symbol_flags),
        "@@BACK_SYMBOLS@@": svg_layer('back', symbol_flags),
        "@@SYMBOL_LIST@@": ''.join(symbol_rows),
        "@@SYMBOL_COUNT@@": str(sum(symbol_flags.values())),
        "@@SYMBOL_TOTAL@@": str(len(symbol_flags)),
        "@@MAP_STATUS@@": ('Reviewed mapping' if projection['symbol_map_approved'] else
                           'Approved section mapping · pixel placement draft · unresolved elements stay unlit'),
        "@@FULL_CLASS@@": 'full-discovery' if projection['full_discovery'] else '',
        "@@BOXES@@": "\n".join(paths), "@@METERS@@": "\n".join(meters),
        "@@GROUPS@@": "\n".join(groups), "@@COUNT@@": str(discovered),
        "@@COUNT_PAD@@": f"{discovered:02d}",
        "@@STATUS@@": "No discovery recorded yet." if discovered == 0 else (
            "All 45 aspects recorded." if discovered == 45 else f"{discovered} aspect{'s' if discovered != 1 else ''} recorded."),
        "@@REVISION@@": str(projection["revision"]), "@@TIMESTAMP@@": escape(projection["rendered_at"]),
        "@@PROJECTION@@": safe_json(projection),
    }
    template = (COIN_ROOT / "template.html").read_text(encoding="utf-8")
    # Single pass: inserted source text cannot introduce new template directives.
    import re
    return re.sub(r"@@[A-Z_]+@@", lambda match: tokens[match[0]], template)


def render_coin(store):
    def build(state):
        from .progression import _record, load_manifest
        sections = {s['id']: s for s in load_manifest()['sections']}
        stale = any(ident not in sections or _record(store, state, completion['confirmation_record_id']).get('source_hash')
                    != sections[ident]['source_hash'] for ident, completion in state['section_completions'].items())
        projection = project_state(state, source_review=stale)
        document = render_document(projection)
        return document.encode("utf-8"), {"rendered_at": projection["rendered_at"],
                                          "discovered": sum(s["discovered"] for s in projection["segments"])}
    return store.write_view("coin.html", build)


def open_coin(store):
    artifact = store.path("coin.html")
    if not artifact.is_file():
        raise StorageError("No coin artifact exists; run coin render first")
    if not webbrowser.open(artifact.as_uri(), new=2):
        raise StorageError("Browser did not accept the coin artifact")
    return {"opened": True, "artifact": "coin.html"}
