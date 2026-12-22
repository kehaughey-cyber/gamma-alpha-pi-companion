"""Canonical aspect index, pinned to the NTI corpus and the fillable instrument."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re


PACKAGE_ROOT = Path(__file__).resolve().parent
REPO_ROOT = PACKAGE_ROOT.parents[1]
SOURCE_PATH = "operations/instruments/self-assessment.md"
CORPUS_PATH = "corpus/nosce-te-ipsum/nosce-te-ipsum.md"
CATALOG_PATH = PACKAGE_ROOT / "content" / "aspects.json"
LADDERS_PATH = PACKAGE_ROOT / "content" / "ladders.json"


class CatalogError(ValueError):
    pass


def source_fingerprint(source_bytes):
    """Hash UTF-8/LF text so Git's CRLF checkout conversion does not change identity."""
    text = source_bytes.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    return sha256(text.encode("utf-8")).hexdigest()


def parse_instrument(text):
    """Read numbered Markdown rows only; numbering and tenet order are authoritative."""
    aspects = []
    tenet = None
    for line in text.splitlines():
        match = re.match(r"^### (Love|Strength|Vision)\b", line)
        if match:
            tenet = match[1]
        match = re.fullmatch(r"\|\s*(\d+)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|", line)
        if match:
            ordinal = int(match[1])
            aspects.append({"id": f"nti-{ordinal:02d}", "ordinal": ordinal,
                            "tenet": tenet, "subject": match[2].strip(),
                            "label": match[3].strip()})
    return aspects


def parse_corpus_traits(text):
    """Read the 45 NTI trait headings and their ten-rung ladders."""
    traits = []
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        match = re.fullmatch(r"## (.+) · (.+)", lines[i])
        if match:
            heading = lines[i][3:]
            label = match[2]
            rungs = []
            i += 1
            while i < len(lines) and not lines[i].startswith("#"):
                stripped = lines[i].strip()
                if stripped.startswith("Where you are:"):
                    break
                if stripped:
                    rungs.append(stripped)
                i += 1
            traits.append({"heading": heading, "label": label, "rungs": rungs})
            continue
        i += 1
    return traits


def _core_aspect(aspect):
    return {key: aspect[key] for key in ("id", "ordinal", "tenet", "subject", "label")}


def validate_catalog(catalog, source_bytes, corpus_bytes=None):
    if set(catalog) != {"schema_version", "source", "aspects"} or catalog["schema_version"] != "1.0":
        raise CatalogError("Unsupported catalog contract")
    if catalog["source"] != {"path": SOURCE_PATH, "sha256": source_fingerprint(source_bytes)}:
        raise CatalogError("Instrument changed: review catalog and source hash together")
    aspects = catalog["aspects"]
    if not isinstance(aspects, list) or len(aspects) != 45:
        raise CatalogError("Expected exactly 45 aspects")
    parsed = parse_instrument(source_bytes.decode("utf-8-sig"))
    if [_core_aspect(a) for a in aspects] != parsed:
        raise CatalogError("Catalog labels/grouping differ from canonical instrument")
    if [a["id"] for a in aspects] != [f"nti-{i:02d}" for i in range(1, 46)]:
        raise CatalogError("Aspect IDs/order must remain nti-01 through nti-45")
    if Counter(a["tenet"] for a in aspects) != {"Love": 15, "Strength": 15, "Vision": 15}:
        raise CatalogError("Each tenet requires 15 aspects")
    if len(Counter((a["tenet"], a["subject"]) for a in aspects)) != 15 or any(
        count != 3 for count in Counter((a["tenet"], a["subject"]) for a in aspects).values()
    ):
        raise CatalogError("Expected five subjects per tenet and three aspects per subject")
    for aspect in aspects:
        aliases = aspect.get("aliases", [])
        if aliases and (not isinstance(aliases, list) or any(not isinstance(x, str) or not x.strip() for x in aliases)):
            raise CatalogError("Aspect aliases must be nonblank strings")
        extra = set(aspect) - {"id", "ordinal", "tenet", "subject", "label", "aliases"}
        if extra:
            raise CatalogError("Unexpected catalog aspect fields")
    if corpus_bytes is not None:
        traits = parse_corpus_traits(corpus_bytes.decode("utf-8-sig"))
        if len(traits) != 45:
            raise CatalogError("NTI corpus must contain exactly 45 trait headings")
        if [t["label"] for t in traits] != [a["label"] for a in aspects]:
            raise CatalogError("Catalog labels differ from Nosce Te Ipsum corpus headings")
        if any(len(t["rungs"]) != 10 for t in traits):
            raise CatalogError("Each NTI trait requires a 1-to-10 ladder")
    return catalog


def load_ladders():
    ladders = json.loads(LADDERS_PATH.read_text(encoding="utf-8"))
    traits = parse_corpus_traits((REPO_ROOT / CORPUS_PATH).read_bytes().decode("utf-8-sig"))
    if (ladders.get("schema_version") != "1.0" or ladders.get("source") != CORPUS_PATH
            or not isinstance(ladders.get("aspects"), list) or len(ladders["aspects"]) != 45):
        raise CatalogError("Unsupported ladder contract")
    for item, trait, ident in zip(ladders["aspects"], traits, [f"nti-{i:02d}" for i in range(1, 46)]):
        rungs = item.get("rungs")
        if (item.get("id") != ident or item.get("label") != trait["label"]
                or item.get("heading") != trait["heading"]
                or not isinstance(rungs, list) or len(rungs) != 10
                or [r.get("level") for r in rungs] != list(range(1, 11))
                or [r.get("text") for r in rungs] != trait["rungs"]):
            raise CatalogError("Ladder content differs from Nosce Te Ipsum corpus")
    return ladders


def load_catalog():
    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    catalog = validate_catalog(
        catalog,
        (REPO_ROOT / SOURCE_PATH).read_bytes(),
        (REPO_ROOT / CORPUS_PATH).read_bytes(),
    )
    load_ladders()
    return catalog


def aspect_ladder(aspect_id):
    catalog = load_catalog()
    aspect = next((a for a in catalog["aspects"] if a["id"] == aspect_id), None)
    if aspect is None:
        raise CatalogError("Unknown aspect ID")
    ladder = next(item for item in load_ladders()["aspects"] if item["id"] == aspect_id)
    return {"aspect": _core_aspect(aspect), "aliases": aspect.get("aliases", []),
            "heading": ladder["heading"], "rungs": ladder["rungs"]}
