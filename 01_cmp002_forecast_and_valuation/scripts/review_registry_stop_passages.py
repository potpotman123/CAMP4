"""Review every programme-stop passage found in the partial registry cache.

Documents historical sponsor decisions, not irreversible molecule failures or exact stop dates.
Multiple trials reporting the same decision are grouped and cannot inflate a PoS denominator.
"""
import collections,json,re
from reconstruct_public_history_pilot import OUT,CUTOFF,readlines,dump

rr={r['nct_id']:r for r in readlines(OUT/'registry_selected.jsonl.gz')}
queue=json.loads((OUT/'programme_stop_passage_queue.json').read_text())
decisions={
 'NCT01025713':('GS-9411','cystic_fibrosis','documented_programme_stop','Code collision with P-1037 requires identity resolution; retain named GS-9411 decision.'),
 'NCT01117987':('imatinib','PAH','documented_programme_stop','Novartis PAH development stopped; oncology approval is a different indication. Sponsor exit does not rule out later development.'),
 'NCT01392495':('imatinib','PAH','documented_programme_stop','Second extension reports same PAH decision, not another failure.'),
 'NCT01435772':('reveglucosidase_alfa_BMN701','Pompe','documented_programme_stop','Overall BioMarin programme ended for portfolio priorities; extension is not another programme.'),
 'NCT01668654':('retigabine','paediatric_epilepsy','clinical_hold_not_permanent_stop','Clinical hold and subject discontinuation do not establish permanent molecule-level failure.'),
 'NCT01910649':('drisapersen','DMD_exon51','documented_programme_stop','Named drisapersen development stopped after nonapproval. Do not apply this outcome to all ASOs from other sponsors.'),
 'NCT02107859':('ataluren','cystic_fibrosis','documented_programme_stop','CF programme stopped; cannot transfer this failure to DMD or vice versa.'),
 'NCT02618512':('SBC103','MPS_IIIB','documented_programme_stop','Explicit sponsor programme termination; assess actual exposure independently.'),
 'NCT02759562':('andecaliximab','cystic_fibrosis','documented_programme_stop','Indication-specific stop explicit; duplicated vendor IDs are not two decisions.'),
 'NCT02958202':('BMN044','DMD_exon44','documented_programme_stop','BMN044 extension stopped in BioMarin exon-skipping exit. Distinct molecule from drisapersen.'),
 'NCT03077698':('trial_experimental_product_unresolved','endometrial_cancer','trial_strategy_only','Statement terminates study, not whole programme; generic megestrol matches must not inherit failure.'),
 'NCT03315182':('ABO101','MPS_IIIB','documented_programme_stop','Explicit ABO101 development stop for business/supply reasons. Exact intervention-name index missed the molecule.'),
 'NCT03381729':('onasemnogene_abeparvovec','SMA_intrathecal','trial_strategy_only','Study stopped within broader IT programme; not a statement that all IT development ceased, nor failure of IV Zolgensma.'),
 'NCT03403205':('ALXN1840','Wilson','documented_programme_stop','Sponsor programme exit; later ownership/restart must be checked before current-state assignment.'),
 'NCT03532542':('casimersen_and_golodirsen','DMD','commercial_access_transition','Trials ended with access to commercially available products; not programme failure.'),
 'NCT03643562':('adrabetadex','Niemann_Pick_C','documented_programme_stop','Historical sponsor stop is explicit. Preserve restart/transfer review; not an irreversible current failure classification.'),
 'NCT03767270':('MRT5201','OTC_deficiency','documented_programme_stop','Programme stopped, but a registered/withdrawn study may have no human exposure; not automatically a Phase I denominator.'),
 'NCT03917719':('edasalonexent','DMD','documented_programme_stop','Programme activities stopped after pivotal miss; extension and pivotal are one programme decision.'),
 'NCT03952156':('HMI102','PKU','documented_programme_stop','Sponsor explicitly stopped named programme; separate from HMI103 successor molecule.'),
 'NCT04145037':('AVRRD02','Gaucher_type1','documented_programme_stop','Sponsor halted development; non-safety business decision remains a development stop.'),
 'NCT04288856':('BIIB078','C9orf72_ALS','documented_programme_stop','Same decision as 2022-03-28 primary release, not another failure.'),
 'NCT04394286':('TAK748_SHP648','haemophilia_B','documented_programme_stop','Source explicitly says no subjects dosed; distinguish pre-dose abandonment from clinical failure.'),
 'NCT04541628':('SIG001','haemophilia_A','documented_programme_stop','Named programme stopped; shared vendor IDs remain unmerged.'),
 'NCT04885114':('VYHTT01','Huntington','documented_programme_stop','First generation molecule discontinued; distinct successor does not rescue it. Actual clinical exposure requires separate evidence.'),
 'NCT04931862':('WVE004','C9orf72_ALS_and_FTD','documented_programme_stop','Whole named programme stopped; do not invent indication-specific enrollment dates or two independent molecular outcomes.'),
 'NCT05047523':('ALXN1840','Wilson','documented_programme_stop','Paediatric trial reports same sponsor exit; no duplicate broad disease programme outcome.'),
 'NCT05193604':('TQB2858','pancreatic_cancer','trial_strategy_only','Pipeline-adjustment reason does not explicitly establish whole indication-programme cessation.'),
 'NCT05222178':('HMI103','PKU','documented_programme_stop','Distinct molecule from HMI102; sponsor stop stated.'),
 'NCT05238324':('HMI203','MPS_II','documented_programme_stop','Named programme stop; exact intervention name index missed formulation/description identity.'),
 'NCT05394064':('SBT101','adrenomyeloneuropathy','documented_programme_stop','Named programme stopped for business reasons; identity linkage to inventory remains to verify.'),
 'NCT05565092':('ALXN1820_tarperprumig','sickle_cell','documented_programme_stop','Programme termination explicit; do not fabricate stop date from last registry update.'),
 'NCT05683860':('WVE004','C9orf72_ALS_and_FTD','documented_programme_stop','Extension repeats the same molecule decision; not another outcome.'),
 'NCT05714553':('NUC3373','solid_tumours','trial_strategy_only','Refining development strategy and stopping one trial is not explicit whole-programme termination. Other medicines in trial must not inherit it.'),
 'NCT05815004':('AVRRD02','Gaucher_type3','documented_programme_stop','Named trial development halted; do not assign outcome to comparator enzyme replacement therapies.'),
 'NCT05856266':('efmoroctocog_and_eftrenonacog','haemophilia','postmarketing_trial_only','Sponsor stopped a Phase IV study, not approved products.'),
 'NCT06079736':('PGNEDO51','DMD_exon51','documented_programme_stop','Sponsor terminated named development programme.'),
 'NCT06308718':('FBX101','Krabbe','documented_programme_stop','Named programme stop explicit; long-term follow-up study does not identify phase of programme at decision.'),
 'NCT06664853':('EryDex_eDSP','ataxia_telangiectasia','documented_programme_stop','EryDex programme stopped; not failure of every dexamethasone formulation.'),
 'NCT06833931':('PGNEDO51','DMD_exon51','documented_programme_stop','Same global programme stop as other PGNEDO51 trial; count once.')
}
assert {r['nct_id'] for r in queue}==set(decisions), 'Queue changed; review new passages explicitly.'
reviews=[];groups=collections.defaultdict(list)
for row in queue:
    nct=row['nct_id'];molecule,scope,decision,reason=decisions[nct]
    r=rr[nct];p=r['protocol'];st=p.get('statusModule',{});de=p.get('designModule',{})
    no_enrollment=(de.get('enrollmentInfo',{}).get('type')=='ACTUAL' and de['enrollmentInfo'].get('count')==0) or st.get('overallStatus')=='WITHDRAWN'
    no_dosing=bool(re.search(r'no (subjects|patients|participants) (have been |were )?dosed',row['why_stopped'],re.I))
    x={**row,'named_molecule':molecule,'scope':scope,'review_decision':decision,'review_reason':reason,
       'programme_event_group':molecule+'|'+scope,'current_trial_phase_labels':de.get('phases',[]),
       'current_trial_status':st.get('overallStatus'),'enrollment':de.get('enrollmentInfo'),
       'start':st.get('startDateStruct'),'zero_enrollment_or_withdrawn_flag':no_enrollment,
       'explicit_no_dosing_statement':no_dosing,
       'exposure_note':'Enrollment and dosing differ; applies only to this trial, not necessarily every trial of the molecule.',
       'statement_available_by_cutoff':r['selection']=='latest_cached_update_by_cutoff',
       'exact_termination_date':None,'termination_documented_no_later_than':r['last_update'],
       'event_date_note':'Last posting is an evidence upper bound, not exact operational stop date.',
       'current_molecule_status':'not_reclassified; check transfer/restart/current evidence',
       'phase_transition_ready':False}
    reviews.append(x)
    if decision=='documented_programme_stop':groups[x['programme_event_group']].append(x)
group_rows=[]
for key,rs in sorted(groups.items()):
    group_rows.append({'programme_event_group':key,'named_molecule':rs[0]['named_molecule'],'scope':rs[0]['scope'],
        'supporting_trials':[r['nct_id'] for r in rs],
        'evidence_available_by_cutoff':any(r['statement_available_by_cutoff'] for r in rs),
        'all_supporting_trials_withdrawn_or_zero_enrollment':all(r['zero_enrollment_or_withdrawn_flag'] for r in rs),
        'has_explicit_no_dosing_statement':any(r['explicit_no_dosing_statement'] for r in rs),
        'vendor_identity':'candidate only, not automatically merged',
        'distinct_programme_count_for_pos':None,'current_status':'not_adjudicated',
        'reason':'Deduplicated historical sponsor-stop evidence group; not automatically a unique programme or final failed outcome.'})
dump(OUT/'registry_stop_passage_adjudications.json',reviews)
dump(OUT/'historical_stop_evidence_groups.json',group_rows)
summary={'passages_reviewed':len(reviews),'dispositions':dict(collections.Counter(r['review_decision'] for r in reviews)),
    'historical_stop_evidence_groups':len(group_rows),
    'groups_with_no_exposure_or_withdrawn_in_every_supporting_trial':sum(r['all_supporting_trials_withdrawn_or_zero_enrollment'] for r in group_rows),
    'groups_not_available_by_cutoff':sum(not r['evidence_available_by_cutoff'] for r in group_rows),
    'groups_with_explicit_no_dosing_statement':sum(r['has_explicit_no_dosing_statement'] for r in group_rows),
    'new_pos_events_automatically_counted':0,
    'limitation':'A stop event can be followed by restart or transfer. Evidence groups are not a complete cohort, and exact phase/date/current-state adjudication remains.'}
dump(OUT/'stop_passage_review_summary.json',summary)
print(json.dumps(summary,indent=2))
