"""Reconcile vendor evidence, scoped external corrections and working rarity.

No new network calls, no population-wide PoS calculation, no raw-row deletion.
"""
import collections,gzip,json,xml.etree.ElementTree as ET
from reconstruct_public_history_pilot import P,readlines,writelines,dump
from report_full_inventory import tiers,LABELS
from extract_vendor_development_events import classify

D=P/'data/vendor_event_extraction_2026-12-02';E=P/'data/evaluate_enrichment_2026-12-02'


def window(lo,hi):
    for label,a,b in [('2016-2020','2016-01-01','2020-12-31'),('2021-2025','2021-01-01','2025-12-31'),('2026_partial','2026-01-01','2026-11-16')]:
        if lo>=a and hi<=b:return label
    return 'other_or_boundary'


def main():
    master={r['candidate_pair_id']:r for r in readlines(E/'enriched_full_inventory.jsonl.gz')}
    masks={r['candidate_pair_id']:r['product_signal_enriched_mask'] for r in readlines(E/'candidate_funnel_membership.jsonl.gz')}
    outcomes=list(readlines(D/'phase_outcome_candidates.jsonl.gz'))
    activities=collections.defaultdict(list);events={}
    wanted={i for r in outcomes for i in r['source_event_ids']}
    for e in readlines(D/'dated_vendor_observations.jsonl.gz'):
        if e['event_id'] in wanted:events[e['event_id']]=e
        if e['before_outcome_cutoff'] and e['kind'] in ['phase_start_reported','phase_activity_reported','phase_results_or_completion']:
            activities[e['candidate_pair_id']].append(e)
    # An indication-scoped submission field can support PhaseIII progression
    # only alongside prior PhaseIII evidence; filing alone is not three successes.
    for o in list(outcomes):
        if o['kind']!='NDA_submission_date_field':continue
        es=[e for e in activities[o['candidate_pair_id']] if e['phases']==[3] and not e['combined_phase_label'] and e['date_upper']<o['date_lower']]
        if es:
            e=min(es,key=lambda e:e['date_lower']);events[e['event_id']]=e
            outcomes.append(dict(o,kind='phase3_to_submission_candidate',phase=3,source_event_ids=[e['event_id']]+o['source_event_ids'],status='vendor_supported_ordered_phase_evidence'))
    corrections={r['candidate_pair_id']:r for r in json.loads((D/'external_scope_corrections.json').read_text())}
    # Only the verified alcoholic-liver-disease pair gets the new cessation date.
    outcomes.append({'candidate_pair_id':'EV-63821-b1d7345505f4','kind':'reported_stop_candidate','phase':2,
        'date_lower':'2025-10-28','date_upper':'2025-10-28','source_event_ids':[],'external_source_ids':['adx_discontinuation'],
        'status':'independently_supported_stop','identity_hold':False,'later_activity_or_live_listing':False})
    approvals={o['candidate_pair_id']:o['date_lower'] for o in outcomes if o['kind']=='FDA_approval_date_field'}
    grouped=collections.defaultdict(list);held=[]
    for o in outcomes:
        cp=o['candidate_pair_id'];r=master[cp];reason=None
        if o['kind']=='NDA_submission_date_field':continue # submission stays in raw evidence
        if masks[cp][0] is not True:reason='outside_current_clinical_screen'
        elif o.get('identity_hold'):reason='known_identity_hold'
        elif corrections.get(cp,{}).get('action') in ['suppress_presumed_termination','hold_indication_scope'] and o['kind'] in ['presumed_termination_2y','reported_stop_candidate']:reason=corrections[cp]['action']
        elif o['kind']!='FDA_approval_date_field' and cp in approvals and o['date_lower']>=approvals[cp]:reason='post_approval_same_indication_lifecycle'
        elif o.get('later_activity_or_live_listing'):reason='later_activity_or_live_listing_conflict'
        if reason:held.append(dict(o,hold_reason=reason));continue
        grouped[cp,o['phase']].append(o)
    working=[]
    for (cp,phase),rows in grouped.items():
        succ=[o for o in rows if o['kind'] in ['FDA_approval_date_field','phase_progression_candidate','phase3_to_submission_candidate']]
        reported=[o for o in rows if o['kind']=='reported_stop_candidate']
        presumed=[o for o in rows if o['kind']=='presumed_termination_2y']
        if succ and (reported or presumed):
            held.extend(dict(o,hold_reason='same_phase_progression_stop_conflict') for o in rows);continue
        if succ:
            chosen=min(succ,key=lambda o:o['date_lower']);basis='vendor_supported_progression'
        elif reported:
            chosen=max(reported,key=lambda o:(o['status']=='independently_supported_stop',o['date_upper']));basis='reported_termination'
        elif presumed:chosen=presumed[0];basis='presumed_termination_2y'
        else:continue
        r=master[cp]
        working.append({'candidate_pair_id':cp,'vendor_product_id':r['vendor_product_id'],'names':r['names'],
            'indication':r['vendor_indication'],'phase':phase,'working_outcome':basis,'date_lower':chosen['date_lower'],
            'date_upper':chosen['date_upper'],'window':window(chosen['date_lower'],chosen['date_upper']),
            'chosen_evidence':chosen,'alternative_evidence_records':len(rows)-1,
            'molecule_family_size':r['identity_family_size'],'broad_indication':r['broad_indication'],
            'original_peer_mask':masks[cp],'canonical_programme_eligibility_complete':False,
            'regulatory_geography_verified':False,
            'warning':'Working evidence is not a probability-sampled or fully ascertained denominator.'})
    writelines(D/'working_programme_phase_evidence.jsonl.gz',working)
    writelines(D/'held_outcome_evidence.jsonl.gz',held)
    # Reuse negative vendor classifications only in an explicitly provisional
    # screen. Preserve broad labels and conflicts; no prevalence validation claim.
    cross=json.loads((P/'data/full_inventory_2026-12-01/disease_crosswalk.json').read_text())
    assoc={r['indication_label']:r for r in json.loads((E/'vendor_disease_associations.json').read_text())}
    root=ET.fromstring(gzip.open(P/'sources/full_inventory_2026-12-01/orphanet/epidemiology.xml.gz','rb').read())
    orphan_names={r.findtext('OrphaCode'):r.findtext('Name') for r in root.iter('Disorder')}
    rarity=[];raritymap={}
    for c in cross:
        a=assoc.get(c['vendor_label']);v=c['orphanet_reference_membership'];basis='prior_exact_Orphanet_reference' if v is True else 'unresolved'
        if v is not True and a and a['vendor_rare_flag']=='false' and not c['broad_or_unspecified']:
            v=False;basis='provisional_vendor_negative_screen'
        codes=[] if not a or a['orphanet_code']=='-' else a['orphanet_code'].replace('ORPHA:','').split(', ')
        item={'indication':c['vendor_label'],'candidate_records':c['candidate_pair_count'],'working_rare_reference_screen':v,
              'basis':basis,'vendor_flag':a['vendor_rare_flag'] if a else None,'linked_Orphanet_names':{code:orphan_names.get(code) for code in codes},
              'strict_US_prevalence_validation_added':False,'source_record':a['first_source_record'] if a else None,
              'original_reference_screen':c['orphanet_reference_membership']}
        rarity.append(item);raritymap[c['vendor_label']]=item
    dump(D/'working_rarity_crosswalk.json',rarity)
    clinical=collections.Counter();layers=[collections.Counter() for _ in LABELS]
    for cp,r in master.items():
        v=raritymap[r['vendor_indication']]['working_rare_reference_screen']
        if masks[cp][0] is True:clinical[str(v)]+=1
        # Keep previously enriched modality/route decisions. Only update the
        # rarity condition; downstream False overrides uncertain membership.
        mask=list(masks[cp])
        if v is False:
            for i in range(1,len(mask)):mask[i]=False
        for i,x in enumerate(mask):layers[i][str(x)]+=1
    by_window=collections.Counter();phase_counts=collections.Counter()
    for o in working:
        by_window[o['window'],o['working_outcome']]+=1
        phase_counts[o['window'],str(o['phase']),o['working_outcome']]+=1
    audit=json.loads((D/'fixed_extraction_audit.json').read_text())
    checks={
      'all_199342_raw_candidates_preserved':len(master)==199342,
      'source_event_references_resolve':all(i in events for o in outcomes for i in o['source_event_ids']),
      'unique_working_programme_phase_rows':len(working)==len({(r['candidate_pair_id'],r['phase']) for r in working}),
      'all_presumptions_elapsed_by_cutoff':all(o['date_upper']<='2026-11-16' for o in working if o['working_outcome']=='presumed_termination_2y'),
      'Pneuteger_inferred_failure_suppressed':not any(o['candidate_pair_id']=='EV-43975-17d79a8b67ec' and o['working_outcome']!='vendor_supported_progression' for o in working),
      'ADX_alcohol_dependence_scope_held':not any(o['candidate_pair_id']=='EV-63821-01c62d9cc830' for o in working),
      'future_half_year_data_not_actual_results':classify(audit[12]['text'])[0]=='forecast_or_mixed_clause',
      'bare_US_discontinuation_scope_held':classify(audit[18]['text'])[0]=='stop_scope_unspecified',
      'causal_due_to_not_forecast':classify(audit[35]['text'])[0]=='reported_programme_stop',
      'NDA_field_not_automatic_phase3_success':all(o['phase']=='regulatory_submission' for o in outcomes if o['kind']=='NDA_submission_date_field')}
    assert all(checks.values()),checks
    out={'working_programme_phase_rows':len(working),'distinct_candidate_pairs':len({o['candidate_pair_id'] for o in working}),
         'held_evidence_counts':dict(collections.Counter(o['hold_reason'] for o in held)),
         'working_counts_by_window':[dict(window=w,outcome=o,n=n) for (w,o),n in sorted(by_window.items())],
         'phase_evidence_counts':[dict(window=w,phase=p,outcome=o,n=n) for (w,p,o),n in sorted(phase_counts.items())],
         'clinical_screen_rarity_working_counts':dict(clinical),
         'working_funnel_screen':[dict(label=l,pass_count=x['True'],unknown=x['None'],fail=x['False']) for l,x in zip(LABELS,layers)],
         'new_broad_PoS':None,'interpretation':'Provisional source-supported evidence; extraction strongly favors recoverable statements and is not unbiased cohort ascertainment.',
         'next_bottleneck':'Historical progressions, programme identity/geography and sampling coverage; do not calculate a success ratio from asymmetric extraction.',
         'checks':checks}
    dump(D/'reconciliation_summary.json',out)
    print(json.dumps({k:v for k,v in out.items() if k not in ['phase_evidence_counts','working_funnel_screen']},indent=2))


if __name__=='__main__':main()
