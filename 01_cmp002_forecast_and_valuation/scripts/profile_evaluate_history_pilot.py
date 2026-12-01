"""Profile the December UI export; add vendor evidence without outcome imputation."""
import collections
import csv
import gzip
import hashlib
import json
from pathlib import Path

P=Path(__file__).resolve().parents[1]
SRC=P/'sources/evaluate_history_pilot_2026-12-01'
OUT=P/'data/evaluate_history_claims_2026-12-01'
BASE=P/'data/evaluate_cleaning_2026-12-01'
EXPECTED={'1407','40839','62681','62148','202218','1418','1219','223107','11113'}


def present(v):return v not in ('','-','N/A')


def main():
    with (SRC/'pilot_products.csv').open(encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f); rows=list(reader); fields=reader.fieldnames
    with gzip.open(BASE/'candidate_programmes.jsonl.gz','rt') as f:
        prior=[json.loads(s) for s in f]
    bykey={(r['vendor_product_id'],r['vendor_indication']):r for r in prior}
    products=collections.defaultdict(list); pairs=collections.defaultdict(list)
    for n,r in enumerate(rows,2):
        pid=r['Unique Product Records|Record Id']
        assert pid in EXPECTED
        products[pid].append((n,r))
        if r['Indication Level 3']:
            pairs[(pid,r['Indication Level 3'])].append((n,r))
    assert set(products)==EXPECTED
    assert set(pairs)<=set(bykey)
    assert set(pairs)=={k for k in bykey if k[0] in EXPECTED}
    product_fields=['Product','Generic Name','Research Codes','Product Comment','Routes of Admin. (Detailed) Level 1','Routes of Admin. (Detailed) Level 2','Therapy Type','Reference Brand','Technology','Technology Subtype Classifications']
    pair_fields=['Indication Comment','WW Indication Status (Current)','USA Indication Status (Current)','NDA Received Date (Indication)','FDA Approval Date (Indication)','Orphanet Code']
    enriched=[]; summaries=[]
    for pid,items in sorted(products.items()):
        facts={k:sorted({r[k] for _,r in items if present(r[k])}) for k in product_fields}
        terms={}
        for n,r in items:
            if present(r['Termination Date']):
                key=(r['Products|Record Id'],r['Company'],r['Termination Date'],r['Product Comment'],r['Product Status'])
                terms.setdefault(key,[]).append(n)
        summary={'vendor_product_id':pid,'source_rows':[n for n,_ in items],'facts':facts,
                 'termination_claims':[{'vendor_listing_id':k[0],'company':k[1],'date':k[2],
                    'product_comment':k[3],'product_status':k[4],'source_rows':v,
                    'scope':'company_product_listing','precision':'vendor_day_string_unverified',
                    'programme_failure_inferred':False} for k,v in sorted(terms.items())],
                 'vendor_aso_subtype_signal':'Antisense oligonucleotide' in facts['Technology Subtype Classifications'],
                 'vendor_intrathecal_route_signal':'Intrathecal' in facts['Routes of Admin. (Detailed) Level 2'],
                 'scope_warning':'Product-level route/subtype/reference-brand fields are not indication-specific historical eligibility.'}
        summaries.append(summary)
    for key,items in sorted(pairs.items()):
        old=bykey[key]
        enriched.append({'candidate_pair_id':old['candidate_pair_id'],'vendor_product_id':key[0],
            'vendor_indication':key[1],'source_snapshot':'2026-12-01','source_rows':[n for n,_ in items],
            'vendor_fields':{k:sorted({r[k] for _,r in items if present(r[k])}) for k in pair_fields},
            'company_listing_evidence':[{'source_row':n,**{k:r[k] for k in ['Products|Record Id','Company','Indications|Record Id','Indication Profiles|Record Id','Indication Comment','WW Indication Status (Current)','USA Indication Status (Current)','Termination Date','Product Comment','NDA Received Date (Indication)','FDA Approval Date (Indication)']}} for n,r in items],
            'evidence_grade':'vendor_export_unverified','canonical_programme_id':None,
            'rare_disease_confirmed':None,'analysis_event_accepted':False,
            'warning':'Orphanet code alone does not establish US/EU rarity. Comments may mix observed events, forecasts, assumed abandonment and different trials/territories.'})
    (OUT/'pilot_product_facts.json').write_text(json.dumps(summaries,indent=2,ensure_ascii=False)+'\n')
    (OUT/'pilot_pair_enrichment.json').write_text(json.dumps(enriched,indent=2,ensure_ascii=False)+'\n')
    baseline=[{k:r[k] for k in ['candidate_pair_id','vendor_product_id','names','vendor_indication','raw_ww_statuses','vendor_indication_approval_dates','flags']} for r in prior if r['vendor_product_id'] in EXPECTED]
    (OUT/'pilot_prior_candidates.json').write_text(json.dumps(baseline,indent=2)+'\n')
    coverage={k:sum(bool(s['facts'][k]) for s in summaries) for k in product_fields}
    paircoverage={k:sum(bool(s['vendor_fields'][k]) for s in enriched) for k in pair_fields}
    output={'source_date':'2026-12-01','rows':len(rows),'products':len(products),'indication_rows':sum(len(v) for v in pairs.values()),
            'ancillary_rows_without_indication':sum(not r['Indication Level 3'] for r in rows),
            'unique_candidate_pairs':len(pairs),'matched_to_november_candidates':len(enriched),'unmatched_pairs':0,
            'product_coverage_n_of_9':coverage,'pair_coverage_n_of_59':paircoverage,
            'products_with_termination_date':sum(bool(r['termination_claims']) for r in summaries),
            'distinct_company_product_termination_claims':sum(len(r['termination_claims']) for r in summaries),
            'vendor_aso_products':sum(r['vendor_aso_subtype_signal'] for r in summaries),
            'vendor_intrathecal_products':sum(r['vendor_intrathecal_route_signal'] for r in summaries),
            'vendor_aso_products_missing_route':[r['facts']['Product'] for r in summaries if r['vendor_aso_subtype_signal'] and not r['facts']['Routes of Admin. (Detailed) Level 2']],
            'new_accepted_phase_events':0,'new_pos_calculation':None,
            'structured_phase_entry_exit_history_columns':[],
            'checks':['All nine expected product IDs present','Every one of the 59 baseline candidate pairs matched','Ancillary rows retained at product scope; no indication fill-down','December source does not overwrite November candidates'],
            'limitations':['Purposive coverage pilot; not a representative missingness estimate','Narrative histories are incomplete and mix forecasts, trial events and assumptions','No phase-transition denominator established']}
    (OUT/'pilot_coverage.json').write_text(json.dumps(output,indent=2)+'\n')
    manifest={'retrieved_on':'2026-12-01','method':'Normal Chrome Evaluate report UI, native keyboard selection and CSV download',
              'source_url':'https://app.evaluate.com/ux/WebReport/ViewReport.aspx','file':'pilot_products.csv',
              'sha256':hashlib.sha256((SRC/'pilot_products.csv').read_bytes()).hexdigest(),'bytes':(SRC/'pilot_products.csv').stat().st_size,
              'rows':len(rows),'fields':fields,'vendor_product_ids':sorted(EXPECTED),
              'filter':'Nine selected products; all companies, indications and statuses; record IDs and repeated data enabled',
              'pilot_amendment':'BIIB078 added as explicit discontinuation control; GTX-102 retained for trial-failure-versus-programme-failure distinction.',
              'access_scope':'Existing subscription only; no upgrades or outreach','publication':'User explicitly authorized public vendor-derived research on 2026-11-19.'}
    (SRC/'export_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    access=json.loads((SRC/'access_observations.json').read_text())
    access['pilot_status']='Complete: nine selected products, 184 CSV rows, 59 candidate pairs. Search resolved with native keyboard input, waiting for suggestions, selecting the match and Add Item.'
    access['pilot_file']='pilot_products.csv'
    (SRC/'access_observations.json').write_text(json.dumps(access,indent=2)+'\n')
    print(json.dumps(output,indent=2))


if __name__=='__main__':main()
