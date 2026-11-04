"""Canonical aspect index, pinned to the source instrument, with no personal IO."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re


PACKAGE_ROOT = Path(__file__).resolve().parent
REPO_ROOT = PACKAGE_ROOT.parents[1]
SOURCE_PATH = "operations/instruments/self-assessment.md"
CATALOG_PATH = PACKAGE_ROOT / "content" / "aspects.json"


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


def validate_catalog(catalog, source_bytes):
    if set(catalog) != {"schema_version", "source", "aspects"} or catalog["schema_version"] != "1.0":
        raise CatalogError("Unsupported catalog contract")
    if catalog["source"] != {"path": SOURCE_PATH, "sha256": source_fingerprint(source_bytes)}:
        raise CatalogError("Instrument changed: review catalog and source hash together")
    aspects = catalog["aspects"]
    if not isinstance(aspects, list) or len(aspects) != 45:
        raise CatalogError("Expected exactly 45 aspects")
    if aspects != parse_instrument(source_bytes.decode("utf-8-sig")):
        raise CatalogError("Catalog labels/grouping differ from canonical instrument")
    if [a["id"] for a in aspects] != [f"nti-{i:02d}" for i in range(1, 46)]:
        raise CatalogError("Aspect IDs/order must remain nti-01 through nti-45")
    if Counter(a["tenet"] for a in aspects) != {"Love": 15, "Strength": 15, "Vision": 15}:
        raise CatalogError("Each tenet requires 15 aspects")
    if len(Counter((a["tenet"], a["subject"]) for a in aspects)) != 15 or any(
        count != 3 for count in Counter((a["tenet"], a["subject"]) for a in aspects).values()
    ):
        raise CatalogError("Expected five subjects per tenet and three aspects per subject")
    return catalog


def load_catalog():
    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    return validate_catalog(catalog, (REPO_ROOT / SOURCE_PATH).read_bytes())
