"""Independent reconciliation and semantic safeguards for catalogue cleaning."""
import collections
import csv
import gzip
import hashlib
import json
from pathlib import Path
import clean_evaluate_inventory as c

O=c.OUT
def read(name): return c.read_lines(O/name)

def main():
    checks={}
    old={r['candidate_pair_id']:r for r in c.read_lines(c.OLD/'candidate_pairs.jsonl.gz')}
    cleaned={r['candidate_pair_id']:r for r in read('candidate_programmes.jsonl.gz')}
    assert old.keys()==cleaned.keys()
    assert len(old)==199342
    all_rows=[]
    for key,p in old.items():
        x=cleaned[key]
        assert p['source_rows']==x['source_rows']
        assert p['ww_statuses']==x['raw_ww_statuses']
        assert p['us_statuses']==x['raw_us_statuses']
        assert p['fda_indication_dates']==x['vendor_indication_approval_dates']
        assert p['fda_product_dates']==x['vendor_product_approval_dates']
        assert p['ind_dates']==x['vendor_product_ind_filing_dates']
        assert x['canonical_programme_id'] is None and x['canonical_molecule_id'] is None
        assert not x['phase_view_ready'] and not x['entry_view_ready']
        assert not x['confirmed_exclusion']
        all_rows.extend(x['source_rows'])
    assert sorted(all_rows)==list(range(2,350771))
    checks['all_candidates_statuses_dates_and_row_links_preserved']=True
    checks['every_source_row_mapped_exactly_once']=True
    products={r['vendor_product_id']:r for r in read('vendor_products.jsonl.gz')}
    inds={r['indication_id']:r for r in json.loads((O/'indication_crosswalk.json').read_text())}
    assert len(products)==116650 and len(inds)==853
    for p in cleaned.values():
        assert p['vendor_product_id'] in products and p['indication_id'] in inds
        assert p['vendor_indication']==inds[p['indication_id']]['vendor_label']
    checks['all_entity_references_valid']=True
    # Independently join every new mapping back to the actual raw source.
    mappings=iter(read('source_row_map.jsonl.gz'));n=0
    with gzip.open(c.SRC,'rt',encoding='utf-8-sig',newline='') as f:
        for num,raw in enumerate(csv.DictReader(f),2):
            m=next(mappings);n+=1
            assert num==m['source_row']
            assert raw['Unique Product Records|Record Id']==m['vendor_product_id']
            assert raw['Products|Record Id']==m['vendor_listing_id']
            assert raw['Indications|Record Id']==m['vendor_indication_record_id']
            assert raw['Company']==m['company']
            assert hashlib.sha256(json.dumps(raw,sort_keys=True).encode()).hexdigest()==m['raw_row_sha256']
            assert num in cleaned[m['candidate_pair_id']]['source_rows']
    assert next(mappings,None) is None and n==350769
    checks['all_raw_row_hashes_and_company_listing_links_reconciled']=True
    # No automatic cross-ID merges, even when names match.
    aliasn=0
    for g in read('alias_review_groups.jsonl.gz'):
        aliasn+=1
        assert g['decision']=='review_only_no_merge'
        assert len(g['vendor_product_ids'])==len(set(g['vendor_product_ids']))>1
        for pid in g['vendor_product_ids']: assert pid in products
    assert c.norm('  ALN-AAT02 ')=='aln-aat02'
    assert c.norm('nal-8801')!=c.norm('nal8801')  # punctuation is not equivalence
    assert c.parse_status('Transferred (M&A) - Phase II')['disposition']=='transferred'
    assert c.parse_status('Disposed - Phase II')['disposition']!='abandoned'
    assert c.parse_status('Suspended - Phase II')['disposition']=='suspended'
    assert c.parse_status('Not in Development (USA)')['stage'] is None
    checks['alias_and_status_semantic_safeguards']=True
    obs_n=0; future=0; observed_ids=set()
    for r in read('date_observations.jsonl.gz'):
        obs_n+=1
        assert r['observation_id'] not in observed_ids;observed_ids.add(r['observation_id'])
        assert r['candidate_pair_id'] in cleaned
        assert r['source_row'] in cleaned[r['candidate_pair_id']]['source_rows']
        assert r['accepted_analysis_event'] is False
        if r['parsed_date'] and r['parsed_date']>c.RULES['source_snapshot']:
            future+=1; assert 'after_source_snapshot' in r['issues']
        if r['source_field']=='FDA Approval Date (Indication)': assert r['scope']=='candidate_pair'
        else: assert r['scope']=='vendor_product'
    assert list(read('accepted_event_ledger.jsonl.gz'))==[]
    checks['date_scope_and_future_date_guards']=True
    assert obs_n==json.loads((O/'cleaning_summary.json').read_text())['date_observations']
    q=[r['candidate_pair_id'] for r in read('review_queue.jsonl.gz')]
    assert len(q)==len(set(q))==len(cleaned) and set(q)==set(cleaned)
    sample=json.loads((O/'validation_sample_40.json').read_text())
    assert len(sample)==len({r['candidate_pair_id'] for r in sample})==40
    assert len({r['stratum'] for r in sample})==10
    assert all(r['sample_n']==4 for r in sample)
    assert abs(sum(r['design_weight'] for r in sample)-len(cleaned))<1e-6
    checks['review_queue_complete_and_probability_sample_reconciled']=True
    prior=json.loads((c.OLD/'quality_sample_review.json').read_text())
    for r in prior:
        x=cleaned[r['candidate_pair_id']]
        assert x['fda_indication_approval']=='not_adjudicated'
        assert not x['phase_view_ready'] and not x['entry_view_ready']
    checks['prior_24_false_matches_not_promoted_to_accepted_histories']=True
    # Membership signals are nested only as draft screens, not validated PoS sets.
    cns={k for k,x in cleaned.items() if x['draft_membership']['all_cns']}
    cns_rna={k for k in cns if cleaned[k]['draft_membership']['gene_rna_signal']}
    assert cns_rna<=cns<=set(cleaned)
    checks['draft_signal_subset_containment']=True
    result={'checks':checks,'all_passed':all(checks.values()),'raw_rows':n,
        'candidate_pairs':len(cleaned),'vendor_products':len(products),'indications':len(inds),
        'alias_groups':aliasn,'date_observations':obs_n,'future_date_observations_flagged':future,
        'limitations':'Mechanical and source-preservation validation; not independent clinical-history, rarity, molecule-identity or missing-programme validation.'}
    (O/'verification.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
