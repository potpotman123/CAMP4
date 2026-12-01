"""Compile human stop-passage reviews without converting trial closures into failures.

Offline, deterministic, and append-only with respect to older releases. Human inputs
are the five manual_reason_review_batch files and scoped_history_reviews.json.
No new estimator or phase transition is inferred here.
"""
import collections
import gzip
import hashlib
import io
import json
import re
from pathlib import Path

from reconstruct_public_history_pilot import P, dump, readlines, writelines

D = P / 'data/stop_queue_review_2026-12-01'
S = P / 'sources/stop_queue_review_2026-12-01'
OLD = P / 'data/failed_unresolved_expansion_2026-12-01'
EARLIER = P / 'data/public_history_reconstruction_2026-12-01'
CUTOFF = '2026-11-16'
CLASSES = {
    'programme_stop': 'Explicit programme/development cessation language; focal agent, indication, date and subsequent history still require linkage.',
    'scoped_stop': 'Cessation restricted to an indication, formulation, region, component, or otherwise narrower development scope.',
    'study_only': 'Study closure/design change, sufficient data, or wording insufficient to establish programme cessation.',
    'rights_or_sponsor_exit': 'Sponsor/collaboration/rights exit; same-molecule continuation elsewhere not excluded.',
    'non_drug_development': 'Device, diagnostic, delivery system, generic bioequivalence or other non-originator development context.',
    'investigator_programme': 'Investigator/research-project or study-team development cessation, not established owner-level molecule cessation.',
    'deprioritization': 'Deprioritization/reorganization without unambiguous permanent development cessation.',
    'access_or_supply': 'Supply or compassionate-access change does not itself establish molecule failure.',
    'undecided_or_temporary': 'Temporary hold or undecided future development.',
}


def whitespace(s):
    return ' '.join(s.split())


def prepare_groups(queue, prior):
    """Reproduce the grouping used for human reading; groups are NOT programmes."""
    remaining = [r for r in queue if r['nct_id'] not in prior]
    grouped = collections.defaultdict(list)
    keys = ['nct_id', 'title', 'trial_status', 'current_phase_labels', 'study_start',
            'enrollment', 'last_update_posted', 'conditions', 'lead_sponsor', 'source']
    for r in remaining:
        grouped[whitespace(r['why_stopped'])].append({k: r[k] for k in keys})
    result = []
    for i, (reason, records) in enumerate(sorted(grouped.items(), key=lambda x: min(r['nct_id'] for r in x[1])), 1):
        result.append({'group_id': f'G{i:03}', 'reason': reason, 'records': records})
    return result


def extract_pdfs():
    from pypdf import PdfReader
    outputs = []
    for f in sorted(S.glob('*.meta.json')):
        m = json.loads(f.read_text())
        if m.get('status') != 'retrieved' or 'pdf' not in m.get('content_type', '').lower():
            continue
        raw = gzip.decompress((S/m['raw_file']).read_bytes())
        assert hashlib.sha256(raw).hexdigest() == m['sha256']
        reader = PdfReader(io.BytesIO(raw))
        text = '\n'.join(f'\n[PDF PAGE {i+1}]\n' + (page.extract_text() or '') for i, page in enumerate(reader.pages))
        out = S/(m['id']+'.txt')
        out.write_text(text)
        outputs.append({'id': m['id'], 'pages': len(reader.pages), 'method': 'pypdf embedded text; no OCR',
                        'raw_sha256': m['sha256'], 'text_sha256': hashlib.sha256(text.encode()).hexdigest(),
                        'text_file': str(out.relative_to(P))})
    dump(D/'pdf_extraction_manifest.json', outputs)


def main():
    queue = json.loads((OLD/'programme_stop_review_queue.json').read_text())
    old_reviews = json.loads((OLD/'stop_passage_adjudications.json').read_text())
    earlier_reviews = json.loads((EARLIER/'registry_stop_passage_adjudications.json').read_text())
    prior = {r['nct_id']: (str((EARLIER/'registry_stop_passage_adjudications.json').relative_to(P)), r) for r in earlier_reviews}
    prior.update({r['nct_id']: (str((OLD/'stop_passage_adjudications.json').relative_to(P)), r) for r in old_reviews})
    groups = prepare_groups(queue, prior)
    saved = json.loads((D/'reason_groups.json').read_text())
    assert groups == saved, 'Human reading groups changed; do not silently relabel reviews'
    assert len(groups) == 516 and sum(len(g['records']) for g in groups) == 644
    manual = {}
    for f in sorted(D.glob('manual_reason_review_batch_*.json')):
        b = json.loads(f.read_text())
        for cls, ids in b['classes'].items():
            assert cls in CLASSES
            for num in ids.split():
                gid = f'G{int(num):03}'
                assert gid not in manual
                manual[gid] = {'classification': cls, 'review_note': b['notes'].get(gid, ''),
                               'review_file': str(f.relative_to(P)), 'review_basis': b['review_basis']}
    assert set(manual) == {g['group_id'] for g in groups}
    trial_groups = {r['nct_id']: g for g in groups for r in g['records']}
    guardrails = json.loads((D/'manual_guardrails.json').read_text())
    assert set(guardrails) <= {g['group_id'] for g in groups}

    # Validate actual archived wording and source hashes, page by page (no network).
    byfile = collections.defaultdict(list)
    for r in queue:
        byfile[r['source']['file']].append(r)
    protocol = {}
    for file, rows in sorted(byfile.items()):
        raw = gzip.decompress((P/file).read_bytes())
        digest = hashlib.sha256(raw).hexdigest()
        data = json.loads(raw)
        for row in rows:
            assert digest == row['source']['decoded_sha256']
            p = data['studies'][int(row['source']['pointer'].split('/')[2])]['protocolSection']
            assert p['identificationModule']['nctId'] == row['nct_id']
            assert whitespace(p['statusModule']['whyStopped']) == whitespace(row['why_stopped'])
            protocol[row['nct_id']] = p

    ledger = []
    for r in sorted(queue, key=lambda r: r['nct_id']):
        nct = r['nct_id']
        if nct in trial_groups:
            g = trial_groups[nct]
            review = dict(manual[g['group_id']], group_id=g['group_id'], review_origin='this_release')
        else:
            file, previous = prior[nct]
            assert whitespace(previous['why_stopped']) == whitespace(r['why_stopped']), nct
            review = {'group_id': None, 'review_origin': 'previous_release_wording_rechecked',
                      'classification': previous.get('disposition') or previous.get('review_decision'),
                      'review_note': previous.get('review_note') or previous.get('review_reason'),
                      'review_file': file,
                      'review_basis': 'Prior individual review retained after exact whitespace-normalized passage comparison.'}
        posted = r.get('last_update_posted')
        pre = bool(posted and posted <= CUTOFF)
        enrollment = r.get('enrollment', {})
        row = {k: v for k, v in r.items() if k not in ['candidate_products', 'disposition']}
        row.update(review)
        row.update({
            'additional_manual_guardrails': guardrails.get(review['group_id'], []),
            'source_url': f'https://clinicaltrials.gov/study/{nct}',
            'interventions': protocol[nct].get('armsInterventionsModule', {}).get('interventions', []),
            'product_candidates': r['candidate_products'],
            'source_version_pre_cutoff': pre,
            'source_version_gate': 'eligible_historical_evidence' if pre else 'post_cutoff_or_undated_holdout',
            'historical_stop_date': None,
            'historical_stop_known_by': posted if pre else None,
            'actual_zero_enrollment': enrollment.get('type') == 'ACTUAL' and enrollment.get('count') == 0,
            'withdrawn_trial': r['trial_status'] == 'WITHDRAWN',
            'phase_labels_are_not_transition_dates': True,
            'review_is_full_programme_history_adjudication': False,
            'current_molecule_status_inferred': False,
            'accepted_indication_links_from_this_passage_review': [],
        })
        ledger.append(row)
    dump(D/'reviewed_trial_passages.json', ledger)
    dump(D/'review_codebook.json', {'classes_for_new_reviews': CLASSES, 'unit': 'trial record, grouped only for reading identical stop wording',
        'cutoff': CUTOFF, 'group_review_limit': 'Every distinct statement and displayed trial titles read; not every full protocol or every complete molecule history independently reviewed.',
        'warning': 'A review disposition is evidence classification, not a terminal programme outcome. Prior classifications retain their original codebook.'})

    source_specs = json.loads((D/'document_evidence_index.json').read_text())
    web_sources = {r['id']: r for r in json.loads((S/'web_source_observations.json').read_text())}
    document_evidence = {}
    for spec in source_specs:
        sid = spec['id']
        if sid in web_sources:
            document_evidence[sid] = dict(web_sources[sid], **spec)
            continue
        meta = json.loads((S/(sid+'.meta.json')).read_text())
        assert meta['status'] == 'retrieved' and meta['http_status'] == 200
        raw = gzip.decompress((S/meta['raw_file']).read_bytes())
        assert hashlib.sha256(raw).hexdigest() == meta['sha256']
        lines = (S/(sid+'.txt')).read_text().splitlines()
        locators = []
        for anchor in spec['anchors']:
            matches = [i+1 for i, line in enumerate(lines) if anchor.lower() in line.lower()]
            assert matches, (sid, anchor)
            locators.append({'anchor': anchor, 'text_lines_1_based': matches})
        document_evidence[sid] = dict(spec, url=meta['url'], raw_file=str((S/meta['raw_file']).relative_to(P)),
            raw_sha256=meta['sha256'], text_file=str((S/(sid+'.txt')).relative_to(P)),
            retrieved_at=meta['retrieved_at'], raw_document_archived=True, locators=locators)
    dump(D/'primary_document_evidence.json', list(document_evidence.values()))

    # Only explicit human scope decisions can promote a vendor pair; generic
    # intervention/name matches remain discovery links for ALL its indications.
    cards = json.loads((D/'scoped_history_reviews.json').read_text())
    scope_reviews = json.loads((D/'pair_scope_reviews.json').read_text())
    accepted_by_pair = collections.defaultdict(list)
    tentative_by_pair = collections.defaultdict(list)
    evidence_by_trial = collections.defaultdict(list)
    ledger_by_nct = {r['nct_id']: r for r in ledger}
    enriched_cards = []
    for card in cards:
        sources = []
        for sid in card['document_source_ids']:
            source = document_evidence[sid]
            assert source['available_by'] <= CUTOFF, sid
            sources.append(source)
        for nct in card['registry_nct_ids']:
            row = ledger_by_nct[nct]
            assert row['source_version_pre_cutoff'], nct
            sources.append({'id': nct, 'url': row['source_url'], 'archive_pointer': row['source'],
                            'available_by': row['last_update_posted'], 'source_role': 'sponsor/investigator registry statement'})
        assert sources
        enriched_cards.append(dict(card, sources=sources))
        for link in card['vendor_pair_links']:
            (accepted_by_pair if link['relationship'] == 'same_therapeutic_indication' else tentative_by_pair)[link['candidate_pair_id']].append(card['evidence_id'])
        for nct in card['registry_nct_ids']:
            evidence_by_trial[nct].append(card['evidence_id'])
    dump(D/'scoped_history_evidence.json', enriched_cards)
    scope_by_pair = collections.defaultdict(list)
    for s in scope_reviews:
        scope_by_pair[s['candidate_pair_id']].append(s['scope_review_id'])
    candidate_by_product = collections.defaultdict(list)
    for row in ledger:
        for product in row['product_candidates']:
            candidate_by_product[product['vendor_product_id']].append(row)
    for row in ledger:
        row['scoped_history_evidence_ids'] = evidence_by_trial[row['nct_id']]
    dump(D/'reviewed_trial_passages.json', ledger)

    touched = collections.Counter()
    source_rows = []
    seen_pairs = set()
    def inventory():
        for row in readlines(OLD/'adjudicated_full_inventory_queue.jsonl.gz'):
            pair = row['candidate_pair_id']; seen_pairs.add(pair); source_rows.extend(row['source_rows'])
            linked = candidate_by_product.get(row['vendor_product_id'], [])
            row['stop_wording_review'] = {
                'candidate_trial_records': len(linked),
                'classified_trial_records': len(linked),
                'pre_cutoff_candidate_trial_records': sum(x['source_version_pre_cutoff'] for x in linked),
                'classification_counts': dict(sorted(collections.Counter(x['classification'] for x in linked).items())),
                'scope': 'product-level discovery only; does not establish this indication or focal treatment',
            }
            row['new_scoped_history_evidence_ids'] = accepted_by_pair[pair]
            row['narrower_or_ambiguous_scope_evidence_ids'] = tentative_by_pair[pair]
            row['new_scope_review_ids'] = scope_by_pair[pair]
            if linked: touched['pairs_with_reviewed_product_level_candidates'] += 1
            if accepted_by_pair[pair]: touched['pairs_with_exact_indication_evidence'] += 1
            if tentative_by_pair[pair]: touched['pairs_with_narrower_or_ambiguous_scope_evidence'] += 1
            if scope_by_pair[pair]: touched['pairs_with_specific_scope_warnings'] += 1
            # Deliberately preserve previous adjudicated_current_status. New event
            # evidence is not automatically a cutoff-wide permanent-failure verdict.
            assert row['phase_view_ready'] is False and row['entry_view_ready'] is False
            yield row
    writelines(D/'adjudicated_full_inventory_queue.jsonl.gz', inventory())
    assert len(seen_pairs) == 199342
    assert len(source_rows) == len(set(source_rows)) == 350769
    assert set(accepted_by_pair) | set(tentative_by_pair) | set(scope_by_pair) <= seen_pairs

    # The next queue retains every record but prioritizes unresolved history work,
    # separating non-failure wording and timestamp holdouts from strong stop leads.
    def priority(row):
        if not row['source_version_pre_cutoff']: return 'post_cutoff_version_recovery'
        if row['scoped_history_evidence_ids']: return 'history_evidence_added_dates_and_entry_still_needed'
        if row['classification'] in ['programme_stop', 'scoped_stop', 'explicit_historical_programme_stop', 'documented_programme_stop']:
            return 'focal_indication_and_restart_review'
        return 'scope_or_nonfailure_followup_if_needed'
    followup = [{'nct_id': row['nct_id'], 'classification': row['classification'], 'next_work': priority(row),
                 'group_id': row['group_id'], 'vendor_product_candidate_ids': [p['vendor_product_id'] for p in row['product_candidates']],
                 'source': row['source'], 'scoped_history_evidence_ids': row['scoped_history_evidence_ids']} for row in ledger]
    dump(D/'remaining_history_queue.json', followup)
    new = [r for r in ledger if r['review_origin'] == 'this_release']
    metas = [json.loads(p.read_text()) for p in S.glob('*.meta.json')]
    acquisition = json.loads((S/'manifest.json').read_text())
    summary = {
        'cutoff': CUTOFF, 'source_snapshot_retrieved': '2026-12-01',
        'full_inventory_candidate_pairs': len(seen_pairs), 'original_source_rows_preserved': len(source_rows),
        'priority_stop_queue_records': len(queue), 'previous_reviews_revalidated': len(ledger)-len(new),
        'new_trial_records_reviewed': len(new), 'new_distinct_statements_reviewed': len(groups),
        'unreviewed_statements_remaining': 0,
        'new_record_classification_counts': dict(sorted(collections.Counter(r['classification'] for r in new).items())),
        'new_group_classification_counts': dict(sorted(collections.Counter(x['classification'] for x in manual.values()).items())),
        'new_post_cutoff_or_undated_records': [r['nct_id'] for r in new if not r['source_version_pre_cutoff']],
        'new_records_without_vendor_product_match': sum(not r['product_candidates'] for r in new),
        'all_queue_followup_counts': dict(sorted(collections.Counter(r['next_work'] for r in followup).items())),
        'scoped_history_records_added': len(cards), 'molecules_with_scoped_history_records': len({c['vendor_product_id'] for c in cards}),
        'scoped_records_with_company_or_regulator_corroboration': sum(bool(c['document_source_ids']) for c in cards),
        'retrieved_primary_documents': sum(m.get('status') == 'retrieved' for m in metas),
        'raw_document_http_errors': sum(m.get('status') == 'http_error' for m in metas),
        'company_host_circuit_skips': sum(x.get('status') == 'skipped_blocked_host' for x in acquisition),
        **dict(touched),
        'new_phase_transition_observations': 0, 'new_pos_estimate': None,
        'full_dataset_cleaning_complete': False,
        'limit': 'All 644 remaining stop statements reviewed; complete programme identity, indication enrollment, earliest entry, restart checks and dated transitions are NOT complete for the full inventory.',
    }
    dump(D/'summary.json', summary)
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    extract_pdfs()
    main()
