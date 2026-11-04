"""Reviewed-manifest boundary and minimal derived symbol discovery."""

import json
from xml.etree import ElementTree as ET

from .catalog import PACKAGE_ROOT
from .progression import load_manifest, source_report
from .storage import StorageError


def load_symbols():
    mapping = json.loads((PACKAGE_ROOT / 'content/symbols.json').read_text(encoding='utf-8'))
    sections = {s['id'] for s in load_manifest()['sections']}
    symbols = mapping['symbols']
    if (mapping['schema_version'] != '1.0' or type(mapping['approved']) is not bool
            or not symbols or len({s['id'] for s in symbols}) != len(symbols)
            or len({s['element_id'] for s in symbols}) != len(symbols)):
        raise StorageError('Invalid symbol manifest')
    for symbol in symbols:
        if (symbol['face'] not in ('front', 'back') or type(symbol['required']) is not bool
                or symbol['rule'] not in ('all-mapped-sections-confirmed', 'all-nti-aspects-confirmed')
                or symbol['placement'] not in ('draft', 'unresolved', 'reviewed')
                or len(set(symbol['section_ids'])) != len(symbol['section_ids'])
                or not set(symbol['section_ids']) <= sections):
            raise StorageError('Invalid symbol section mapping')
    return mapping


def symbol_projection(state):
    mapping = load_symbols()
    drift = source_report()['review_needed']
    resolved = all(s['section_ids'] and s['placement'] == 'reviewed'
                   for s in mapping['symbols'] if s['required'])
    approved = mapping['approved'] and resolved and not drift
    return mapping, [{
        'id': s['id'], 'required': s['required'],
        'discovered': (s['placement'] != 'unresolved' and (
            all(segment['discovery'] is not None for segment in state['segments'])
            if s['rule'] == 'all-nti-aspects-confirmed' else
            not drift and bool(s['section_ids'])
            and all(ident in state['section_completions'] for ident in s['section_ids'])))
    } for s in mapping['symbols']], approved


def svg_layer(face, flags):
    root = ET.fromstring((PACKAGE_ROOT / 'coin/symbols.svg').read_text(encoding='utf-8'))
    allowed = {'svg', 'g', 'path', 'circle', 'ellipse', 'polygon', 'polyline', 'line', 'text'}
    for node in root.iter():
        if node.tag not in allowed or any(k.startswith('on') or k in ('href', 'style') for k in node.attrib):
            raise StorageError('Symbol SVG contains unsupported markup')
    result = []
    mapping = load_symbols()
    elements = {node.get('id'): node for node in root if node.tag == 'g'}
    if set(elements) != {s['element_id'] for s in mapping['symbols']}:
        raise StorageError('SVG elements do not match symbol manifest')
    for symbol in mapping['symbols']:
        if symbol['face'] != face:
            continue
        node = elements[symbol['element_id']]
        node.set('class', 'coin-symbol ' + ('discovered' if flags[symbol['id']] else 'unrecorded'))
        node.set('aria-label', symbol['label'])
        result.append(ET.tostring(node, encoding='unicode'))
    return ''.join(result)
