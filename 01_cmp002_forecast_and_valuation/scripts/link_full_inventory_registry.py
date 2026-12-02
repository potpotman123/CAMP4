"""Linear-time all-status trial linkage, preserving uncertainty and all candidates.

Exact normalized intervention aliases only; no title mentions, fuzzy substring
matches, disease-basket multiplication or trial-stop => programme-failure rule.
"""
import argparse,collections,gzip,hashlib,json,re
from pathlib import Path
from reconstruct_public_history_pilot import P,readlines,writelines,dump,norm,date_bounds,aliases
from clean_full_inventory import D,S,dn
CUTOFF='2026-11-16'
DRUG_TYPES={'DRUG','BIOLOGICAL','GENETIC','COMBINATION_PRODUCT'}
PHASES={'PHASE1':1,'PHASE2':2,'PHASE3':3,'PHASE4':4}

def main(limit=None):
    out=D if limit is None else P/'work/full_inventory_linkage_check'
    out.mkdir(parents=True,exist_ok=True)
    products={p['vendor_product_id']:p for p in readlines(D/'product_identity_crosswalk.jsonl.gz')}
    aa=collections.defaultdict(set);family_products=collections.defaultdict(list)
    for p in products.values():
        family_products[p['ingredient_family_id']].append(p['vendor_product_id'])
        for a in aliases(p):aa[a['key']].add(p['ingredient_family_id'])
    diseases=json.loads((D/'disease_crosswalk.json').read_text());di=collections.defaultdict(set)
    for d in diseases:
        for a in d['aliases']:di[a].add(d['indication_id'])
    pairs=list(readlines(D/'cleaned_inventory.jsonl.gz'))
    byfamily=collections.defaultdict(list);byfd=collections.defaultdict(list)
    for p in pairs:
        f=products[p['vendor_product_id']]['ingredient_family_id'];byfamily[f].append(p['candidate_pair_id'])
        byfd[(f,p['indication_id'])].append(p['candidate_pair_id'])
    familyhits=collections.Counter();familyunique=collections.Counter();pairhits=collections.defaultdict(list)
    cnt=collections.Counter();statuses=collections.Counter();seen=set();trial_samples=[]
    files=sorted((S/'registry').glob('page_*.json.gz'))
    acquisition=json.loads((D/'acquisition/registry_priority_acquisition_summary.json').read_text())
    if limit is None:assert acquisition['status']=='complete',acquisition
    else:files=files[:limit]

    def event_rows():
        for page_no,fn in enumerate(files,1):
            meta=json.loads(fn.with_name(fn.name.replace('.json.gz','.meta.json')).read_text())
            raw=gzip.decompress(fn.read_bytes());assert hashlib.sha256(raw).hexdigest()==meta['decoded_sha256']
            js=json.loads(raw)
            for ti,s in enumerate(js['studies']):
                p=s['protocolSection'];im=p['identificationModule'];n=im['nctId'];assert n not in seen;seen.add(n)
                st=p['statusModule'];de=p.get('designModule',{});ar=p.get('armsInterventionsModule',{})
                phases=de.get('phases',[]);start=st.get('startDateStruct',{});en=de.get('enrollmentInfo',{})
                lo,hi=date_bounds(start.get('date'));post=st.get('lastUpdatePostDateStruct',{}).get('date')
                pre=bool(post and post<=CUTOFF);conditions=p.get('conditionsModule',{}).get('conditions',[])
                disease_sets=[di.get(dn(c),set()) for c in conditions]
                dids=set().union(*disease_sets) if disease_sets else set()
                # All disease labels must map uniquely to the same catalogue
                # disease to claim a single indication trial-scope anchor.
                one_scope=bool(disease_sets) and all(len(x)==1 for x in disease_sets) and len(dids)==1
                sponsor=p.get('sponsorCollaboratorsModule',{}).get('leadSponsor',{})
                industry=sponsor.get('class')=='INDUSTRY'
                armtypes={a.get('label'):a.get('type') for a in ar.get('armGroups',[])}
                arm_drugs=collections.Counter(l for it in ar.get('interventions',[]) if it.get('type') in DRUG_TYPES for l in it.get('armGroupLabels',[]))
                title=im.get('briefTitle','')+' '+im.get('officialTitle','')
                be=bool(re.search(r'bioequivalen|bio-equivalen',title,re.I))
                healthy_title=bool(re.search(r'healthy (volunteers|subjects|participants|adults|males|females|men|women|individuals|people)',title,re.I))
                nodose=bool(re.search(r'no (subjects|patients|participants).{0,30}(dosed|treated|enrolled)|prior to.{0,30}administration',st.get('whyStopped',''),re.I))
                positive=bool(lo and lo<=CUTOFF and start.get('type')=='ACTUAL' and en.get('type')=='ACTUAL' and en.get('count',0)>0 and st['overallStatus'] not in {'WITHDRAWN','NOT_YET_RECRUITING'} and not nodose)
                incpositive=bool(lo and lo<=CUTOFF and start.get('type') in {None,'ACTUAL'} and en.get('type')=='ACTUAL' and en.get('count',0)>0 and st['overallStatus'] not in {'WITHDRAWN','NOT_YET_RECRUITING'} and not nodose)
                cnt['trials']+=1;statuses[st['overallStatus']]+=1;cnt['source_version_after_cutoff']+=not pre
                cnt['industry_lead_sponsor']+=industry;cnt['bioequivalence_title']+=be;cnt['healthy_volunteer_title']+=healthy_title
                trial_families=set();trial_unique=set();events={}
                for ii,it in enumerate(ar.get('interventions',[])):
                    if it.get('type') not in DRUG_TYPES:continue
                    keys={norm(x) for x in [it.get('name','')]+it.get('otherNames',[])}
                    matched={k:aa[k] for k in keys if k in aa}
                    fs=set().union(*matched.values()) if matched else set()
                    strong={next(iter(v)) for v in matched.values() if len(v)==1}
                    # Conflicting unique aliases do not resolve to one molecule.
                    unique=next(iter(strong)) if len(strong)==1 and strong<=fs else None
                    if unique and any(len(v)==1 and unique not in v for v in matched.values()):unique=None
                    labs=it.get('armGroupLabels',[]);types={armtypes.get(l) for l in labs}
                    experimental='EXPERIMENTAL' in types
                    comparator_only=bool(types) and types<={'ACTIVE_COMPARATOR','PLACEBO_COMPARATOR','SHAM_COMPARATOR','NO_INTERVENTION'}
                    mono=experimental and any(armtypes.get(l)=='EXPERIMENTAL' and arm_drugs[l]==1 for l in labs)
                    trial_families|=fs
                    if unique:trial_unique.add(unique)
                    for f in fs:
                        for did in dids:
                            if (f,did) not in byfd:continue
                            key=(f,did)
                            good=bool(unique==f and mono and one_scope and positive and industry and not be and not healthy_title and pre and len(phases)==1 and phases[0] in PHASES)
                            rec=dict(family=f,indication_id=did,nct_id=n,source_file=str(fn.relative_to(P)),source_pointer=f'/studies/{ti}',
                                matched_aliases=sorted(k for k,v in matched.items() if f in v),intervention=it.get('name'),
                                unique_family_match=unique==f,experimental=experimental,comparator_only=comparator_only,
                                monotherapy_experimental_arm=mono,single_disease_scope=one_scope,
                                phases=phases,start=start,start_bounds=[lo,hi],enrollment=en,
                                overall_status=st['overallStatus'],why_stopped=st.get('whyStopped'),
                                lead_sponsor=sponsor,industry_lead=industry,bioequivalence=be,healthy_volunteer_title=healthy_title,
                                source_version_pre_cutoff=pre,positive_enrollment_candidate=positive,
                                inclusive_positive_enrollment_candidate=incpositive,strict_phase_anchor_candidate=good,
                                phase_number=PHASES.get(phases[0]) if len(phases)==1 else None,
                                current_trial_status_is_programme_outcome=False)
                            # Prefer stronger intervention evidence within a trial;
                            # count a family/indication/trial only once.
                            rank=lambda x:(x['strict_phase_anchor_candidate'],x['unique_family_match'],x['experimental'],not x['comparator_only'])
                            if key not in events or rank(rec)>rank(events[key]):events[key]=rec
                for f in trial_families:familyhits[f]+=1
                for f in trial_unique:familyunique[f]+=1
                cnt['trials_with_product_alias_hit']+=bool(trial_families)
                cnt['trials_with_indication_link']+=bool(events)
                for (f,did),e in events.items():
                    cnt['family_indication_trial_links']+=1
                    for cp in byfd[(f,did)]:pairhits[cp].append(e)
                    yield e
            if page_no%50==0:print(json.dumps(dict(pages=page_no,trials=len(seen),links=cnt['family_indication_trial_links'])),flush=True)
    writelines(out/'registry_family_disease_events.jsonl.gz',event_rows())
    transitions=[];phasecounts=collections.Counter();eligibility=collections.Counter();coverage=collections.Counter();qa=[]
    families_with_anchor=set()
    def full_rows():
        for p in pairs:
            f=products[p['vendor_product_id']]['ingredient_family_id'];es=pairhits.get(p['candidate_pair_id'],[])
            strict=[e for e in es if e['strict_phase_anchor_candidate']]
            inclusive=[e for e in es if e['unique_family_match'] and e['single_disease_scope'] and e['experimental'] and e['inclusive_positive_enrollment_candidate']]
            first=min(strict,key=lambda e:e['start_bounds'][0]) if strict else None
            endpoints={ph:min((e for e in strict if e['phase_number']==ph),key=lambda e:e['start_bounds'][0],default=None) for ph in [1,2,3,4]}
            entry_window='no_strict_anchor' if not first else 'pre_2010_observed' if first['start_bounds'][1]<'2010-01-01' else '2010_2024_observed' if first['start_bounds'][0]>='2010-01-01' and first['start_bounds'][1]<='2024-12-31' else '2025_plus_or_boundary'
            # First *observed* trial is not first ever clinical entry. Keep phase
            # advancement candidates separately from failures/FDA application events.
            for a,b in [(1,2),(2,3)]:
                if endpoints[a] and endpoints[b] and endpoints[a]['start_bounds'][1]<endpoints[b]['start_bounds'][0]:
                    key=(f,p['indication_id'],a,b)
                    transitions.append(dict(candidate_pair_id=p['candidate_pair_id'],family=f,indication_id=p['indication_id'],
                        from_phase=a,to_phase=b,from_nct=endpoints[a]['nct_id'],to_nct=endpoints[b]['nct_id'],
                        from_date=endpoints[a]['start'],to_date=endpoints[b]['start'],
                        evidence_grade='ordered strict registry anchors; programme identity/registration intent not independently adjudicated'))
            have=bool(es);coverage['product_only_or_better']+=bool(familyhits[f]);coverage['indication_link_or_better']+=have
            coverage['strict_phase_anchor']+=bool(strict);coverage['inclusive_positive_enrollment']+=bool(inclusive)
            eligibility[entry_window]+=1
            if strict:families_with_anchor.add(p['candidate_ingredient_disease_family'])
            for ph,e in endpoints.items():phasecounts[str(ph)]+=bool(e)
            prior_product_dates=[x['original_approval_date'] for x in products[p['vendor_product_id']]['regulatory_product_matches'] if x['application_type']!='ANDA']
            prior_product=min(prior_product_dates) if prior_product_dates else None
            prior_indication_claim=min(p['vendor_indication_approval_dates']) if p['vendor_indication_approval_dates'] else None
            rr=dict(**p,earliest_FDA_product_approval_candidate=prior_product,
                first_anchor_after_product_approval=bool(first and prior_product and prior_product<first['start_bounds'][0]),
                first_anchor_after_vendor_indication_approval=bool(first and prior_indication_claim and prior_indication_claim<first['start_bounds'][0]),
                registry_product_trial_count=familyhits[f],registry_unique_product_trial_count=familyunique[f],
                registry_indication_link_count=len(es),registry_strict_phase_anchor_count=len(strict),
                registry_inclusive_positive_enrollment_count=len(inclusive),observed_entry_window=entry_window,
                first_strict_observed_trial=({k:first[k] for k in ['nct_id','start','phases','source_file','source_pointer']} if first else None),
                earliest_phase_anchors={str(ph):{k:e[k] for k in ['nct_id','start','source_file','source_pointer']} for ph,e in endpoints.items() if e},
                remaining_gates=['canonical molecule and exact development-indication scope','first-ever entry versus reformulation/repurposing','FDA registration intent','indication-specific approval or programme-level failure; unresolved retained'])
            # Reproducible stratified audit packet, not a convenience approval sample.
            stratum=('strict_anchor' if strict else 'indication_links' if es else 'product_only' if familyhits[f] else 'no_registry_match')
            qa.append((hashlib.sha256(p['candidate_pair_id'].encode()).hexdigest(),stratum,rr,es))
            yield rr
    writelines(out/'full_inventory_history_master.jsonl.gz',full_rows())
    unique_trans={}
    for t in transitions:
        k=(t['family'],t['indication_id'],t['from_phase'],t['to_phase'])
        if k not in unique_trans:unique_trans[k]=dict(t,candidate_pair_ids=[])
        unique_trans[k]['candidate_pair_ids'].append(t['candidate_pair_id'])
    writelines(out/'phase_advancement_candidates.jsonl.gz',unique_trans.values())
    sample=[]
    for st in ['strict_anchor','indication_links','product_only','no_registry_match']:
        for _,_,r,es in sorted([x for x in qa if x[1]==st])[:10]:
            sample.append(dict(stratum=st,record=r,evidence=sorted(es,key=lambda e:(not e['strict_phase_anchor_candidate'],e['start_bounds'][0] or '9999'))[:12]))
    dump(out/'linkage_validation_sample_40.json',sample)
    summary=dict(complete_registry_acquisition=limit is None,registry_counts=dict(cnt),registry_statuses=dict(statuses),
        inventory_candidates=len(pairs),source_rows=sum(len(p['source_rows']) for p in pairs),coverage=dict(coverage),
        observed_date_windows=dict(eligibility),phase_anchor_candidate_counts=dict(phasecounts),
        ingredient_disease_families_with_anchor=len(families_with_anchor),ordered_advancement_candidates=len(unique_trans),
        programme_failures_auto_inferred=0,indication_approvals_auto_inferred=0,validated_full_cohort_pos=None,
        limitation='All counts above are candidate linkage/coverage, not a clinically adjudicated PoS denominator. Exact alias and disease linkage can still conflate formulations, targets, baskets or prior marketed medicines. No-hit does not mean failed or preclinical.')
    if limit is None:assert len(seen)==acquisition['reported_total']
    assert len(pairs)==199342
    dump(out/'registry_linkage_summary.json',summary);print(json.dumps(summary,indent=2))

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--check-pages',type=int)
    main(a.parse_args().check_pages)
