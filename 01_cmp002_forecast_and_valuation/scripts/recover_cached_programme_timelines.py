"""Join cached registry and vendor evidence without new network collection.

All output rates are extraction diagnostics, never calibrated population PoS.
Registry current-phase/start associations remain explicit timing proxies.
"""
import collections, gzip, hashlib, json, re
from reconstruct_public_history_pilot import P, readlines, writelines, dump, date_bounds
from report_full_inventory import LABELS
from reconcile_vendor_event_evidence import window
from extract_vendor_development_events import DATE_TOKEN,bounds,classify

D=P/'data/cached_timeline_recovery_2026-12-02'
E=P/'data/evaluate_enrichment_2026-12-02'
V=P/'data/vendor_event_extraction_2026-12-02'
B=P/'data/full_inventory_2026-12-01'
A=P/'data/event_verification_2026-12-02'
CUTOFF='2026-11-16'
MODES=['documented_start','registry_proxy','expanded_registry_proxy','interval_timing']


def ident(*xs):
    return hashlib.sha256('|'.join(map(str,xs)).encode()).hexdigest()[:20]


def bucket(rs):
    ss=' '.join(s for r in rs for s in r['raw_ww_statuses'])
    if 'Marketed' in ss or 'Approved' in ss:return 'approval_claim'
    if 'Abandoned' in ss or 'Suspended' in ss:return 'stop_claim'
    return 'active_or_other_claim'


def parenthesis_safe_clauses(chunk):
    depth=0;start=0;parts=[]
    for i,c in enumerate(chunk):
        if c=='(':depth+=1
        elif c==')':depth=max(0,depth-1)
        elif c==';' and depth==0:parts.append(chunk[start:i]);start=i+1
    parts.append(chunk[start:])
    return [c.strip(' .\n') for part in parts for c in re.split(r'(?<=[a-z0-9)])\.\s+(?=[A-Z])',part) if c.strip(' .\n')]


def main():
    D.mkdir(parents=True,exist_ok=True)
    master={r['candidate_pair_id']:r for r in readlines(E/'enriched_full_inventory.jsonl.gz')}
    masks={r['candidate_pair_id']:r['product_signal_enriched_mask'] for r in readlines(E/'candidate_funnel_membership.jsonl.gz')}
    rare={r['indication']:r['working_rare_reference_screen'] for r in json.loads((V/'working_rarity_crosswalk.json').read_text())}
    reviews={r['candidate_pair_id']:r for r in json.loads((A/'aso_candidate_reviews.json').read_text())}
    corrections=json.loads((D/'audit_rule_corrections.json').read_text()) if (D/'audit_rule_corrections.json').exists() else {}
    registry_holds={r['working_programme_id'] for r in corrections.get('exclude_registry_for_programmes',[])}
    scoped_overrides={(r['working_programme_id'],r['nct_id']):r for r in corrections.get('accept_scoped_trials',[])}
    context={r['nct_id']:r for r in readlines(D/'cached_trial_context.jsonl.gz')} if (D/'cached_trial_context.jsonl.gz').exists() else {}
    external_scope_holds={r['candidate_pair_id'] for r in json.loads((V/'external_scope_corrections.json').read_text()) if r['action']=='hold_indication_scope'}
    cpgroup={};groups=collections.defaultdict(list);held=[];allmap=[]
    for cp,r in master.items():
        rv=reviews.get(cp,{})
        key=rv.get('same_programme_key') or r['candidate_ingredient_disease_family']
        cpgroup[cp]=key;groups[key].append(cp)
        allmap.append({'candidate_pair_id':cp,'working_programme_id':key,'canonical_identity_verified':False})
    writelines(D/'all_candidate_programme_mapping.jsonl.gz',allmap)
    meta={}
    for k,cps in groups.items():
        rs=[master[c] for c in cps];mm=[]
        for cp in cps:
            m=list(masks[cp])
            if rare[master[cp]['vendor_indication']] is False:m[1:]=[False]*(len(m)-1)
            mm.append(m)
        mask=[True if any(m[i] is True for m in mm) else False if all(m[i] is False for m in mm) else None for i in range(len(LABELS))]
        ids=sorted({r['vendor_product_id'] for r in rs})
        bad_identity=any(r['structured_enrichment'].get('identity_correction_id') for r in rs if r['vendor_product_id']!='40790')
        bad_scope=any(c in external_scope_holds or reviews.get(c,{}).get('decision') in {'wrong_indication_support','broad_placeholder_no_independent_entry','indication_entry_unverified','individualized_planned'} for c in cps)
        meta[k]={'working_programme_id':k,'candidate_pair_ids':cps,'vendor_product_ids':ids,
            'names':sorted({n for r in rs for n in r['names']}),'indications':sorted({r['vendor_indication'] for r in rs}),
            'peer_mask':mask,'multi_product_family':len(ids)>1,'identity_hold':bad_identity,
            'tofersen_predecessor_split':ids==['40790'],
            'scope_hold':bad_scope,'clinical_screen':mask[0] is True,'status_bucket':bucket(rs),
            'all_cns':any(r['cns'] is True for r in rs),'alzheimer':any(r['vendor_indication']=="Alzheimer's disease" for r in rs),
            'biosimilar_signal':any(r['evaluate_enrichment']['product_signals'].get('vendor_biosimilar_wording') for r in rs)}
    observations={};by=collections.defaultdict(list);counts=collections.Counter();rejections=collections.Counter();combined={}
    def add_combined(cp,phases,lo,hi,source):
        k=cpgroup[cp];m=meta[k]
        if not m['clinical_screen'] or m['identity_hold'] or m['scope_hold'] or not hi or hi>CUTOFF:return
        if m['tofersen_predecessor_split'] and (source.get('kind') or source.get('nct_id')=='NCT01041222'):return
        key=ident(k,phases,lo,source.get('nct_id') or source.get('event_id'))
        combined[key]={'observation_id':key,'working_programme_id':k,'phases':phases,'date_lower':lo,'date_upper':hi,
            'source':source,'phase_components_separately_entered':False}
    def add(o):
        k=o['working_programme_id'];m=meta[k]
        if m['tofersen_predecessor_split'] and (o['source_kind'].startswith('vendor') or o.get('nct_id')=='NCT01041222'):
            rejections['tofersen_unscoped_vendor_or_predecessor_source']+=1;return
        if not m['clinical_screen'] or m['identity_hold'] or m['scope_hold']:
            rejections['ineligible_or_known_scope_identity_hold']+=1;return
        if o['date_upper']>CUTOFF:return
        o['activity_started']=o['start_reported']
        o['extension_or_rollover']=bool(re.search(r'\bextension\b|\bOLE\b|roll[- ]?over',o.get('text',''),re.I)) or context.get(o.get('nct_id'),{}).get('extension_or_rollover',False)
        if o['extension_or_rollover']:o['start_reported']=False
        key=ident(k,o['source_kind'],o.get('source_event_id') or o.get('nct_id'),o['phase'],o['date_lower'])
        if key in observations:return
        o['observation_id']=key;observations[key]=o;by[k].append(o);counts[o['source_kind']]+=1
    for e in readlines(V/'dated_vendor_observations.jsonl.gz'):
        if not e['before_outcome_cutoff'] or e['kind'] not in {'phase_start_reported','phase_activity_reported','phase_results_or_completion'}:continue
        if len(e['phases'])!=1 or e['combined_phase_label']:
            if e['phases'] in [[1,2],[2,3]]:add_combined(e['candidate_pair_id'],e['phases'],e['date_lower'],e['date_upper'],e)
            rejections['combined_or_multiple_vendor_phase']+=1;continue
        cp=e['candidate_pair_id']
        add({'working_programme_id':cpgroup[cp],'source_candidate_pair_id':cp,'phase':e['phases'][0],
            'date_lower':e['date_lower'],'date_upper':e['date_upper'],'source_kind':'vendor',
            'start_reported':e['kind']=='phase_start_reported','registry_proxy':False,'core_registry':False,
            'source_event_id':e['event_id'],'source_comment_id':e['source_comment_id'],
            'source_csv_record':e['source_csv_record'],'text':e['text'],'kind':e['kind']})
    # Repair a discovered recall error without overwriting the frozen earlier
    # extraction: semicolons inside (trial name; n=...) are not sentence breaks.
    old_signatures={(o.get('source_candidate_pair_id'),o['date_lower'],o['phase'],o.get('text')) for o in observations.values()}
    repair_count=0;repaired=[]
    for r in readlines(E/'comment_leads.jsonl.gz'):
        cp=r['candidate_pair_id'];text=r['text'];ms=list(DATE_TOKEN.finditer(text))
        if cp not in cpgroup:continue
        for i,m in enumerate(ms):
            pre=text[max(0,m.start()-45):m.start()]
            if m.start() and not re.search(r'(?:[.;(\n]\s*|\s{2,})$',pre):continue
            b=bounds(m[0])
            if not b or b[1]>CUTOFF:continue
            end=ms[i+1].start() if i+1<len(ms) else len(text)
            for clause in parenthesis_safe_clauses(text[m.end():end]):
                kind,ph,mixed=classify(clause)
                if kind not in {'phase_start_reported','phase_activity_reported','phase_results_or_completion'}:continue
                source={'event_id':'REPAIRED-'+ident(cp,r['comment_id'],m.start(),clause),'kind':kind,
                    'text':clause,'source_comment_id':r['comment_id'],'source_csv_record':r['first_source_record'],'text_offset':m.start()}
                if mixed or len(ph)!=1:
                    if ph in [[1,2],[2,3]]:add_combined(cp,ph,b[0],b[1],source)
                    continue
                sig=(cp,b[0],ph[0],clause)
                if sig in old_signatures:continue
                old_signatures.add(sig)
                o={'working_programme_id':cpgroup[cp],'source_candidate_pair_id':cp,'phase':ph[0],
                    'date_lower':b[0],'date_upper':b[1],'source_kind':'vendor_clause_repaired',
                    'start_reported':kind=='phase_start_reported','registry_proxy':False,'core_registry':False,
                    'source_event_id':source['event_id'],'source_comment_id':r['comment_id'],
                    'source_csv_record':r['first_source_record'],'text':clause,'kind':kind,
                    'repair_basis':'parenthesis-aware clause boundary; same archived source, not independent corroboration'}
                add(o);repaired.append(o);repair_count+=1
    writelines(D/'repaired_vendor_clause_candidates.jsonl.gz',repaired)
    if not (D/'fixed_clause_repair_audit.json').exists():
        check=[]
        for kind in ['phase_start_reported','phase_activity_reported','phase_results_or_completion']:
            candidates=[r for r in repaired if r['kind']==kind and r.get('observation_id')]
            for r in sorted(candidates,key=lambda r:ident('repair-audit1',r['source_event_id']))[:2]:
                check.append(dict(r,names=meta[r['working_programme_id']]['names'],indications=meta[r['working_programme_id']]['indications']))
        dump(D/'fixed_clause_repair_audit.json',check)
    # Map the pre-existing exact family/disease links, not every product-only hit.
    familygroups=collections.defaultdict(set)
    for cp,r in master.items():familygroups[r['candidate_ingredient_disease_family']].add(cpgroup[cp])
    accepted_registry={};registry_excluded=[]
    for e in readlines(B/'registry_family_disease_events.jsonl.gz'):
        reason=None
        family=e['family']+'|'+e['indication_id']
        override=next((scoped_overrides[k,e['nct_id']] for k in familygroups[family] if (k,e['nct_id']) in scoped_overrides),None)
        if not e['unique_family_match']:reason='ambiguous_alias'
        elif not e['experimental'] or e['comparator_only']:reason='no_experimental_role'
        elif not e['single_disease_scope'] and not override:reason='basket_or_ambiguous_disease'
        elif e['bioequivalence']:reason='bioequivalence'
        elif e['healthy_volunteer_title']:reason='healthy_requires_indication_intent'
        elif e['start'].get('type')!='ACTUAL' or not e['start_bounds'][1]:reason='no_reported_actual_start'
        elif e['start_bounds'][1]>CUTOFF:reason='post_cutoff_start'
        elif not e['source_version_pre_cutoff']:reason='source_version_after_cutoff'
        elif e['overall_status'] in {'WITHDRAWN','NOT_YET_RECRUITING'} or e['enrollment'].get('count',0)<=0:reason='no_positive_entry_signal'
        elif re.search(r'no (subjects|patients|participants).{0,30}(dosed|treated|enrolled)|prior to.{0,30}administration',e.get('why_stopped') or '',re.I):reason='explicit_non_entry'
        elif e['phase_number'] not in [1,2,3]:
            if e['phases'] in [['PHASE1','PHASE2'],['PHASE2','PHASE3']]:
                for k in familygroups[family]:
                    if k not in registry_holds:add_combined(groups[k][0],[int(x[-1]) for x in e['phases']],e['start_bounds'][0],e['start_bounds'][1],e)
            reason='combined_nonclinical_or_phase4'
        if reason:
            rejections[reason]+=1
            if reason in {'no_experimental_role','basket_or_ambiguous_disease','no_positive_entry_signal','combined_nonclinical_or_phase4'}:
                registry_excluded.append(dict(e,hold_reason=reason))
            continue
        for k in familygroups[family]:
            if k in registry_holds:
                rejections['reviewed_formulation_mismatch']+=1;continue
            cx=context.get(e['nct_id'],{});am=cx.get('arms_interventions',{})
            armtypes={a['label']:a.get('type') for a in am.get('armGroups',[])}
            active_counts=collections.Counter(l for it in am.get('interventions',[]) if it.get('type') in {'DRUG','BIOLOGICAL','GENETIC','COMBINATION_PRODUCT'} and not re.search(r'placebo',it.get('name',''),re.I) for l in it.get('armGroupLabels',[]))
            # Exact matched focal intervention, not merely another drug in an arm.
            focal_arms=[l for it in am.get('interventions',[]) if it.get('name')==e['intervention'] for l in it.get('armGroupLabels',[])]
            mono=any(armtypes.get(l)=='EXPERIMENTAL' and active_counts[l]==1 for l in focal_arms) if am else e['monotherapy_experimental_arm']
            o={'working_programme_id':k,'phase':e['phase_number'],'date_lower':e['start_bounds'][0],
               'date_upper':e['start_bounds'][1],'source_kind':'registry','start_reported':True,
               'registry_proxy':True,'core_registry':e['industry_lead'] and mono and (not override or override['core']),
               'nct_id':e['nct_id'],'source_file':e['source_file'],'source_pointer':e['source_pointer'],
               'experimental':True,'enrollment':e['enrollment'],'overall_status':e['overall_status'],
               'lead_sponsor':e['lead_sponsor'],'matched_aliases':e['matched_aliases'],'reviewed_scope_override':override,
               'warning':'Current single phase assigned to actual start as an explicit timing proxy; historical phase-at-start not verified.'}
            add(o);accepted_registry[k,e['nct_id']]=e
    # Reuse already reviewed product/indication links missed by exact disease labels.
    trialcache={r['nct_id']:r for r in readlines(A/'target_registry_sources.jsonl.gz')}
    for r in readlines(A/'asof_registry_sources.jsonl.gz'):trialcache[r['nct_id']]=r
    for cp,rv in reviews.items():
        n=rv.get('reviewed_trial');k=cpgroup[cp]
        if not n or n not in trialcache or (k,n) in accepted_registry:continue
        if rv['decision'] in {'basket_subtypes_required','individualized_separate_lane','individualized_planned','scope_consolidation','wrong_indication_support','clinical_entry_unresolved','indication_entry_unverified'}:continue
        t=trialcache[n];s=t['protocolSection'];st=s['statusModule'];ds=s['designModule'];ph=ds.get('phases',[])
        start=st.get('startDateStruct',{});lo,hi=date_bounds(start.get('date'));en=ds.get('enrollmentInfo',{})
        if start.get('type')!='ACTUAL' or not hi or hi>CUTOFF or en.get('count',0)<=0:continue
        if st.get('lastUpdatePostDateStruct',{}).get('date','9999')>CUTOFF:continue
        if st['overallStatus'] in ['WITHDRAWN','NOT_YET_RECRUITING']:continue
        if ph in [['PHASE1','PHASE2'],['PHASE2','PHASE3']]:
            add_combined(cp,[int(x[-1]) for x in ph],lo,hi,{'nct_id':n,'source_file':t['source_file'],
                'source_pointer':t['source_pointer'],'prior_review_file':'data/event_verification_2026-12-02/aso_candidate_reviews.json'})
            continue
        if len(ph)!=1 or ph[0] not in ['PHASE1','PHASE2','PHASE3']:continue
        sponsor=s.get('sponsorCollaboratorsModule',{}).get('leadSponsor',{})
        add({'working_programme_id':k,'source_candidate_pair_id':cp,'phase':int(ph[0][-1]),'date_lower':lo,'date_upper':hi,
            'source_kind':'registry_reviewed_scope','start_reported':True,'registry_proxy':True,'core_registry':sponsor.get('class')=='INDUSTRY',
            'nct_id':n,'source_file':t['source_file'],'source_pointer':t['source_pointer'],
            'prior_review_file':'data/event_verification_2026-12-02/aso_candidate_reviews.json',
            'enrollment':en,'overall_status':st['overallStatus'],'lead_sponsor':sponsor,
            'warning':'Scope previously reviewed; current phase-at-start remains a timing proxy.'})
    writelines(D/'phase_observations.jsonl.gz',observations.values())
    writelines(D/'combined_phase_observations.jsonl.gz',combined.values())
    # Retain vendor outcomes and deduplicate listings only at the working-family level.
    prior=collections.defaultdict(list)
    for o in readlines(V/'working_programme_phase_evidence.jsonl.gz'):
        k=cpgroup[o['candidate_pair_id']]
        if meta[k]['identity_hold'] or meta[k]['scope_hold']:continue
        rv=reviews.get(o['candidate_pair_id'],{})
        if o['working_outcome']!='vendor_supported_progression' and rv.get('decision') in {'recent_trial_stop','trial_stop_programme_scope_review','partner_exit_not_molecule_failure','continued_after_sponsor_change','continued_after_unexercised_option','sponsor_exit_unresolved'}:
            held.append({'mode':'all','working_programme_id':k,'phase':o['phase'],'reason':'prior_review_trial_stop_or_partner_exit_not_programme_failure','outcome':o});continue
        if o['working_outcome']!='vendor_supported_progression' and rv.get('clinical_observation',{}).get('current_phase_labels') in [['PHASE1','PHASE2'],['PHASE2','PHASE3']]:
            held.append({'mode':'all','working_programme_id':k,'phase':o['phase'],'reason':'combined_phase_stop_allocation_unresolved','outcome':o});continue
        # Rebuild I-to-II/II-to-III successes from the joined chronology so old
        # extraction mistakes cannot survive beside newly corrected timelines.
        if o['phase'] in [1,2] and o['working_outcome']=='vendor_supported_progression':continue
        prior[k,o['phase']].append(o)
    approvals={k:min(o['date_lower'] for o in os) for (k,p),os in prior.items() if p=='regulatory'}
    # Only reuse primary outcomes with explicit phase and pair mapping.
    scoped={e['event_id']:e for e in json.loads((A/'scoped_event_ledger.json').read_text())}
    for e in json.loads((A/'supported_phase_outcomes.json').read_text()):
        ev=scoped[e['event_id']]
        for cp in ev['inventory_candidate_ids']:
            k=cpgroup[cp]
            if meta[k]['identity_hold'] or meta[k]['scope_hold']:continue
            ph='regulatory' if e['phase']=='NDA/BLA review' else {'Phase I':1,'Phase III':3}.get(e['phase'])
            if ph is None:continue
            date=e['event_or_disclosure_date']
            prior[k,ph].append({'candidate_pair_id':cp,'phase':ph,'working_outcome':'vendor_supported_progression' if ph=='regulatory' else 'reported_termination',
                'date_lower':date,'date_upper':date,'chosen_evidence':{'external_source':e['source'],'prior_event_id':e['event_id']},'primary_reviewed':True})
            if ph=='regulatory':approvals[k]=min(date,approvals.get(k,date))
    progressions=[];timeline=[];combby=collections.defaultdict(list)
    for c in combined.values():combby[c['working_programme_id']].append(c['observation_id'])
    for k,m in meta.items():
        obs=sorted(by[k],key=lambda e:(e['date_lower'],e['phase'],e['observation_id']))
        clinical=[e for e in obs if k not in approvals or e['date_lower']<approvals[k]]
        for a,b in [(1,2),(2,3)]:
            low=[e for e in clinical if e['phase']==a];high=[e for e in clinical if e['phase']==b]
            for h in high:
                earlier_stage_attained=[e for e in clinical if e['phase']>=b and not e['extension_or_rollover'] and e['date_upper']<h['date_lower']]
                if earlier_stage_attained:
                    counts['later_stage_observation_not_first_transition']+=1;continue
                ls=[e for e in low if e['date_upper']<h['date_lower'] and e.get('nct_id')!=h.get('nct_id') or
                    e['date_upper']<h['date_lower'] and not e.get('nct_id') and not h.get('nct_id')]
                if not ls:continue
                l=min(ls,key=lambda e:(e['registry_proxy'],e['date_lower']))
                if h['start_reported']:
                    if h['registry_proxy']:grade='registry_proxy' if h['core_registry'] and (not l['registry_proxy'] or l['core_registry']) else 'expanded_registry_proxy'
                    else:grade='documented_start' if not l['registry_proxy'] or l['core_registry'] else 'expanded_registry_proxy'
                    lo,hi=h['date_lower'],h['date_upper']
                else:grade='interval_timing';lo=l['date_lower'];hi=h['date_upper']
                progressions.append({'transition_id':ident(k,a,l['observation_id'],h['observation_id']),
                    'working_programme_id':k,'from_phase':a,'to_phase':b,'date_lower':lo,'date_upper':hi,
                    'evidence_grade':grade,'lower_observation_id':l['observation_id'],'higher_observation_id':h['observation_id'],
                    'distinct_trials':not l.get('nct_id') or not h.get('nct_id') or l['nct_id']!=h['nct_id'],
                    'window':window(lo,hi),'historical_phase_at_start_verified':not h['registry_proxy']})
        timeline.append(dict(m,observation_ids=[e['observation_id'] for e in obs],
            combined_phase_observation_ids=combby[k],
            pre_approval_observation_ids=[e['observation_id'] for e in clinical],
            first_observed_phase_date=clinical[0]['date_lower'] if clinical else None,
            highest_observed_phase=max((e['phase'] for e in clinical),default=None),
            same_indication_approval_date_claim=approvals.get(k),
            canonical_programme_eligibility_complete=False))
    writelines(D/'programme_timelines.jsonl.gz',timeline)
    writelines(D/'ordered_progression_evidence.jsonl.gz',progressions)
    # A separate later Phase III can follow a combined I/II study; do not invent
    # a separately observed I-to-II transition inside that combined study.
    pathways=[]
    for c in combined.values():
        if c['phases']!=[1,2]:continue
        k=c['working_programme_id'];cn=c['source'].get('nct_id')
        later=[e for e in by[k] if e['phase']==3 and not e['extension_or_rollover'] and e['date_lower']>c['date_upper']
            and (not cn or cn!=e.get('nct_id')) and (k not in approvals or e['date_lower']<approvals[k])]
        if later:
            h=min(later,key=lambda e:e['date_lower'])
            pathways.append({'working_programme_id':k,'pathway':'combined_I_II_to_III','date_lower':h['date_lower'] if h['start_reported'] else c['date_lower'],
                'date_upper':h['date_upper'],'lower_observation_id':c['observation_id'],'higher_observation_id':h['observation_id'],
                'upper_registry_timing_proxy':h['registry_proxy'],'start_date_reported':h['start_reported'],
                'counts_as_separate_I_to_II_success':False})
    pathwayfirst={}
    for x in sorted(pathways,key=lambda x:x['date_lower']):pathwayfirst.setdefault(x['working_programme_id'],x)
    writelines(D/'combined_stage_pathways.jsonl.gz',pathwayfirst.values())
    pg=collections.defaultdict(list)
    for o in progressions:pg[o['working_programme_id'],o['from_phase']].append(o)
    resolved=[]
    for mode in MODES:
        allowed=set(MODES[:MODES.index(mode)+1])
        for k,p in sorted(set(prior)|set(pg),key=lambda x:(x[0],str(x[1]))):
            m=meta[k]
            if not m['clinical_screen'] or m['identity_hold'] or m['scope_hold']:continue
            old=prior.get((k,p),[]);new=[o for o in pg.get((k,p),[]) if o['evidence_grade'] in allowed]
            succ=[dict(o,origin='vendor_or_prior_primary') for o in old if o['working_outcome']=='vendor_supported_progression']
            succ += [dict(o,origin='joined_timeline',working_outcome='vendor_supported_progression') for o in new]
            stops=[o for o in old if o['working_outcome']!='vendor_supported_progression']
            if k in approvals and p!='regulatory':stops=[o for o in stops if o['date_upper']<approvals[k]]
            # New dated phase activity can expose a restart or obsolete cessation.
            cleanstops=[]
            for o in stops:
                later=[e for e in by[k] if e['activity_started'] and e['date_lower']>o['date_upper'] and
                    (not e['registry_proxy'] or mode!='documented_start' and (e['core_registry'] or mode in MODES[2:]))]
                if later:
                    held.append({'mode':mode,'working_programme_id':k,'phase':p,'reason':'later_dated_start_conflicts_with_cessation',
                        'outcome':o,'later_observation_ids':[e['observation_id'] for e in later]})
                else:cleanstops.append(o)
            if succ and cleanstops:
                held.append({'mode':mode,'working_programme_id':k,'phase':p,'reason':'same_phase_success_stop_conflict','outcome_records':len(succ)+len(cleanstops)});continue
            if succ:
                chosen=min(succ,key=lambda o:(o['date_lower'],o['date_upper']));outcome='progression'
            elif cleanstops:
                reported=[o for o in cleanstops if o['working_outcome']=='reported_termination']
                chosen=max(reported or cleanstops,key=lambda o:(o.get('primary_reviewed',False),o['date_upper']))
                outcome='reported_stop' if reported else 'presumed_stop'
            else:continue
            resolved.append({'mode':mode,'working_programme_id':k,'phase':p,'outcome':outcome,
                'date_lower':chosen['date_lower'],'date_upper':chosen['date_upper'],
                'window':window(chosen['date_lower'],chosen['date_upper']),'evidence':chosen,
                'peer_mask':m['peer_mask'],'multi_product_family':m['multi_product_family'],
                'all_cns':m['all_cns'],'alzheimer':m['alzheimer'],
                'population_PoS_eligible':False})
    writelines(D/'working_phase_outcomes.jsonl.gz',resolved);writelines(D/'held_outcomes.jsonl.gz',held)
    samplefile=D/'fixed_timeline_audit_24.json'
    if not samplefile.exists():
        sampled=[];seen=set();bs=collections.defaultdict(list)
        for o in progressions:
            m=meta[o['working_programme_id']]
            if o['evidence_grade'] in ['documented_start','registry_proxy']:bs[m['status_bucket'],o['evidence_grade']].append(o)
        for key,items in sorted(bs.items()):
            for o in sorted(items,key=lambda x:ident('audit1',x['transition_id'])):
                if o['working_programme_id'] in seen:continue
                sampled.append({'stratum':list(key),'programme':meta[o['working_programme_id']],'transition':o,
                    'lower':observations[o['lower_observation_id']],'higher':observations[o['higher_observation_id']]})
                seen.add(o['working_programme_id'])
                if sum(x['stratum']==list(key) for x in sampled)==3:break
        excluded=sorted(registry_excluded,key=lambda x:ident('exclude1',x['family'],x['indication_id'],x['nct_id']))
        for e in excluded:
            if len(sampled)>=24:break
            ks=familygroups[e['family']+'|'+e['indication_id']]
            k=next(iter(sorted(ks))) if ks else None
            if k and k not in seen:
                sampled.append({'stratum':['excluded_link',e['hold_reason']],'programme':meta[k],'registry_record':e});seen.add(k)
        dump(samplefile,{'design':'Frozen 24-case stratified diagnostic sample; not representative precision/recall validation. Three per available outcome/grade stratum plus excluded-link controls.','records':sampled})
    summary={'raw_candidates_preserved':len(master),'working_family_indication_groups':len(groups),
        'groups_with_phase_observations':len({k for k,v in by.items() if v}),'phase_observations':len(observations),
        'observation_sources':{k:v for k,v in counts.items() if k!='later_stage_observation_not_first_transition'},
        'later_observations_not_original_transition':counts['later_stage_observation_not_first_transition'],
        'combined_phase_observations':len(combined),'distinct_combined_I_II_to_III_pathways':len(pathwayfirst),
        'additional_vendor_clause_candidates':repair_count,
        'registry_exclusion_counts':dict(rejections),
        'ordered_evidence_records':len(progressions),'distinct_programme_phase_advances':len(pg),
        'evidence_grades':dict(collections.Counter(o['evidence_grade'] for o in progressions)),
        'new_network_requests':0,'new_calibrated_population_PoS':None,
        'working_outcomes_by_mode':{mode:dict(collections.Counter(r['outcome'] for r in resolved if r['mode']==mode)) for mode in MODES}}
    dump(D/'recovery_summary.json',summary);print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
