"""Provenance/conservation and adverse-case tests; not external validation of coverage."""
import gzip,hashlib,io,json,os,tempfile
from pathlib import Path
from unittest.mock import patch
from reconstruct_public_history_pilot import P,BASE,readlines,dump
from adjudicate_failure_priority import O,link_gate
from fetch_company_history import TextExtractor,host_family,recent_filings,run as fetch
checks=[]
def check(name,value):
    checks.append({'check':name,'passed':bool(value)})
    if not value:raise AssertionError(name)

old={r['candidate_pair_id']:r for r in readlines(BASE/'candidate_programmes.jsonl.gz')}
new=list(readlines(O/'adjudicated_full_inventory_queue.jsonl.gz'));n={r['candidate_pair_id']:r for r in new}
check('All candidates retained once, including no-hit cases',len(n)==len(new)==199342 and set(n)==set(old))
check('Every source-row attribution unchanged',all(n[k]['source_rows']==old[k]['source_rows'] for k in n))
rowids=[i for r in new for i in r['source_rows']]
check('All 350769 source rows occur once',len(rowids)==len(set(rowids))==350769)
check('No new denominator or phase history is inferred',all(not r['phase_view_ready'] and not r['entry_view_ready'] for r in new))
check('Only three sourced, explicitly scoped status updates',sum(r['adjudicated_current_status'] is not None for r in new)==3)
check('No-hit cases remain in cohort',all(k in n for k in ['EV-59986-5e2603613769','EV-53141-e86f148cbfca','EV-7616-71299573dfaa','EV-48531-ef4c9d802d04']))

manifest=json.loads((P/'sources/failed_unresolved_expansion_2026-12-01/registry_priority/page_manifest.json').read_text())
ncts=set();raw_statuses={};sample={r['nct_id']:r for r in json.loads((O/'stop_passage_adjudications.json').read_text())};source_samples={}
for row in manifest:
    b=gzip.decompress((P/row['file']).read_bytes())
    check('Source SHA256 '+row['file'],hashlib.sha256(b).hexdigest()==row['decoded_sha256'])
    d=json.loads(b)
    for s in d['studies']:
        p=s['protocolSection'];i=p['identificationModule']['nctId'];assert i not in ncts;ncts.add(i)
        raw_statuses[i]=p['statusModule']['overallStatus']
        if i in sample:source_samples[i]=p
check('All 114509 records acquired without duplicate IDs',len(ncts)==114509 and len(manifest)==115)
check('Status extract restricted to declared priority statuses',set(raw_statuses.values())=={'TERMINATED','WITHDRAWN','SUSPENDED','UNKNOWN'})
screen=list(readlines(O/'priority_trial_screen.jsonl.gz'))
check('Screen retains every acquired trial exactly once',len(screen)==len(ncts) and {r['nct_id'] for r in screen}==ncts)
check('Every post-cutoff/undated record flagged',all('current_record_posted_after_cutoff_or_undated' in r['quality_flags'] for r in screen if not r['last_update_posted'] or r['last_update_posted']>'2026-11-16'))
check('Trial status never auto-converted to programme failure',all(not r['programme_failure_inferred'] for r in screen))
check('All 32 reviewed stop passages reproduce raw source',len(sample)==32 and all(r['why_stopped']==source_samples[i]['statusModule']['whyStopped'] for i,r in sample.items()))
check('Stop update dates are not invented decision dates',all(r['decision_date'] is None for r in sample.values()))
check('Co-interventions not blamed for zandelisib stop',sample['NCT02914938']['vendor_product_ids_for_review']==['36243'])
check('RA-specific cabiralizumab stop not whole-molecule adjudication',sample['NCT01962337']['current_permanent_failure'] is False and 'RA-only' in sample['NCT01962337']['review_note'])
check('SC withdrawal is zero enrollment, not IV failure',sample['NCT04998747']['enrollment']['count']==0 and 'IV' in sample['NCT04998747']['review_note'])
check('Phase I/II label does not establish Phase II entry','Phase 2 was not initiated' in json.dumps(source_samples['NCT03515551']['armsInterventionsModule']))
check('Postmarketing telaprevir not development failure',sample['NCT01467492']['disposition']=='postmarketing_trial_stop')
groups=json.loads((O/'historical_stop_groups.json').read_text())
check('Repeated otilimab trials one historical group',len([r for r in groups if r['focal_agent']=='otilimab'])==1)

def ev(key='drug123',typ='exact_intervention_alias',shared=0,arms=None):
    return {'alias_key':key,'match_type':typ,'other_vendor_products_sharing_key':shared,'arm_types':arms or ['EXPERIMENTAL'],'intervention_type':'DRUG'}
check('Unique-looking wrong alias is quarantined',not link_gate('5829',[ev('imcnyeso')])[1])
check('Cross-product GS9411 alias is quarantined',not link_gate('5961',[ev('gs9411')])[1])
check('Biomarker mentioned in description is not administered-drug proof',not link_gate('33866',[ev('il12','description_code_candidate')])[1])
check('Shared generic aliases cannot pass unique-alias gate',not link_gate('1',[ev(shared=8)])[1])
check('Comparator is flagged, not erased',link_gate('1',[ev(arms=['ACTIVE_COMPARATOR'])])[0]==['comparator_only_role_requires_review'])
check('Unambiguous alias can reach review, still not acceptance',link_gate('1',[ev()])[1])

sources=P/'sources/failed_unresolved_expansion_2026-12-01/disclosures'
disclosures=json.loads((sources/'manifest.json').read_text())
for r in disclosures:
    check('Disclosure source hash '+r['id'],hashlib.sha256(gzip.decompress((sources/r['raw_file']).read_bytes())).hexdigest()==r['sha256'])
events={e['evidence_id']:e for e in json.loads((O/'primary_history_evidence.json').read_text())}
approval=events['ADRABETADEX_POST_CUTOFF_APPROVAL']
check('Nov17 approval excluded from Nov16 frozen outcomes',approval['event_date']>'2026-11-16' and not approval['eligible_for_frozen_approval_count'])
check('Adrabetadex active before cutoff, not approved by leakage',n['EV-1543-aa070c7e6186']['adjudicated_current_status']=='active_nda_submitted')
check('ALXN1840 active restart applies only to Wilson disease',all(r['adjudicated_current_status'] is None for r in new if r['vendor_product_id']=='34071' and r['vendor_indication']!="Wilson's disease"))
check('GS9411 actual exposure recovered without inventing first dose date',events['GS9411_EXPOSURE_AND_STOP']['clinical_exposure_verified'] and events['GS9411_EXPOSURE_AND_STOP']['exact_first_clinical_entry_date'] is None)
content=json.loads((O/'disclosure_content_checks.json').read_text())
check('HTTP200 NCI shell not accepted as target content',not next(r for r in content if r['source_id']=='letecel_nci')['target_content_verified'])

parser=TextExtractor();parser.feed('<p>Actual programme</p><script>Fake failure</script><ix:hidden>Duplicate XBRL</ix:hidden><p>resumed</p>')
check('Narrative extraction drops scripts and hidden XBRL','Fake failure' not in parser.text() and 'Duplicate' not in parser.text() and 'resumed' in parser.text())
metadata={'filings':{'recent':{'accessionNumber':['0001-26-000001','0001-26-000002'],'filingDate':['2026-11-12','2026-11-17'],'form':['10-Q','8-K'],'primaryDocument':['a.htm','b.htm']},'files':[{'name':'older.json'}]}}
parsed=recent_filings(metadata,'123','2026-11-16')
check('SEC metadata preserves historical partitions and cutoff',len(parsed['filing_candidates'])==1 and len(parsed['older_submission_files'])==1 and not parsed['filing_candidates'][0]['programme_event_inferred'])
check('SEC archive and submissions share block circuit',host_family('https://data.sec.gov/submissions/a')==host_family('https://www.sec.gov/Archives/b'))
class Response(io.BytesIO):
    status=403;headers={'Content-Type':'text/html'};url='https://data.sec.gov/submissions/a'
with tempfile.TemporaryDirectory() as d:
    path=Path(d);plan=path/'plan.json';plan.write_text(json.dumps([{'id':'a','url':'https://data.sec.gov/submissions/a'},{'id':'b','url':'https://www.sec.gov/Archives/b'}]))
    with patch.dict(os.environ,{'SEC_RESEARCH_CONTACT':'synthetic@example.org'}),patch('fetch_company_history.urllib.request.urlopen',return_value=Response(b'blocked')) as net,patch('fetch_company_history.time.sleep'):
        rows=fetch(plan,path/'sources')
    check('HTTP403 stops further SEC calls, without retries',net.call_count==1 and rows[1]['status']=='skipped_blocked_host')
    check('Contact address not written to metadata','synthetic@example.org' not in json.dumps(rows))
result={'passed':True,'checks':len(checks),'source_pages_verified':len(manifest),'disclosures_verified':len(disclosures),
        'candidate_pairs_preserved':len(new),'source_rows_preserved':len(rowids),'new_pos_estimates':0,
        'limitations':'Internal validation of conservation/provenance and known failure modes; not independent confirmation of population coverage or all programme histories.',
        'named_checks':[r for r in checks if not r['check'].startswith(('Source SHA256','Disclosure source hash'))]}
dump(O/'verification.json',result);print(json.dumps({k:v for k,v in result.items() if k!='named_checks'},indent=2))
