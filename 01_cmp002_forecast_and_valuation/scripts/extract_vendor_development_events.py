"""Bounded full-inventory extraction of dated vendor history; no network.

The output distinguishes reported activity, explicit absence assertions,
forecasts, trial stops, and conditional programme-outcome candidates.
It is a data layer, not an automatically validated PoS cohort.
"""
import calendar, collections, datetime, hashlib, json, re
from pathlib import Path
from reconstruct_public_history_pilot import P, readlines, writelines, dump
from import_full_evaluate_enrichment import DATE_TOKEN

E=P/'data/evaluate_enrichment_2026-12-02'
D=P/'data/vendor_event_extraction_2026-12-02'
CUTOFF='2026-11-16'
MONTHS='JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split()
PHASE=re.compile(r'\b(?:phase\s*|P)(III|II|I|[123])([ab])?(?:\s*/\s*(?:phase\s*|P)?(III|II|I|[123])([ab])?)?\b',re.I)
NUM={'I':1,'II':2,'III':3,'1':1,'2':2,'3':3}
ABSENCE=re.compile(r'(?:not\s+mention\w*|no\s+(?:further\s+)?(?:updates?|development))\s+since\s+((?:JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)\s*\d{2,4}|(?:19|20)\d{2})',re.I)
FORECAST=re.compile(r'\bdue\b(?!\s+to\b)|\bexpect\w*|\bplan\w*|anticipat\w*|\bschedul\w*|\bwill\b|\bassum\w*\s+launch|\bto\s+(?:start|initiat|commence|enrol|enroll|begin)|\bbroker\b|\b(?:data|results?|readout)\s+(?:H[12]|[12]H|Q[1-4]|YE)[\s\x27’]*\d{2,4}',re.I)
START=re.compile(r'\b(?:initiated|init\.|started|commenced|began|launched)|first\s+(?:patient|subject|participant).*\b(?:dosed|enrolled)',re.I)
ONGOING=re.compile(r'\bongoing|\bon\s+going|\bactive\b|\brecruiting\b|\benrol\w*\s+(?:ongoing|underway)|\bdisclosed\s+in\b',re.I)
RESULT=re.compile(r'\bcompleted\b|\bdata\b|\bresults?\b|\breadout\b|\bmet\s+(?:its\s+|the\s+)?primary',re.I)
STOP=re.compile(r'\babandon\w*|\bdiscontinu\w*|\bterminat\w*|\bsuspend\w*|\bhalt\w*|\bceas\w*|\bwind(?:ing)?\s+down',re.I)
COMMERCIAL=re.compile(r'\bwithdrawn\b|\bwithdrawal\b|\blaunched\b|\bmarket(?:ed|ing)?\b|\breimbursement\b|\bprice\b|\blicen[cs]\w*|\bpartner\w*|\bright[s]?\b|\bdivest\w*',re.I)


def phase_values(s):
    out=set();mixed=False
    for m in PHASE.finditer(s):
        out.add(NUM[m[1].upper()])
        if m[3]:out.add(NUM[m[3].upper()]);mixed=True
    return sorted(out),mixed


def bounds(token):
    token=token.strip().upper()
    if re.fullmatch(r'(?:19|20)\d{2}',token):return token+'-01-01',token+'-12-31','year'
    m=DATE_TOKEN.fullmatch(token)
    if not m:return None
    y=int(m[2]);y=y if y>=100 else 2000+y if y<=40 else 1900+y
    mo=MONTHS.index(m[1].upper())+1
    return '%04d-%02d-01'%(y,mo),'%04d-%02d-%02d'%(y,mo,calendar.monthrange(y,mo)[1]),'month'


def plus_years(date,n):
    y,m,d=map(int,date.split('-'));y+=n
    return '%04d-%02d-%02d'%(y,m,min(d,calendar.monthrange(y,m)[1]))


def classify(text):
    phases,mixed=phase_values(text)
    if re.search(r'\bassum\w*\s+(?:abandon|discontinu)',text,re.I):return 'vendor_presumed_stop',phases,mixed
    if FORECAST.search(text):return 'forecast_or_mixed_clause',phases,mixed
    if STOP.search(text):
        if COMMERCIAL.search(text):return 'commercial_or_partner_stop',phases,mixed
        if re.search(r'\btrial\b|\bstudy\b',text,re.I) and not re.search(r'\bdevelopment\b|\bprogram\w*',text,re.I):return 'trial_stop_only',phases,mixed
        if not phases and not re.search(r'\bdevelopment\b|\bprogram\w*|\bresearch\b',text,re.I):return 'stop_scope_unspecified',phases,mixed
        return 'reported_programme_stop',phases,mixed
    if phases:
        if re.search(r'healthy\s+(?:volunteers|participants|subjects|male|adult)',text,re.I):return 'healthy_volunteer_phase_activity',phases,mixed
        if re.search(r'\bIND\b|\bCTA\b|\bpermission\b|\bapproved\b|\bclearance\b',text,re.I):return 'permission_or_mixed_phase_clause',phases,mixed
        if START.search(text):return 'phase_start_reported',phases,mixed
        if ONGOING.search(text):return 'phase_activity_reported',phases,mixed
        if RESULT.search(text):return 'phase_results_or_completion',phases,mixed
        return 'phase_mention_only',phases,mixed
    if re.search(r'\b(?:NDA|BLA|sNDA|sBLA)\b',text) and re.search(r'filed|submitted|accepted',text,re.I):return 'US_regulatory_submission_reported',[],False
    if re.search(r'\bapprov\w*',text,re.I) and re.search(r'\bFDA\b|\bUS\b|\bUSA\b|United States',text):return 'US_approval_text_candidate',[],False
    if COMMERCIAL.search(text):return 'commercial_or_transfer',[],False
    return 'other_dated_statement',[],False


def main():
    D.mkdir(exist_ok=True)
    master={r['candidate_pair_id']:r for r in readlines(E/'enriched_full_inventory.jsonl.gz')}
    events=[];by=collections.defaultdict(list);counts=collections.Counter();comments=0
    seen=set()
    def add(r,text,interval,kind,phases=(),mixed=False,offset=0):
        key=(r['candidate_pair_id'],text,interval,kind)
        if key in seen:return
        seen.add(key)
        lo,hi,precision=interval
        e={'event_id':'VDE-'+hashlib.sha256(json.dumps(key).encode()).hexdigest()[:20],
            'candidate_pair_id':r['candidate_pair_id'],'vendor_product_id':r['vendor_product_id'],
            'kind':kind,'date_lower':lo,'date_upper':hi,'date_precision':precision,
            'phases':list(phases),'combined_phase_label':mixed,'text':text,
            'source_comment_id':r.get('comment_id'),'source_csv_record':r['first_source_record'],
            'source_field':r.get('source_field','Indication Comment'),'text_offset':offset,
            'evidence_grade':'vendor_supported_extraction','independent_verification':False,
            'before_outcome_cutoff':hi<=CUTOFF,'post_snapshot_knowledge_possible':True}
        events.append(e);by[e['candidate_pair_id']].append(e);counts[kind]+=1
    for r in readlines(E/'comment_leads.jsonl.gz'):
        comments+=1;t=r['text'];ms=list(DATE_TOKEN.finditer(t))
        # Explicit absence statements retain a last-mentioned interval; a dated
        # editorial "assumed abandoned" header is not a last-activity date.
        for m in ABSENCE.finditer(t):
            b=bounds(m[1])
            if b:add(r,m[0],b,'last_mentioned_assertion',offset=m.start())
        for i,m in enumerate(ms):
            pre=t[max(0,m.start()-45):m.start()]
            if re.search(r'(?:not\s+mention\w*|no\s+updates?)\s+since\s*$',pre,re.I):continue
            # Only date tokens at a sentence/chunk boundary, not dates embedded
            # in trial names, forecasts or parentheses, define an event chunk.
            if m.start() and not re.search(r'(?:[.;\n]\s*|\s{2,})$',pre):continue
            end=ms[i+1].start() if i+1<len(ms) else len(t)
            chunk=t[m.end():end].strip();b=bounds(m[0])
            if not b:continue
            # Keep abbreviations and decimal points intact. Split only sentence
            # separators with whitespace/capital letter or semicolons.
            for clause in re.split(r';\s*|(?<=[a-z0-9)])\.\s+(?=[A-Z])',chunk):
                clause=clause.strip(' .\n')
                if not clause:continue
                kind,ph,mixed=classify(clause)
                add(r,clause,b,kind,ph,mixed,m.start())
    for r in readlines(E/'pair_enrichment.jsonl.gz'):
        if r['candidate_pair_id'] not in master:continue
        for field,kind in [('FDA Approval Date (Indication)','FDA_approval_date_field'),('NDA Received Date (Indication)','NDA_submission_date_field')]:
            for val in r['vendor_fields'].get(field,[]):
                date=val['value']
                if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',date):continue
                try:datetime.date.fromisoformat(date)
                except ValueError:continue
                z=dict(r,first_source_record=val['first_source_record'],source_field=field)
                add(z,date,(date,date,'day'),kind)
    writelines(D/'dated_vendor_observations.jsonl.gz',events)
    summaries=[];outcomes=[];summary_counts=collections.Counter();inactivity_reasons=collections.Counter()
    active_kinds={'phase_start_reported','phase_activity_reported','phase_results_or_completion'}
    for cp,r in master.items():
        ee=[e for e in by[cp] if e['before_outcome_cutoff']]
        activity=[e for e in ee if e['kind'] in active_kinds and e['phases']]
        statuses=r['raw_ww_statuses'];stop_ph=set();status_ph=set()
        for s in statuses:
            ph,_=phase_values(s);status_ph.update(ph)
            if re.match(r'(?:Abandoned|Suspended)\s*-\s*Phase',s):stop_ph.update(ph)
        live=any(re.match(r'^(?:Phase [IVX]+|Filed|Approved|Marketed|Pre-clinical|Research project)$',s) for s in statuses)
        quarantined=bool(r.get('structured_enrichment',{}).get('identity_correction_id')) or r['vendor_product_id']=='40790'
        # Vendor-defined date fields are indication-scoped, not propagated from
        # product FDA matching. Multiple dates remain visible; use first per pair.
        for kind in ['FDA_approval_date_field','NDA_submission_date_field']:
            records=sorted((e for e in ee if e['kind']==kind),key=lambda x:x['date_lower'])
            if records:
                e=records[0]
                outcomes.append({'candidate_pair_id':cp,'kind':kind,'phase':'regulatory' if kind=='FDA_approval_date_field' else 'regulatory_submission',
                    'date_lower':e['date_lower'],'date_upper':e['date_upper'],'source_event_ids':[e['event_id']],
                    'status':'vendor_supported_date_not_final_cohort','identity_hold':quarantined,'earlier_phase_success_imputed':False})
        # Success candidates need an earlier observation in the preceding phase
        # and a reported next-phase start, not merely a current highest phase.
        for phase in [1,2]:
            low=[e for e in activity if e['phases']==[phase] and not e['combined_phase_label']]
            high=sorted((e for e in activity if e['kind']=='phase_start_reported' and e['phases']==[phase+1] and not e['combined_phase_label']),key=lambda e:e['date_lower'])
            for h in high:
                prior=[e for e in low if e['date_upper']<h['date_lower']]
                if prior:
                    l=min(prior,key=lambda e:e['date_lower'])
                    outcomes.append({'candidate_pair_id':cp,'kind':'phase_progression_candidate','phase':phase,
                        'date_lower':h['date_lower'],'date_upper':h['date_upper'],'source_event_ids':[l['event_id'],h['event_id']],
                        'status':'vendor_supported_ordered_phase_evidence','identity_hold':quarantined,
                        'duration_is_exact_phase_duration':False});break
        explicit_stops=[e for e in ee if e['kind']=='reported_programme_stop']
        for e in explicit_stops:
            ph=e['phases'] or (list(stop_ph) if len(stop_ph)==1 else [])
            if len(ph)!=1 or e['combined_phase_label']:continue
            later=any(a['date_lower']>e['date_upper'] for a in activity)
            outcomes.append({'candidate_pair_id':cp,'kind':'reported_stop_candidate','phase':ph[0],
                'date_lower':e['date_lower'],'date_upper':e['date_upper'],'source_event_ids':[e['event_id']],
                'status':'vendor_stop_scope_review' if live or later else 'vendor_supported_stop_candidate',
                'later_activity_or_live_listing':live or later,'identity_hold':quarantined})
        absence=[e for e in ee if e['kind']=='last_mentioned_assertion']
        reason='no_explicit_last_mentioned_assertion'
        if absence:
            last=max(absence+activity,key=lambda e:e['date_upper'])
            lo,hi=plus_years(last['date_lower'],2),plus_years(last['date_upper'],2)
            if quarantined:reason='identity_hold'
            elif live:reason='live_or_marketed_listing_conflict'
            elif len(stop_ph)!=1:reason='no_unique_clinical_stopping_phase'
            elif max(status_ph or stop_ph)>max(stop_ph):reason='higher_phase_elsewhere_in_history'
            elif hi>CUTOFF:reason='two_year_interval_not_elapsed'
            elif any(e['kind'] in ['FDA_approval_date_field','NDA_submission_date_field','US_approval_text_candidate','US_regulatory_submission_reported'] and e['date_upper']>=last['date_lower'] for e in ee):reason='regulatory_activity_conflict'
            else:
                reason='vendor_inactivity_rule_candidate'
                outcomes.append({'candidate_pair_id':cp,'kind':'presumed_termination_2y','phase':next(iter(stop_ph)),
                    'date_lower':lo,'date_upper':hi,'source_event_ids':[last['event_id']]+[e['event_id'] for e in absence],
                    'status':'vendor_supported_inactivity_assumption','last_activity_lower':last['date_lower'],'last_activity_upper':last['date_upper'],
                    'source_surveillance_assumed':'Vendor explicit no-update assertion plus reconciled listing statuses; not independent exhaustive surveillance',
                    'ninety_fifth_percentile_timing_applied':False,'identity_hold':False,
                    'molecule_family_review_needed':r['identity_family_size']>1})
        if absence:inactivity_reasons[reason]+=1
        summary={'candidate_pair_id':cp,'vendor_product_id':r['vendor_product_id'],'names':r['names'],'vendor_indication':r['vendor_indication'],
            'all_observations':len(by[cp]),'pre_cutoff_observations':len(ee),'clinical_activity_observations':len(activity),
            'has_explicit_absence_assertion':bool(absence),'inactivity_disposition':reason,
            'latest_observed_clinical_activity':max((e['date_upper'] for e in activity),default=None),
            'live_or_marketed_listing':live,'identity_hold':quarantined,'phase_view_ready':False}
        summaries.append(summary)
        for k,v in [('with_any_dated_observation',bool(by[cp])),('with_pre_cutoff_observation',bool(ee)),('with_clinical_activity',bool(activity)),('with_absence_assertion',bool(absence))]:summary_counts[k]+=v
    writelines(D/'programme_event_coverage.jsonl.gz',summaries)
    writelines(D/'phase_outcome_candidates.jsonl.gz',outcomes)
    # Freeze a small stratified extraction audit; this is not a population sample.
    audit=[]
    for kind in ['phase_start_reported','phase_activity_reported','phase_results_or_completion','reported_programme_stop','last_mentioned_assertion','forecast_or_mixed_clause']:
        rr=[e for e in events if e['kind']==kind and e['before_outcome_cutoff']]
        for e in sorted(rr,key=lambda x:hashlib.sha256(('audit-v1'+x['event_id']).encode()).hexdigest())[:6]:
            r=master[e['candidate_pair_id']];audit.append(dict(e,names=r['names'],indication=r['vendor_indication']))
    if not (D/'fixed_extraction_audit.json').exists():dump(D/'fixed_extraction_audit.json',audit)
    out={'original_inventory_preserved':len(summaries),'comments_read':comments,'dated_observation_counts':dict(counts),
        'coverage':dict(summary_counts),'outcome_candidate_counts':dict(collections.Counter(e['kind'] for e in outcomes)),
        'inactivity_dispositions':dict(inactivity_reasons),'new_external_requests':0,'new_PoS':None,
        'limitations':['Rule-based vendor extraction with preserved provenance; not comprehensive independently validated programme histories.',
            'No inactive inference from search failure; presumed cessation requires explicit dated absence assertion and consistent status.',
            'Combined phases, forecast clauses, healthy-volunteer scope, commercial events and identity conflicts remain separately visible.',
            'No 95th-percentile backdating applied without a validated phase-duration distribution.',
            'Prior disease/identity eligibility and sampling gates remain; do not calculate broad PoS by treating extracted records as representative.']}
    assert len(summaries)==199342
    dump(D/'summary.json',out)
    print(json.dumps(out,indent=2))


if __name__=='__main__':main()
