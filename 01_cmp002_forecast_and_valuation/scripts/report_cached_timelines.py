"""Rerun nested evidence tables and diagnostic fractions, with coverage gates."""
import collections,gzip,json,hashlib
from reconstruct_public_history_pilot import P,readlines,writelines,dump
from report_full_inventory import LABELS
from recover_cached_programme_timelines import D,E,V,B,MODES,parenthesis_safe_clauses,classify

WINDOWS={'2016-2020':('2016-01-01','2020-12-31'),'2021-2025':('2021-01-01','2025-12-31'),
         '2016-2025':('2016-01-01','2025-12-31'),'2026_partial':('2026-01-01','2026-11-16')}

def table(rows):
    out=[]
    for phase in [1,2,3,'regulatory']:
        rr=[r for r in rows if r['phase']==phase];cc=collections.Counter(r['outcome'] for r in rr)
        s,f,a=cc['progression'],cc['reported_stop'],cc['presumed_stop']
        out.append({'phase':phase,'progressions':s,'reported_stops':f,'presumed_stops':a,
            'captured_resolved_records':s+f+a,
            'captured_resolved_fraction_including_presumed':s/(s+f+a) if s+f+a and phase!='regulatory' else None,
            'captured_resolved_fraction_reported_stops_only':s/(s+f) if s+f and phase!='regulatory' else None,
            'population_PoS':None,'warning':'Extraction-selected diagnostic fraction; successes/stops are not comprehensively ascertained. Regulatory nonapproval outcomes are not adequately captured.'})
    return out


def main():
    ts={r['working_programme_id']:r for r in readlines(D/'programme_timelines.jsonl.gz')}
    mapping={r['candidate_pair_id']:r['working_programme_id'] for r in readlines(D/'all_candidate_programme_mapping.jsonl.gz')}
    obs={r['observation_id']:r for r in readlines(D/'phase_observations.jsonl.gz')}
    combined={r['observation_id']:r for r in readlines(D/'combined_phase_observations.jsonl.gz')}
    prog=list(readlines(D/'ordered_progression_evidence.jsonl.gz'))
    outcomes=list(readlines(D/'working_phase_outcomes.jsonl.gz'))
    paths=list(readlines(D/'combined_stage_pathways.jsonl.gz'))
    original_masks={r['candidate_pair_id']:r['product_signal_enriched_mask'] for r in readlines(E/'candidate_funnel_membership.jsonl.gz')}
    core=[r for r in outcomes if r['mode']=='registry_proxy']
    corekeys={(r['working_programme_id'],r['phase']) for r in core}
    old=set()
    for r in readlines(V/'phase_outcome_candidates.jsonl.gz'):
        if r['kind']=='phase_progression_candidate':old.add((mapping[r['candidate_pair_id']],r['phase']))
    for r in readlines(B/'phase_advancement_candidates.jsonl.gz'):
        for cp in r['candidate_pair_ids']:old.add((mapping[cp],r['from_phase']))
    new={(r['working_programme_id'],r['phase']) for r in core if r['outcome']=='progression' and r['phase'] in [1,2]}
    comparison={'old_vendor_and_registry_candidate_union':len(old),'new_joined_core_working_advances':len(new),
        'newly_recovered_keys':len(new-old),'prior_keys_not_retained_in_core':len(old-new),
        'warning':'Old rows were candidates under different scope rules. Removals include timing/identity holds, deduplication and missing current support, not proven false clinical events.',
        'new_keys':[{'working_programme_id':k,'phase':p,'names':ts[k]['names'],'indications':ts[k]['indications']} for k,p in sorted(new-old)],
        'not_retained_keys':[{'working_programme_id':k,'phase':p,'names':ts[k]['names'],'indications':ts[k]['indications']} for k,p in sorted(old-new)]}
    dump(D/'advancement_before_after.json',comparison)
    funnel=[];results=[];branches=[]
    for i,label in enumerate(LABELS):
        kk={k for k,r in ts.items() if r['peer_mask'][i] is True};rr=[r for r in core if r['working_programme_id'] in kk]
        unknown={(k,o['phase']) for k in kk for oid in ts[k]['pre_approval_observation_ids'] for o in [obs[oid]] if (k,o['phase']) not in corekeys}
        funnel.append({'layer':i,'label':label,'working_family_indication_screen':len(kk),
            'source_vendor_candidates':sum(m[i] is True for m in original_masks.values()),
            'source_candidates_including_related_family_members':sum(len(ts[k]['candidate_pair_ids']) for k in kk),
            'with_single_or_combined_phase_evidence':sum(bool(ts[k]['observation_ids'] or ts[k]['combined_phase_observation_ids']) for k in kk),
            'identity_or_scope_holds':sum(ts[k]['identity_hold'] or ts[k]['scope_hold'] for k in kk),
            'clinical_advances_all_dates':sum(r['phase'] in [1,2,3] and r['outcome']=='progression' for r in rr),
            'reported_clinical_stops_all_dates':sum(r['phase'] in [1,2,3] and r['outcome']=='reported_stop' for r in rr),
            'presumed_clinical_stops_all_dates':sum(r['phase'] in [1,2,3] and r['outcome']=='presumed_stop' for r in rr),
            'regulatory_approval_observations_all_dates':sum(r['phase']=='regulatory' and r['outcome']=='progression' for r in rr),
            'phase_evidence_without_resolved_outcome':len(unknown),
            'combined_I_II_to_III_pathways':sum(r['working_programme_id'] in kk for r in paths),
            'combined_pathways_also_with_standard_II_III':sum(r['working_programme_id'] in kk and (r['working_programme_id'],2) in new for r in paths),
            'composite_PoS':None,'count_warning':'Working family/indication screen; not final molecule-indication eligibility or population sample.',
            'examples':[{'names':ts[k]['names'],'indications':ts[k]['indications']} for k in sorted(kk,key=lambda k:hashlib.sha256(k.encode()).hexdigest())[:4]]})
        for mode in MODES:
            for w,(lo,hi) in WINDOWS.items():
                rr=[r for r in outcomes if r['mode']==mode and r['working_programme_id'] in kk and r['date_lower']>=lo and r['date_upper']<=hi]
                results.append({'layer':i,'label':label,'mode':mode,'window':w,'phase_counts':table(rr),'composite_PoS':None})
    for label,pred in [('All CNS',lambda r:r['all_cns']),('Alzheimer',lambda r:r['alzheimer']),('CNS excluding Alzheimer',lambda r:r['all_cns'] and not r['alzheimer'])]:
        keys={k for k,r in ts.items() if r['clinical_screen'] and pred(r)}
        rr=[r for r in core if r['working_programme_id'] in keys and r['date_lower']>='2016-01-01' and r['date_upper']<='2025-12-31']
        branches.append({'label':label,'working_screen':len(keys),'phase_counts':table(rr),'composite_PoS':None,
            'interpretation':'Coverage diagnostic only; cannot attribute CNS success-rate differences to Alzheimer disease.'})
    # Exclude shared product families as an identity sensitivity, not a second estimate.
    singles=[r for r in core if not r['multi_product_family'] and r['date_lower']>='2016-01-01' and r['date_upper']<='2025-12-31']
    dump(D/'nested_funnel_results.json',{'funnel_coverage':funnel,'phase_tables':results,'CNS_branches':branches,
        'single_vendor_product_family_sensitivity_2016_2025':table(singles),'calibrated_PoS_available':False,
        'why_not':'Resolved-event capture remains highly asymmetric, global/FDA intent unresolved, and regulatory failure collection incomplete. Do not multiply diagnostic phase ratios.'})
    closest=[]
    for k,r in ts.items():
        if r['peer_mask'][5] is not True:continue
        closest.append({'working_programme_id':k,'names':r['names'],'indications':r['indications'],
            'single_phase_observations':[obs[x] for x in r['observation_ids']],
            'combined_phase_observations':[combined[x] for x in r['combined_phase_observation_ids']],
            'working_phase_outcomes':[x for x in core if x['working_programme_id']==k],
            'combined_pathways':[x for x in paths if x['working_programme_id']==k],
            'peer_mask':r['peer_mask'],'identity_hold':r['identity_hold'],'scope_hold':r['scope_hold']})
    dump(D/'ASO_peer_timelines.json',closest)
    audit=json.loads((D/'fixed_timeline_audit_24.json').read_text())['records']
    comments={r['comment_id']:r for r in readlines(E/'comment_leads.jsonl.gz')}
    auditrefs=[]
    for i,r in enumerate(audit,1):
        for key in ['lower','higher']:
            x=r.get(key,{})
            if x.get('source_comment_id'):
                c=comments[x['source_comment_id']]
                auditrefs.append({'sample':i,'evidence':key,'source_comment_id':x['source_comment_id'],
                    'pass':x['text'] in c['text'] and x['source_csv_record']==c['first_source_record']})
    repairs=json.loads((D/'fixed_clause_repair_audit.json').read_text())
    for i,x in enumerate(repairs,1):
        c=comments[x['source_comment_id']]
        auditrefs.append({'sample':'clause-repair-'+str(i),'source_comment_id':x['source_comment_id'],
            'pass':x['text'] in c['text'] and x['source_csv_record']==c['first_source_record']})
    checks={
        'all_199342_source_candidates_mapped':len(mapping)==199342 and sum(len(r['candidate_pair_ids']) for r in ts.values())==199342,
        'every_mapping_resolves':all(k in ts for k in mapping.values()),
        'one_outcome_per_mode_programme_phase':len(outcomes)==len({(r['mode'],r['working_programme_id'],str(r['phase'])) for r in outcomes}),
        'ordered_observations_resolve':all(r['lower_observation_id'] in obs and r['higher_observation_id'] in obs for r in prog),
        'ordered_dates_and_distinct_trial_ids':all(obs[r['lower_observation_id']]['date_upper']<obs[r['higher_observation_id']]['date_lower'] and r['distinct_trials'] for r in prog),
        'no_extension_as_exact_new_phase_start':all(not obs[r['higher_observation_id']]['extension_or_rollover'] for r in prog if r['evidence_grade']!='interval_timing'),
        'no_combined_internal_transition_invented':all(not r['counts_as_separate_I_to_II_success'] for r in paths),
        'all_dated_outcomes_within_cutoff':all(r['date_upper']<='2026-11-16' for r in outcomes),
        'all_24_cases_reviewed':len(audit)==len(json.loads((D/'timeline_audit_reviews.json').read_text())['reviews'])==24,
        'sample_vendor_excerpts_match_original':all(r['pass'] for r in auditrefs),
        'topical_formulation_registry_contamination_removed':not any(r['working_programme_id'] in {x['working_programme_id'] for x in json.loads((D/'audit_rule_corrections.json').read_text())['exclude_registry_for_programmes']} and r['registry_proxy'] for r in obs.values()),
        'RG6496_trial_stop_not_programme_failure':not any(r['working_programme_id'].startswith('VENDOR-1358908|') and r['outcome']!='progression' for r in outcomes),
        'tofersen_predecessor_not_inherited':not any(r['working_programme_id'].startswith('VENDOR-40790|') and (r.get('nct_id')=='NCT01041222' or r['source_kind'].startswith('vendor')) for r in obs.values()),
        'parenthetical_semicolon_preserves_phase_and_action':classify(parenthesis_safe_clauses('PIII (ABC; n=170) ongoing; data due 2027')[0])[0]=='phase_activity_reported',
        'following_forecast_not_promoted':classify(parenthesis_safe_clauses('PIII (ABC; n=170) ongoing; data due 2027')[1])[0]=='forecast_or_mixed_clause',
        'nested_screen_preserved':all(not r['peer_mask'][i] is True or r['peer_mask'][i-1] is True for r in ts.values() for i in range(1,9)),
        'no_calibrated_composite_published':all(r['composite_PoS'] is None for r in results)}
    assert all(checks.values()),checks
    dump(D/'verification.json',{'checks':checks,'passed':True,'vendor_sample_source_checks':auditrefs,
        'source_validation_note':'Existing cached primary trials and vendor originals; same-researcher diagnostic audit, not independent accuracy validation.'})
    print(json.dumps({'comparison':{k:v for k,v in comparison.items() if not isinstance(v,list)},
        'funnel_coverage':funnel,'checks_passed':len(checks)},indent=2))

if __name__=='__main__':main()
