"""Record reviewed histories, source availability and company-level work queue."""
import collections,gzip,hashlib,io,json,re,xml.etree.ElementTree as ET
from pypdf import PdfReader
from reconstruct_public_history_pilot import P,BASE,readlines,writelines,dump
O=P/'data/failed_unresolved_expansion_2026-12-01';S=P/'sources/failed_unresolved_expansion_2026-12-01/disclosures'

def source(name,locator):
    m=json.loads((S/(name+'.meta.json')).read_text())
    return {'id':name,'url':m['url'],'raw_file':str((S/m['raw_file']).relative_to(P)),
            'sha256':m['sha256'],'locator':locator,'retrieved_at':m['retrieved_at']}

def run():
    pdf=PdfReader(io.BytesIO(gzip.decompress((S/'adrabetadex_approval_20261117.body.gz').read_bytes())))
    pdf_text='\n\n'.join(f'PAGE {i+1}\n'+p.extract_text() for i,p in enumerate(pdf.pages))
    (S/'adrabetadex_approval_20261117.txt').write_text(pdf_text+'\n')
    assert '11/17/2026' in pdf_text and 'December 17, 2025' in pdf_text
    root=ET.fromstring(gzip.decompress((S/'gs9411_pubmed_23905576.body.gz').read_bytes()))
    abstract='\n'.join(e.get('Label','')+': '+''.join(e.itertext()) for e in root.findall('.//AbstractText'))
    (S/'gs9411_pubmed_23905576.txt').write_text(abstract+'\n')
    assert 'termination of further clinical development' in abstract and '31/36' in abstract
    records=[
      {'evidence_id':'ALXN1840_RESTART','candidate_pair_ids':['EV-34071-71c6f9f41d0c'],
       'finding':'Alexion historical exit does not establish final molecule failure. Monopar licensed ALXN1840 in October 2024, initiated a rolling NDA in July 2026 and was continuing submission at its November filing.',
       'events':[{'event':'rights_transfer_and_resumed_development','date_lower':'2024-10-01','date_upper':'2024-10-31'},
                 {'event':'rolling_nda_submission_announced','date_lower':'2026-07-22','date_upper':'2026-07-22'},
                 {'event':'rolling_nda_still_in_progress','date_lower':'2026-11-12','date_upper':'2026-11-12'}],
       'status_at_2026_11_16':'active_rolling_nda_submission','status_is_approval':False,
       'sources':[source('monopar_10q_20261112','text lines 366, 949-950, 1038'),source('monopar_nda_20260722','dated announcement')],
       'scope':'Wilson disease only; do not apply to other indications under vendor ID 34071. Rolling submission is not a completed/accepted NDA.'},
      {'evidence_id':'ADRABETADEX_RESTART','candidate_pair_ids':['EV-1543-aa070c7e6186'],
       'finding':'Mandos acquired the same adrabetadex programme in 2021 and publicly announced an NDA submission in December 2025. Earlier Mallinckrodt exit is not permanent molecule failure.',
       'events':[{'event':'rights_transfer','date_lower':'2021-01-01','date_upper':'2021-12-31'},
                 {'event':'nda_submission_publicly_announced','date_lower':'2025-12-19','date_upper':'2025-12-19'}],
       'status_at_2026_11_16':'active_nda_submitted','status_is_approval':False,
       'sources':[source('mandos_btd_20251209','acquisition and continued-development paragraphs'),source('mandos_nda_20251219','dated headline and first body paragraph')],
       'scope':'Infantile-onset Niemann-Pick C subset; generic vendor Niemann-Pick label is broader.'},
      {'evidence_id':'ADRABETADEX_POST_CUTOFF_APPROVAL','candidate_pair_ids':['EV-1543-aa070c7e6186'],
       'finding':'FDA approval is dated November 17, 2026, one day AFTER the frozen outcome cutoff.',
       'event':'fda_approval','event_date':'2026-11-17','available_by_frozen_cutoff':False,'eligible_for_frozen_approval_count':False,
       'sources':[source('adrabetadex_approval_20261117','page 1 indication; page 7 electronic signature')],
       'scope':'Lembaz: reduce mortality risk in NPC, weight at least 7 kg, neurological onset before age 6. Save as later follow-up only; not all NPC.'},
      {'evidence_id':'GS9411_EXPOSURE_AND_STOP','candidate_pair_ids':['EV-60713-f51ba81a03b9'],
       'finding':'Primary Phase I report documents human dosing and discontinuation after clinically significant hyperkalemia. A zero-enrollment CF trial did not mean this molecule never entered humans.',
       'clinical_exposure_verified':True,'exact_first_clinical_entry_date':None,'stop_known_by':'2013-08-01','exact_stop_date':None,
       'status_at_2026_11_16':'clinical_development_discontinued_last_verified',
       'sources':[source('gs9411_pubmed_23905576','PubmedArticle/MedlineCitation/Article/Abstract and electronic ArticleDate'),source('gs9411_NCT00999531','protocolSection: identification, status, design, interventions')],
       'scope':'CF-intended development studied in healthy volunteers. Registry start 2009-10 lacks ACTUAL type; paper does not prove earliest dose date. P-1037 vendor alias overlap is quarantined; no inferred same-molecule merge.'},
      {'evidence_id':'IMCNYESO_IDENTITY_AND_PHASE','candidate_pair_ids':[],
       'finding':'IMCnyeso trial describes a soluble TCR/anti-CD3 molecule; letetresgene study describes engineered autologous T cells. Vendor alias is not sufficient to merge them. IMCnyeso Phase 2 arm explicitly never initiated.',
       'vendor_product_id_quarantined':'5829','alias_key':'imcnyeso','phase_2_entry_supported':False,
       'sources':[{'url':'https://clinicaltrials.gov/study/NCT03515551','locator':'officialTitle; armsInterventionsModule.armGroups Phase 2 description','source_pointer_record':'stop_passage_adjudications.json:NCT03515551'},source('letecel_NCT02588612','protocolSection.identificationModule.officialTitle')],
       'scope':'Do not remove the IMCnyeso failure evidence. Retain it as a distinct unresolved identity needing a separate molecule entity.'},
      {'evidence_id':'QRX002_EARLY_PRECLINICAL','candidate_pair_ids':['EV-59986-5e2603613769'],
       'finding':'2018 SEC filing excerpts describe QRX002 as preclinical and not yet formally clinically tested, despite the later vendor Phase I claim. This challenges unverified entry, not proof it never entered subsequently.',
       'current_status':'unresolved','clinical_entry_verified':False,
       'sources':[{'url':'https://www.sec.gov/Archives/edgar/data/1085277/000166357718000396/mainbody.htm','retrieval':'official-domain search excerpt; full raw text not retrieved'},
                  {'url':'https://www.sec.gov/Archives/edgar/data/1085277/000000000018019038/filename2.txt','retrieval':'SEC staff-letter search excerpt; full raw text not retrieved'}],
       'scope':'2018 observation only; cannot classify 2019-2026 history or assign failure.'}
    ]
    dump(O/'primary_history_evidence.json',records)
    dump(O/'remaining_no_hit_review.json',[
      {'vendor_product_id':'7616','name':'CYT001-DerQb','disposition':'unresolved','reason':'EU registry mentions prior exposure as an exclusion criterion in other vaccines. Not its own exposure date, trial or failure.',
       'lead_url':'https://www.clinicaltrialsregister.eu/ctr-search/trial/2007-007516-28/DE'},
      {'vendor_product_id':'53141','name':'Osoprol-TD','disposition':'unresolved','reason':'Only secondary development references found. Do not conflate with Osoprol-CR or generic propranolol.'},
      {'vendor_product_id':'48531','name':'Aprepitant (DRRL)','disposition':'unresolved','reason':'Generic aprepitant studies and approvals do not identify this manufacturer/formulation programme.'}])
    # A company is an acquisition lead, not an independently sampled development programme.
    products={p['vendor_product_id']:p for p in readlines(BASE/'vendor_products.jsonl.gz')}
    company=collections.defaultdict(lambda:{'clinical_abandoned_or_conflicted_pairs':0,'other_unresolved_pairs':0,'product_ids':set()})
    coverage=collections.defaultdict(collections.Counter)
    for r in readlines(O/'adjudicated_full_inventory_queue.jsonl.gz'):
        lane=r['priority_lane'];pid=r['vendor_product_id']
        c=coverage[lane];c['candidate_pairs']+=1;c['any_trial_candidate']+=r['priority_registry_trial_candidates']>0
        c['unique_exact_alias_candidate']+=r['unambiguous_exact_alias_trial_candidates']>0
        for name in products[pid]['companies']:
            d=company[name];d['product_ids'].add(pid)
            if lane in ('abandoned_clinical_claim','status_disagreement'):d['clinical_abandoned_or_conflicted_pairs']+=1
            else:d['other_unresolved_pairs']+=1
    tasks=[]
    for name,r in company.items():
        tasks.append({'vendor_company_name':name,'cik':None,'company_identity_verified':False,
          **{k:v for k,v in r.items() if k!='product_ids'},'vendor_product_ids':sorted(r['product_ids'],key=int),
          'collection_status':'not_launched','scope_note':'Current, former, partner and licensee names can all occur; resolve entity, jurisdiction and ownership period before pulling filings.'})
    tasks.sort(key=lambda r:(-r['clinical_abandoned_or_conflicted_pairs'],r['vendor_company_name']))
    writelines(O/'company_disclosure_priority_queue.jsonl.gz',tasks)
    dump(O/'coverage_by_priority_lane.json',coverage)
    # HTTP 200 is a transport success, not proof the desired content was returned.
    checks={
      'monopar_10q_20261112':('ALXN1840','terminated the ALXN1840','July 22, 2026'),
      'monopar_nda_20260722':('ALXN1840','July 22, 2026'),
      'mandos_btd_20251209':('2021','adrabetadex'),
      'mandos_nda_20251219':('December 19, 2025','submitted a New Drug Application'),
      'immunocore_20230301':('1 March, 2023','IMC-C103C'),
      'letecel_nci':('letetresgene','autologous')}
    content=[]
    for name,markers in checks.items():
        text=(S/(name+'.txt')).read_text();ok=all(m.lower() in text.lower() for m in markers)
        content.append({'source_id':name,'target_content_verified':ok,'markers':list(markers),
                        'note':'HTTP200 shell only; do not use this raw page as drug-definition evidence.' if not ok else 'Target markers found; substantive claims separately reviewed.'})
    dump(O/'disclosure_content_checks.json',content)
    dump(O/'sec_contact_probe_plan.json',[{'id':'sec_submissions_biogen_identified','url':'https://data.sec.gov/submissions/CIK0000875045.json','kind':'sec_submissions_metadata'}])
    dump(O/'primary_history_summary.json',{'evidence_records':len(records),'company_name_acquisition_leads':len(tasks),
        'company_identities_resolved_for_bulk_sec':0,'sec_contact_still_required':True,'full_sec_bulk_collection_working':False,
        'company_html_disclosure_retrieval_working':True,'company_hosted_sec_filings_verified':2,'no_hit_cases_preserved':4,
        'after_cutoff_approval_saved_separately':1,'new_phase_transition_rates':0})
    print('Recorded',len(records),'evidence records and',len(tasks),'company-name leads.')

if __name__=='__main__':run()
