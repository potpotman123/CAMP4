"""Preserve all scoped histories, sources, uncertain clocks and restart decisions.

This is an evidence release, not a stop-selected PoS denominator. No automatic
programme failures or phase transitions are created from registry trial status.
"""
import collections, gzip, hashlib, json, re
from consolidate_467_histories import P,D,S,PREV,CUTOFF
from reconstruct_public_history_pilot import dump,readlines,writelines,norm,aliases

def source_ref(r):
    return dict(nct_id=r['nct_id'],url='https://clinicaltrials.gov/study/'+r['nct_id'],
        source=r['source'],version_posted=r['last_update_posted'])

def main():
    histories=json.loads((D/'registry_history_candidates.json').read_text())
    manual=json.loads((D/'manual_scoped_records.json').read_text())
    notes=json.loads((D/'human_history_review_notes.json').read_text())['notes_by_review_index']
    restarts={r['review_index']:r for r in json.loads((D/'restart_adjudications.json').read_text())}
    continuing={r['review_index']:r for r in json.loads((D/'continuation_adjudications.json').read_text())}
    primary=json.loads((D/'primary_disclosure_adjudications.json').read_text())
    primary_by_history=collections.defaultdict(list)
    for r in primary:
        if r['history_review_index']:primary_by_history[r['history_review_index']].append(r['id'])
    vendor_index=collections.defaultdict(set)
    for p in readlines(P/'data/evaluate_cleaning_2026-12-01/vendor_products.jsonl.gz'):
        for a in aliases(p):vendor_index[a['key']].add(p['vendor_product_id'])
    cards=[];events=[];rowmap=[];vendor_links=collections.defaultdict(set)
    parents={45,110,117,199,247,279,297,304,319,329,341,372,374}
    forced_baskets={3,4,21,39,50,69,71,79,109,126,136,137,142,143,144,145,146,147,155,162,174,181,196,197,200,201,217,218,233,246,248,255,284,287,291,295,296,311,314,318,338,344,355,362,366,370}
    non_originator={7,56,65,77,93,114,115,132,133,168,188,189,190,194,240,241,262,269}
    # The selected first-patient clock is deliberately NOT replaced by an early
    # enrollment date. These exact mappings only reconnect prior reviewed scope.
    legacy_map={1:'abo101',33:'avrrd02',55:'biib078',164:'hmi102',165:'hmi103',234:'nomacopan',282:'bmn701',305:'sbc103',366:'wve004'}
    legacy={r['cluster']:r for r in json.loads((P/'data/evaluate_primary_followup/observations.json').read_text())}
    for h in histories:
        i=h['review_index']; flags=h['scope_qualifiers'];flagtext=' '.join(flags)
        if h['focal_name'].startswith('UNRESOLVED') or h['therapeutic_scope']=='UNRESOLVED':scope='identity_or_therapeutic_intent_unresolved'
        elif i in parents:scope='overlapping_parent_not_additive'
        elif i in non_originator or re.search('biosimilar|generic_|device_|diagnostic_|product_variant',flagtext):scope='formulation_combination_or_nonoriginator_scope'
        elif i in forced_baskets or 'basket' in flagtext or ' and ' in h['therapeutic_scope']:scope='mixed_scope_or_basket_allocation_required'
        else:scope='single_named_indication_history'
        trials=h['all_trial_evidence']
        candidates=h['inclusive_entry_candidates']
        first=candidates[0] if candidates else None
        strict=h['entry_candidates'][0] if h['entry_candidates'] else None
        barriers=[]
        if scope!='single_named_indication_history':barriers.append(scope)
        if i in {123,124}:barriers.append('FCR001_FCRx_identity_continuity_hold_no_double_count')
        if not first:barriers.append('no_supported_dated_positive_enrollment_candidate')
        else:
            if first['start'].get('type')!='ACTUAL':barriers.append('historical_start_not_explicitly_actual')
            if re.search('extension|long.term|safety extension',first['title'],re.I):barriers.append('extension_cannot_establish_original_entry')
            if first.get('healthy_volunteers_allowed') or re.search('healthy (participants|subjects|volunteers)',first['title'],re.I):barriers.append('healthy_or_mixed_cohort_not_disease_specific_dosing')
            if len(first['phases'])!=1:barriers.append('combined_or_missing_phase_not_split')
            if any(p in first['phases'] for p in ['PHASE3','PHASE4']):barriers.append('late_phase_first_located_not_original_entry')
        # Qualifiers constrain linkage even if the registry's conditions field
        # happens to match. In particular, no first-dose assertion is inferred.
        barriers.append('earliest_located_study_not_verified_first_programme_dose')
        if any(t['source_version_pre_cutoff'] is False for t in trials):barriers.append('post_cutoff_versions_retained_but_not_used')
        own=[t for t in trials if t['original_stop_record']]
        no_exposure=bool(not candidates and own and all(t['enrollment'].get('count')==0 or t['explicit_nonexposure_pattern'] for t in own))
        review=notes.get(str(i),'Original stop scope and earliest candidate summary reviewed; exact original clinical-entry date and final current disposition remain unverified. No automatic clinical failure or transition.')
        restart=restarts.get(i)
        card={k:h[k] for k in ['history_id','review_index','focal_name','retrieval_aliases','therapeutic_scope','scope_qualifiers','stop_nct_ids','stop_record_count','human_mapping_provenance','source_stop_evidence']}
        card.update(scope_disposition=scope,review_note=review,primary_disclosure_ids=primary_by_history[i],
            current_disposition=(restart or {}).get('current_disposition') or 'historical_stop_current_programme_disposition_unresolved',
            restart_review=restart,existing_study_continuation_review=continuing.get(i),
            no_exposure_in_located_scoped_evidence=no_exposure,
            no_exposure_is_exhaustive_absence_claim=False,
            entry_evidence_grade='dated_positive_enrollment_candidate' if first else 'no_dated_positive_enrollment_candidate',
            earliest_located_study_start=({**source_ref(first),'date_interval':first['start_bounds'],'start_type':first['start'].get('type'),
                'enrollment':first['enrollment'],'phase_labels':first['phases'],'date_meaning':'registry study start / first enrollment; NOT first dosing',
                'clinical_first_entry_accepted':False} if first else None),
            strict_actual_start_candidate=({**source_ref(strict),'date_interval':strict['start_bounds']} if strict else None),
            dated_positive_enrollment_candidate_count=len(candidates),
            registry_trial_count=len(trials),
            inherited_selected_panel_record=None,
            readiness_barriers=barriers,phase_transition_ready=False,pos_denominator_ready=False)
        if i in legacy_map:
            r=legacy[legacy_map[i]]
            card['inherited_selected_panel_record']={'cluster':r['cluster'],'source_file':'data/evaluate_primary_followup/observations.json',
                'entry_interval':r['entry_interval'],'status':r['status'],'approval':r['approval'],
                'decision':'Retain prior adjudication; study enrollment date does not overwrite exposure clock. WVE004 basket is not split into new FTD observation.'}
            card['current_disposition']=r['status']+'_in_inherited_selected_panel'
        for t in candidates:
            events.append(dict(history_id=h['history_id'],event_type='dated_study_enrollment_candidate',
                date_interval=t['start_bounds'],phase_labels=t['phases'],registry_status=t['status'],
                source=source_ref(t),first_programme_dose_inferred=False,phase_transition_inferred=False))
        for s in h['source_stop_evidence']:
            events.append(dict(history_id=h['history_id'],event_type='sponsor_submitted_historical_stop_statement',
                decision_date=None,known_by=s['known_by'],verbatim_public_registry_statement=s['why_stopped'],source=s['source'],nct_id=s['nct_id'],
                terminal_failure_inferred=False))
        if restart:
            events.append(dict(history_id=h['history_id'],event_type='reviewed_restart_or_continuation_alert',decision=restart,
                trial_sources=[source_ref(t) for t in h['later_start_candidates']],phase_transition_inferred=False))
        if i in continuing:
            events.append(dict(history_id=h['history_id'],event_type='existing_study_continuation_conflict_review',
                decision=continuing[i],phase_transition_inferred=False,commercial_restart_inferred=False))
        for row in [r for r in manual if r['nct_id'] in h['stop_nct_ids']]:
            rowmap.append(dict(review_row=row['review_row'],nct_id=row['nct_id'],history_id=h['history_id']))
        # Match the manually identified focal molecule, not every comparator or
        # background drug in the original trial. Product variants stay unmerged.
        focal_aliases=h['retrieval_aliases']+(['AXS-14'] if i in {112,113} else [])
        card['vendor_product_discovery_candidates']=sorted({pid for a in focal_aliases for pid in vendor_index.get(norm(a),set())})
        for pid in card['vendor_product_discovery_candidates']:vendor_links[pid].add(h['history_id'])
        if i==66:card['current_disposition']='RCC_development_stopped_company_confirmed_other_indications_separate'
        cards.append(card)
    dump(D/'programme_history_cards.json',cards)
    writelines(D/'history_event_ledger.jsonl.gz',events)
    dump(D/'trial_to_history_map.json',sorted(rowmap,key=lambda r:r['review_row']))
    # Overlay keeps the entire prior denominator, not only history-positive rows.
    full=[];rows=0;linked=0;status_changes=0;accepted_updates=[]
    accepted={
      'EV-69525-41311130a246':dict(product_id='69525',indication='Fibromyalgia',new_status='active',history_index=112,
        basis='Primary issuer identifies AXS14 as esreboxetine and confirms FORWARD dosing; vendor69525 contains AXS14 and esreboxetine succinate. No outcome transfer to neuralgia/depression.'),
      'EV-5338-9a2e94255c46':dict(product_id='5338',indication='Ankylosing spondylitis',new_status='active_registry_supported',history_index=127,
        basis='Vendor5338 Jyseleca generic filgotinib; NCT05785611 includes radiographic axSpA/AS arm and actual enrollment after prior stop. Activity does not mean approval.')}
    prior_file=PREV/'adjudicated_full_inventory_queue.jsonl.gz'
    for p in readlines(prior_file):
        ids=sorted(vendor_links.get(p['vendor_product_id'],[]));linked+=bool(ids);rows+=len(p['source_rows'])
        status=p['adjudicated_current_status'];accepted_id=None
        if p['candidate_pair_id'] in accepted:
            x=accepted[p['candidate_pair_id']];assert p['vendor_product_id']==x['product_id'] and p['vendor_indication']==x['indication']
            accepted_id=cards[x['history_index']-1]['history_id'];assert accepted_id in ids
            accepted_updates.append(dict(candidate_pair_id=p['candidate_pair_id'],old_status=status,**x,history_id=accepted_id))
            status_changes+=status!=x['new_status'];status=x['new_status']
        full.append({'candidate_pair_id':p['candidate_pair_id'],'vendor_product_id':p['vendor_product_id'],
            'vendor_indication':p['vendor_indication'],'source_rows':p['source_rows'],
            'candidate_history_ids':ids,'link_scope':'product-level discovery; indication acceptance not inferred',
            'accepted_scoped_history_id':accepted_id,'adjudicated_current_status':status,
            'entry_view_ready':p['entry_view_ready'],'phase_view_ready':p['phase_view_ready'],
            'parent_release':'data/stop_queue_review_2026-12-01/adjudicated_full_inventory_queue.jsonl.gz'})
    writelines(D/'full_inventory_history_overlay.jsonl.gz',full)
    dump(D/'accepted_inventory_updates.json',accepted_updates)
    summary={'input_stop_records':len(manual),'history_containers':len(cards),'focal_names':len({h['focal_name'] for h in cards}),
        'same_scope_repeat_records_consolidated':len(manual)-len(cards),
        'scope_dispositions':dict(collections.Counter(h['scope_disposition'] for h in cards)),
        'with_strict_actual_start_candidates':sum(bool(h['strict_actual_start_candidate']) for h in cards),
        'with_inclusive_dated_enrollment_candidates':sum(bool(h['earliest_located_study_start']) for h in cards),
        'no_exposure_in_located_scoped_evidence':sum(h['no_exposure_in_located_scoped_evidence'] for h in cards),
        'no_exposure_rule':'Zero/explicit no-dose in own records and no positive-enrollment candidate recovered; NOT proof of never exposed globally.',
        'reviewed_restart_alert_groups':sum(bool(h['later_start_candidates']) for h in histories),
        'additional_restart_controls':2,'manual_restart_decisions':len(restarts),
        'existing_study_continuation_groups_reviewed':len(continuing),
        'current_disposition_counts':dict(collections.Counter(h['current_disposition'] for h in cards)),
        'selected_panel_matching_scope_records':len(legacy_map),'wrong_scope_selected_overlap':'voxelotor IPF stop rejected for SCD outcome',
        'full_inventory_pairs':len(full),'full_inventory_source_rows':rows,'product_candidate_linked_pairs':linked,
        'full_inventory_outcome_changes':status_changes,'new_representative_pos_samples':0,
        'reason':'Stop-enriched discovery does not define a representative denominator. Observed study starts are not universally first-dose or phase-entry dates.',
        'cutoff':CUTOFF,'all_trial_pagination_complete':json.loads((D/'registry_acquisition_summary.json').read_text())['all_batches_complete']}
    dump(D/'consolidation_summary.json',summary)
    # Safety and conservation checks exercise the error modes encountered here.
    checks=[]
    def check(name,x):assert x,name;checks.append(name)
    check('all 467 input records mapped exactly once',len(rowmap)==467 and len({r['nct_id'] for r in rowmap})==467)
    check('375 history containers, not independent sample assertion',len(cards)==375)
    check('all later alerts manually adjudicated',all(h['review_index'] in restarts for h in histories if h['later_start_candidates']))
    check('all 199342 candidate pairs and350769originalrows preserved',len(full)==199342 and rows==350769)
    check('two manually scoped status updates only',status_changes==2 and len(accepted_updates)==2)
    check('no automatic PoS-ready promotions',not any(c['pos_denominator_ready'] or c['phase_transition_ready'] for c in cards))
    check('no type3 Gaucher exposure inherited from type1',cards[33]['earliest_located_study_start'] is None)
    check('SHP648 actual enrollment does not override explicit no dosing',cards[308]['earliest_located_study_start'] is None)
    check('JCAR015 cancelled trial not mistaken for never enrolled molecule',cards[186]['earliest_located_study_start'] is not None)
    check('VYHTT01 undosed programme retained not clinical failure sample',cards[364]['earliest_located_study_start'] is None)
    check('ABO101 prior same-molecule restart preserved',cards[0]['current_disposition']=='active_in_inherited_selected_panel')
    check('WVE004 basket not split into phantom samples',cards[365]['scope_disposition']=='mixed_scope_or_basket_allocation_required')
    check('all used versions within frozen cutoff',all(e['source']['version_posted']<=CUTOFF for e in events if e['event_type']=='dated_study_enrollment_candidate'))
    check('all registry pages completely retrieved',summary['all_trial_pagination_complete'])
    files=[D/'manual_scoped_records.json',D/'registry_history_candidates.json',D/'human_history_review_notes.json',D/'restart_adjudications.json',prior_file]
    dump(D/'verification.json',dict(passed=True,checks=checks,input_sha256={str(p.relative_to(P)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}))
    print(json.dumps(summary,indent=2))

if __name__=='__main__':main()
