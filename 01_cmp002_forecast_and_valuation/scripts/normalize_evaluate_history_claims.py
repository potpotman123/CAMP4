"""Deduplicate vendor date claims and audit listing-level status disagreements.

Preserves the first cleaning release. Claims are not phase events or programmes.
No network, no outcome imputation, no cross-product molecule merges.
"""
import collections
import csv
import gzip
import hashlib
import json
from pathlib import Path

from clean_evaluate_inventory import parse_status

P = Path(__file__).resolve().parents[1]
BASE = P / 'data/evaluate_cleaning_2026-12-01'
OUT = P / 'data/evaluate_history_claims_2026-12-01'
RAW = P / 'sources/evaluate_expansion_2026-11-19/all_status_all_indications.csv.gz'


def read(name):
    with gzip.open(BASE / name, 'rt') as f:
        for line in f:
            yield json.loads(line)


def write(name, records):
    with (OUT / name).open('wb') as f:
        with gzip.GzipFile(filename='', mode='wb', fileobj=f, mtime=0) as z:
            for r in records:
                z.write((json.dumps(r, ensure_ascii=False, separators=(',', ':'))+'\n').encode())


def main():
    OUT.mkdir(exist_ok=True)
    pairs = {r['candidate_pair_id']: r for r in read('candidate_programmes.jsonl.gz')}
    key_to_pair = {(r['vendor_product_id'], r['vendor_indication']): k for k,r in pairs.items()}
    source_map = {}
    disputed = {k for k,r in pairs.items() if 'active_abandoned_conflict' in r['flags']}
    listing_states = collections.defaultdict(dict)
    with gzip.open(RAW, 'rt', encoding='utf-8-sig') as f:
        for rownum,r in enumerate(csv.DictReader(f), 2):
            cp = key_to_pair[r['Unique Product Records|Record Id'], r['Indication Level 3']]
            source_map[rownum] = (r['Products|Record Id'], r['Company'])
            if cp in disputed:
                key = (r['Products|Record Id'], r['Company'], r['WW Indication Status (Current)'], r['USA Indication Status (Current)'])
                o = listing_states[cp].setdefault(key, {
                    'vendor_listing_id': key[0], 'company': key[1], 'ww_status': key[2],
                    'us_status': key[3], 'parsed_ww': parse_status(key[2]), 'source_rows': []})
                o['source_rows'].append(rownum)

    adjud = json.loads((BASE / 'bounded_source_adjudications.json').read_text())['records']
    claims = {}
    observation_ids = set()
    for r in read('date_observations.jsonl.gz'):
        assert r['observation_id'] not in observation_ids
        observation_ids.add(r['observation_id'])
        scope_id = r['candidate_pair_id'] if r['scope']=='candidate_pair' else r['vendor_product_id']
        key = (r['scope'], scope_id, r['source_field'], r['raw_date'])
        c = claims.setdefault(key, {
            'claim_id': 'EVCLAIM-'+hashlib.sha256(json.dumps(key).encode()).hexdigest()[:20],
            'vendor_product_id': r['vendor_product_id'], 'scope': r['scope'],
            'scope_id': scope_id, 'source_field': r['source_field'], 'date_meaning': r['date_meaning'],
            'raw_date': r['raw_date'], 'parsed_date': r['parsed_date'],
            'source_snapshot': '2026-11-19', 'analysis_cutoff': '2026-11-16',
            'source_observation_ids': [], 'source_rows': set(), 'source_listing_ids': set(),
            'source_companies': set(), 'displayed_on_candidate_pairs': set(), 'comment_variants': set(),
            'issues': set(), 'evidence_grade': 'vendor_claim_unverified',
            'accepted_analysis_event': False,
            'clinical_entry_established': False,
            'reason_not_analysis_event': 'Programme identity, eligibility and dated phase episodes not adjudicated.'})
        c['source_observation_ids'].append(r['observation_id'])
        c['source_rows'].add(r['source_row'])
        listing,company = source_map[r['source_row']]
        c['source_listing_ids'].add(listing); c['source_companies'].add(company)
        c['displayed_on_candidate_pairs'].add(r['candidate_pair_id'])
        if r['comment']: c['comment_variants'].add(r['comment'])
        c['issues'].update(r['issues'])

    counts = collections.Counter()
    frozen_counts = collections.Counter()
    primary_checks = []
    for key,c in sorted(claims.items()):
        for k,v in list(c.items()):
            if isinstance(v,set): c[k] = sorted(v)
        c['source_observation_count'] = len(c['source_observation_ids'])
        c['displayed_candidate_pair_count'] = len(c['displayed_on_candidate_pairs'])
        c['date_precision'] = 'unverified_day_string' if c['parsed_date'] else 'not_established'
        # A formatted end-of-period date does not establish exact day precision.
        c['period_end_precision_review'] = bool(c['parsed_date'] and c['parsed_date'][5:] in {'03-31','06-30','09-30','12-31'})
        c['temporal_class'] = ('future_at_snapshot' if 'after_source_snapshot' in c['issues'] else
                               'post_cutoff_pre_snapshot' if 'after_planned_outcome_cutoff' in c['issues'] else
                               'undated_or_unparsed' if not c['parsed_date'] else 'past_vendor_claim_unverified')
        c['approval_scope_inference_permitted'] = False
        if c['scope']=='vendor_product':
            c['scope_warning'] = ('Product IND filing does not establish first patient dosed or any indication entry.'
                if c['source_field']=='US IND Filing Date' else
                'Product approval cannot be propagated to the displayed indication rows.')
        else:
            c['scope_warning'] = 'Source indication label can be broader than the approved population.'
            a = adjud.get(c['scope_id'])
            if a and c['source_field']=='FDA Approval Date (Indication)':
                matched_date = a.get('event_date',a.get('event_date_rejected_for_pair'))
                if matched_date == c['parsed_date']:
                    c['primary_source_review'] = a
                    c['evidence_grade'] = a['decision']
                    primary_checks.append({'claim_id':c['claim_id'],'candidate_pair_id':c['scope_id'],'review':a['decision']})
        counts[c['source_field']] += 1
        frozen_counts[c['temporal_class']] += 1

    audits = []
    types = collections.Counter()
    for cp,items in sorted(listing_states.items()):
        entries = list(items.values())
        active = [r for r in entries if r['parsed_ww']['disposition']=='current_listing' and r['parsed_ww']['stage'] in {'Phase I','Phase II','Phase III','Filed','Approved','Marketed'}]
        abandoned = [r for r in entries if r['parsed_ww']['disposition']=='abandoned' and r['parsed_ww']['clinical_or_market_signal']]
        # Keep product-research discontinuation signals distinct from clinical-only conflicts.
        any_abandoned = [r for r in entries if r['parsed_ww']['disposition']=='abandoned']
        overlapping_companies = sorted({r['company'] for r in active} & {r['company'] for r in any_abandoned})
        overlapping_listings = sorted({r['vendor_listing_id'] for r in active} & {r['vendor_listing_id'] for r in any_abandoned})
        kind = ('same_listing_disagreement' if overlapping_listings else
                'same_company_different_listing_disagreement' if overlapping_companies else
                'different_company_dispositions' if active and any_abandoned else
                'original_conflict_signal_needs_scope_review')
        types[kind] += 1
        audits.append({'candidate_pair_id':cp,'names':pairs[cp]['names'],
                      'indication':pairs[cp]['vendor_indication'], 'conflict_pattern':kind,
                      'same_company':overlapping_companies,'same_listing':overlapping_listings,
                      'active_clinical_listings':len(active), 'abandoned_clinical_listings':len(abandoned),
                      'listing_evidence':entries,'programme_outcome':'not_adjudicated',
                      'interpretation':'Concurrent company listings are not a dated transition; licensing/restarts and stale coverage require adjudication.'})

    write('date_claims.jsonl.gz', (c for _,c in sorted(claims.items())))
    write('listing_status_disagreements.jsonl.gz', audits)
    assert sum(c['source_observation_count'] for c in claims.values()) == len(observation_ids)
    assert len(audits)==len(disputed)
    assert not any(c['accepted_analysis_event'] for c in claims.values())
    summary = {
        'execution_date':'2026-12-01','source_snapshot':'2026-11-19','analysis_cutoff':'2026-11-16',
        'source_date_observations':len(observation_ids),'distinct_scoped_vendor_date_claims':len(claims),
        'repeated_observations_grouped':len(observation_ids)-len(claims),
        'claims_by_field':dict(counts),'claims_by_temporal_class':dict(frozen_counts),
        'product_claims_displayed_on_multiple_indications':sum(c['scope']=='vendor_product' and c['displayed_candidate_pair_count']>1 for c in claims.values()),
        'primary_review_annotations_reconciled':primary_checks,
        'status_conflict_candidates':len(audits),'status_conflict_patterns':dict(types),
        'accepted_phase_transitions':0,'new_outcome_classifications':0,'new_pos_estimate':None,
        'all_source_observations_reconciled':True,'all_prior_candidates_preserved':len(pairs),
        'interpretation':'Distinct claims are neither independent evidence nor eligible programme/event denominators. Product scope remains product scope.',
        'input_sha256':{n:hashlib.sha256((BASE/n).read_bytes()).hexdigest() for n in ['date_observations.jsonl.gz','candidate_programmes.jsonl.gz','bounded_source_adjudications.json']}}
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
