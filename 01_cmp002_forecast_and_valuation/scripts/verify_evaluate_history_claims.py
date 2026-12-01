"""Audit the claim release against original observations and preserved candidates."""
import collections
import gzip
import hashlib
import json
from pathlib import Path

P = Path(__file__).resolve().parents[1]
BASE = P/'data/evaluate_cleaning_2026-12-01'
OUT = P/'data/evaluate_history_claims_2026-12-01'


def read(path):
    with gzip.open(path,'rt') as f:
        return [json.loads(s) for s in f]


def main():
    original = {r['observation_id']:r for r in read(BASE/'date_observations.jsonl.gz')}
    candidates = {r['candidate_pair_id']:r for r in read(BASE/'candidate_programmes.jsonl.gz')}
    claims = read(OUT/'date_claims.jsonl.gz')
    used = collections.Counter()
    ids = set()
    for c in claims:
        assert c['claim_id'] not in ids
        ids.add(c['claim_id'])
        used.update(c['source_observation_ids'])
        obs = [original[x] for x in c['source_observation_ids']]
        assert set(c['source_rows']) == {r['source_row'] for r in obs}
        assert set(c['displayed_on_candidate_pairs']) == {r['candidate_pair_id'] for r in obs}
        assert set(c['comment_variants']) == {r['comment'] for r in obs if r['comment']}
        assert all(c[k]==r[k] for r in obs for k in ['raw_date','parsed_date','source_field','vendor_product_id','scope'])
        if c['scope']=='candidate_pair':
            assert c['displayed_on_candidate_pairs']==[c['scope_id']]
        else:
            assert c['scope_id']==c['vendor_product_id']
        assert not c['accepted_analysis_event'] and not c['clinical_entry_established']
        assert c['temporal_class']!='future_at_snapshot' or c['parsed_date']>'2026-11-19'
    assert set(used)==set(original) and set(used.values())=={1}
    audited = read(OUT/'listing_status_disagreements.jsonl.gz')
    expected = {k for k,r in candidates.items() if 'active_abandoned_conflict' in r['flags']}
    assert {r['candidate_pair_id'] for r in audited}==expected
    assert len(audited)==len(expected)
    for r in audited:
        assert r['programme_outcome']=='not_adjudicated'
        for listing in r['listing_evidence']:
            assert set(listing['source_rows']) <= set(candidates[r['candidate_pair_id']]['source_rows'])
    summary = json.loads((OUT/'summary.json').read_text())
    assert all(hashlib.sha256((BASE/n).read_bytes()).hexdigest()==v for n,v in summary['input_sha256'].items())
    assert len(candidates)==199342
    result = {'all_checks_passed':True,'original_observations_reconciled_exactly_once':len(original),
        'distinct_claim_ids':len(ids),'conflict_candidates_reconciled':len(audited),
        'original_candidates_preserved':len(candidates),'input_hashes_unchanged':True,
        'scope_date_comment_and_source_links_verified':True,
        'outcomes_or_clinical_entry_imputed':False,
        'validation_limit':'Mechanical integrity checks; not independent clinical validation of vendor claims.'}
    (OUT/'verification.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
