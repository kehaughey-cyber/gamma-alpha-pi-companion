"""Explicit corpus checkpoints on the existing recoverable transaction store."""

import json
from uuid import UUID, uuid5

from .catalog import PACKAGE_ROOT, REPO_ROOT, source_fingerprint
from .storage import StorageError


def load_manifest():
    manifest = json.loads((PACKAGE_ROOT / 'content/sections.json').read_text(encoding='utf-8'))
    ids = [s['id'] for s in manifest['sections']]
    if manifest['schema_version'] != '1.0' or len(ids) != len(set(ids)):
        raise StorageError('Invalid corpus section manifest')
    return manifest


def source_report(manifest=None):
    manifest = manifest or load_manifest()
    changed = [b['id'] for b in manifest['books']
               if source_fingerprint((REPO_ROOT / b['path']).read_bytes()) != b['source_hash']]
    return {'review_needed': bool(changed), 'changed_books': changed,
            'policy': 'Retain IDs and saved work; review changed sources before advancing.'}


def _record(store, state, record_id):
    descriptor = next(r for r in state['records'] if r['id'] == record_id)
    return json.loads(store.path(descriptor['path']).read_text(encoding='utf-8'))


def find_reflection(store, state, section_id, source_hash):
    """Most recent saved reflection for this section at this source version, if any.

    Completion validates against this rather than the single live checkpoint pointer,
    so a man may reflect on several sections in a sitting and seal any of them when he
    is ready, without re-pointing. Derived record views are repaired from authoritative
    history before this runs; non-JSON records (e.g. NTI answers) and unreadable files
    are skipped rather than trusted.
    """
    for descriptor in reversed(state['records']):
        try:
            body = json.loads(store.path(descriptor['path']).read_text(encoding='utf-8'))
        except (ValueError, OSError):
            continue
        if (isinstance(body, dict) and body.get('stage') == 'reflection'
                and body.get('section_id') == section_id and body.get('source_hash') == source_hash):
            return descriptor['id']
    return None


def _book_role(manifest, book_id):
    book = next((b for b in manifest['books'] if b['id'] == book_id), None)
    return None if book is None else book.get('role', 'main')


def _next_in_books(state, sections, book_ids):
    allowed = set(book_ids)
    return next((s['id'] for s in sections
                 if s['book_id'] in allowed and s['id'] not in state['section_completions']), None)


def walk_status(state, manifest=None):
    manifest = manifest or load_manifest()
    sections = manifest['sections']
    main_ids = [b['id'] for b in manifest['books'] if b.get('role', 'main') == 'main']
    elective_ids = [b['id'] for b in manifest['books'] if b.get('role') == 'elective']
    gated_ids = [b['id'] for b in manifest['books'] if b.get('role') == 'gated']
    main_complete = all(
        s['id'] in state['section_completions'] for s in sections if s['book_id'] in main_ids)
    return {
        'main_walk': main_ids,
        'main_complete': main_complete,
        'elective_books': elective_ids,
        'gated_books': gated_ids,
        'guide_method_authorized': state['profile']['guide_method_authorized_at'] is not None,
    }


def select_section(state, section_id=None, manifest=None):
    manifest = manifest or load_manifest()
    sections = manifest['sections']
    by_id = {s['id']: s for s in sections}
    if section_id is None:
        selected = state['progression']['section_id']
        if selected and selected not in state['section_completions']:
            section_id = selected
        elif selected and selected in by_id:
            current_book = by_id[selected]['book_id']
            role = _book_role(manifest, current_book)
            if role in ('elective', 'gated'):
                section_id = _next_in_books(state, sections, [current_book])
            else:
                main_ids = [b['id'] for b in manifest['books'] if b.get('role', 'main') == 'main']
                section_id = _next_in_books(state, sections, main_ids)
        else:
            main_ids = [b['id'] for b in manifest['books'] if b.get('role', 'main') == 'main']
            section_id = _next_in_books(state, sections, main_ids)
    if section_id is None:
        return None
    section = next((s for s in sections if s['id'] == section_id), None)
    if section is None:
        raise StorageError('Unknown corpus section ID; review the manifest without resetting progress')
    if section['book_id'] == 'book-06' and state['profile']['guide_method_authorized_at'] is None:
        raise StorageError('Big Brother method requires an explicit human authorization declaration')
    return section


def corpus_info(store, section_id=None, include_text=False):
    state = store.load()
    manifest = load_manifest()
    report = source_report(manifest)
    indexed_ids = {s['id'] for s in manifest['sections']}
    missing_checkpoint = (section_id is None and state['progression']['section_id'] is not None
                          and state['progression']['section_id'] not in indexed_ids)
    section = None if missing_checkpoint else select_section(state, section_id, manifest)
    checkpoint = None
    ref = state['progression']['checkpoint_record_id']
    if ref:
        saved = _record(store, state, ref)
        # Startup summaries never disclose private reflection words.
        checkpoint = {k: saved[k] for k in ('section_id', 'stage', 'source_hash')}
    stale = []
    by_id = {s['id']: s for s in manifest['sections']}
    for ident, completion in state['section_completions'].items():
        saved = _record(store, state, completion['confirmation_record_id'])
        if ident not in by_id or saved.get('source_hash') != by_id[ident]['source_hash']:
            stale.append(ident)
    if checkpoint and (checkpoint['section_id'] not in by_id or
                       checkpoint['source_hash'] != by_id[checkpoint['section_id']]['source_hash']):
        stale.append(checkpoint['section_id'])
    report['saved_sections_needing_review'] = sorted(set(stale))
    report['review_needed'] = report['review_needed'] or bool(stale)
    result = {'revision': state['revision'], 'section': section, 'checkpoint': checkpoint,
              'completed_sections': len(state['section_completions']), 'source_review': report,
              'walk': walk_status(state, manifest)}
    if include_text and section:
        if report['review_needed']:
            raise StorageError('Corpus source changed; review migration report with corpus next before reading indexed text')
        book = next(b for b in manifest['books'] if b['id'] == section['book_id'])
        lines = (REPO_ROOT / book['path']).read_text(encoding='utf-8-sig').splitlines()
        result['text'] = '\n'.join(lines[section['start_line']-1:section['end_line']])+'\n'
        if checkpoint and checkpoint['section_id'] == section['id']:
            result['saved_work'] = _record(store, state, ref)
    return result


def apply_progression(request, state, stamp, records, payload, store):
    """Called inside the shared writer lock. Never writes files directly."""
    ident = lambda purpose: str(uuid5(UUID(request['command_id']), purpose))
    action = request['action']
    record_id = ident('corpus-record')
    descriptor = {'id': record_id, 'path': f'records/{record_id}.md', 'created_at': stamp}
    if action == 'corpus.authorize':
        if state['profile']['guide_method_authorized_at'] is not None:
            raise StorageError('Guide authorization declaration already recorded')
        state['profile']['guide_method_authorized_at'] = stamp
        body = {'basis': request['basis'], 'declaration': request['declaration']}
        event_type = 'guide_authorized'
    else:
        manifest = load_manifest()
        if source_report(manifest)['review_needed']:
            raise StorageError('Corpus source changed; review and update manifest before recording progress')
        section = select_section(state, request['section_id'], manifest)
        if request['source_hash'] != section['source_hash']:
            raise StorageError('Section source version changed; reread before recording progress')
        if section['id'] in state['section_completions']:
            raise StorageError('Section already completed; no implicit reopen or duplicate completion')
        body = {'section_id': section['id'], 'source_hash': section['source_hash']}
        payload['section_id'] = section['id']
        if action == 'corpus.checkpoint':
            body.update(stage=request['stage'], text=request['text'])
            event_type = 'section_checkpoint'
        else:
            reflection_id = find_reflection(store, state, section['id'], section['source_hash'])
            if reflection_id is None:
                raise StorageError('Save a reflection on this section version before confirming completion')
            # Any saved reflection for this section version qualifies, not only the live pointer,
            # so earlier reflected sections can be sealed without re-pointing or duplicate records.
            body.update(stage='complete', confirmation=request['confirmation'],
                        checkpoint_record_id=reflection_id)
            state['section_completions'][section['id']] = {
                'completed_at': stamp, 'confirmation_record_id': record_id}
            event_type = 'section_completed'
        state['progression'] = {'section_id': section['id'], 'checkpoint_record_id': record_id}
        state['active_session']['checkpoint'] = {'section_id': section['id'], 'aspect_id': None, 'question': None}
        state['active_session']['focus_aspect_id'] = None
    state['records'].append(descriptor)
    records.append({**descriptor, 'markdown': json.dumps(body, ensure_ascii=False, sort_keys=True)})
    payload['record_id'] = record_id
    return event_type
