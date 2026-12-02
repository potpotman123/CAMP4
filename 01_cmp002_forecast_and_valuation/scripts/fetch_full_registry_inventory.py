"""Outcome-unrestricted, resumable ClinicalTrials.gov metadata census.

Includes all interventional studies, then applies therapeutic/sponsor/scope rules
locally. No investigator contacts, patient data, results tables or PDF extraction.
Original rejected field/sort requests are retained as provenance.
"""
import argparse,gzip,hashlib,json,time,urllib.error,urllib.parse,urllib.request
from datetime import datetime,timezone
from pathlib import Path
P=Path(__file__).resolve().parents[1]
UA='CAMP4Research/1.0 (https://github.com/potpotman123/CAMP4)'
def dump(p,d):p.write_text(json.dumps(d,indent=2)+'\n')
def sha(b):return hashlib.sha256(b).hexdigest()
S=P/'sources/full_inventory_2026-12-01/registry'
O=P/'data/full_inventory_2026-12-01/acquisition'
S.mkdir(parents=True,exist_ok=True)
O.mkdir(parents=True,exist_ok=True)
CONFIG={
    'filter.advanced':'AREA[StudyType]INTERVENTIONAL',
    'pageSize':1000,'countTotal':'true','format':'json',
    'sort':'StudyFirstPostDate:asc',
    'fields':','.join([
        'NCTId','NCTIdAlias','OrgStudyId','BriefTitle','OfficialTitle',
        'StatusModule','LeadSponsor','Collaborator','ConditionsModule',
        'StudyType','Phase','DesignPrimaryPurpose','EnrollmentInfo',
        'ArmGroupLabel','ArmGroupType','InterventionType','InterventionName',
        'InterventionOtherName','InterventionArmGroupLabel',
        'OversightModule','ConditionBrowseModule','InterventionBrowseModule'
    ])
}
LIMITS={'max_pages':550,'max_decoded_bytes':1_500_000_000,
          'min_seconds_between_requests':0.6,'requests_per_page_max':2,
          'no_disease_or_modality_or_geography_filter':True}


def acquire(page_limit):
    manifest=S/'acquisition_plan.json'
    plan={'parameters':CONFIG,'limits':LIMITS,'prepared_before_fetch':True,
        'cutoff_for_later_adjudication':'2026-11-16','coverage':'all registered interventional trials; all development statuses',
        'limitations':'Includes devices/behavioural/other interventions for later eligibility review. '
        'Registry coverage is not worldwide programme completeness. Unknown status is not programme failure. '
        'Trial records are not adjudicated drug-indication programmes or a PoS denominator.'}
    if manifest.exists():assert json.loads(manifest.read_text())==plan
    else:dump(manifest,plan)
    pages=[];token=None;seen=set();duplicates=set();total=None;decoded_bytes=0;requests=0;status='in_progress'
    for page in range(1,min(page_limit,LIMITS['max_pages'])+1):
        params={**CONFIG}
        if token:params['pageToken']=token
        url='https://clinicaltrials.gov/api/v2/studies?'+urllib.parse.urlencode(params)
        path=S/f'page_{page:04d}.json.gz';meta=S/f'page_{page:04d}.meta.json'
        if path.exists():
            m=json.loads(meta.read_text());assert m['url']==url,'Resume query mismatch'
            b=gzip.decompress(path.read_bytes());assert sha(b)==m['decoded_sha256']
        else:
            if decoded_bytes>=LIMITS['max_decoded_bytes']:status='byte_budget_cap_incomplete';break
            last_error=None
            for attempt in range(LIMITS['requests_per_page_max']):
                try:
                    start=time.monotonic();requests+=1
                    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':UA,'Accept-Encoding':'gzip'}),timeout=50) as r:
                        raw=r.read(30_000_001)
                        if len(raw)>30_000_000:raise ValueError('Unexpectedly large page')
                        encoding=r.headers.get('Content-Encoding'); b=gzip.decompress(raw) if encoding=='gzip' else raw
                    json.loads(b)
                    path.write_bytes(gzip.compress(b,mtime=0))
                    m={'url':url,'retrieved_at':datetime.now(timezone.utc).isoformat(),'seconds':round(time.monotonic()-start,3),
                       'decoded_sha256':sha(b),'transport_sha256':sha(raw),'decoded_bytes':len(b),
                       'transport_bytes':len(raw),'transport_encoding':encoding,'stored_sha256':sha(path.read_bytes())}
                    dump(meta,m);last_error=None;time.sleep(LIMITS['min_seconds_between_requests']);break
                except Exception as e:
                    last_error=f'{type(e).__name__}: {e}'
                    # No repeated 403 probing or unbounded retry; retain interruption state.
                    if isinstance(e,urllib.error.HTTPError) and e.code in [400,403,404,429]:break
                    time.sleep(2)
            if last_error:
                dump(S/f'page_{page:04d}.error.json',{'url':url,'error':last_error,'time':datetime.now(timezone.utc).isoformat()})
                status='retrieval_error_incomplete';break
        d=json.loads(b);ids=[x['protocolSection']['identificationModule']['nctId'] for x in d.get('studies',[])]
        duplicates.update(set(ids)&seen);seen.update(ids);decoded_bytes+=len(b)
        if total is None:total=d.get('totalCount')
        pages.append({'page':page,'file':str(path.relative_to(P)),'records':len(ids),'reported_total':d.get('totalCount'),**m})
        token=d.get('nextPageToken');status='complete' if not token else 'page_budget_cap_incomplete'
        result={'status':status,'reported_total':total,'unique_trials':len(seen),'duplicate_nct_ids':sorted(duplicates),
            'decoded_bytes':decoded_bytes,'pages':len(pages),'new_requests_this_run':requests,
            'total_counts_observed':sorted({x['reported_total'] for x in pages if x['reported_total'] is not None}),
            'scope':plan['coverage'],'not_a_pos_denominator':True}
        dump(O/'registry_priority_acquisition_summary.json',result)
        dump(S/'page_manifest.json',pages)
        if page==1 or page%10==0 or not token:print(json.dumps(result),flush=True)
        if not token:break
    if status=='complete' and (duplicates or len(seen)!=total):status='complete_pages_but_count_mismatch'
    result={'status':status,'reported_total':total,'unique_trials':len(seen),'duplicate_nct_ids':sorted(duplicates),
        'decoded_bytes':decoded_bytes,'pages':len(pages),'new_requests_this_run':requests,
        'total_counts_observed':sorted({x['reported_total'] for x in pages if x['reported_total'] is not None}),
        'scope':plan['coverage'],'not_a_pos_denominator':True}
    dump(O/'registry_priority_acquisition_summary.json',result);dump(S/'page_manifest.json',pages)
    print(json.dumps(result),flush=True)

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--pages',type=int,default=550)
    acquire(a.parse_args().pages)
