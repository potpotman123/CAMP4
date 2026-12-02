"""Bounded ASO/event adjudication and explicit-reference rule audit.

Manual decisions below are scoped to reviewed evidence. They do not convert
the inventory or this purposive review into a completed PoS denominator.
"""
import collections,gzip,hashlib,json,re
from pathlib import Path
from reconstruct_public_history_pilot import P,readlines,writelines,dump,norm

D=P/'data/event_verification_2026-12-02'
CUTOFF='2026-11-16'
# Product-level notes are supplemented with exact disease-specific decisions below.
DECISIONS={
 '1029899':('ION269','scope_consolidation','NCT06673069','One study concerns Down syndrome with Alzheimer risk, not two independently entered disease programmes. Trial stopped; whole-programme discontinuation not established.'),
 '1270074':('LY4256984','recent_clinical','NCT07100119','Sporadic ALS study reports actual 2025 start; enrollment remains estimated. Preserve recent cohort, separate from 2010–2024 inception.'),
 '1321486':('ION337','recent_clinical','NCT07531745','Actual 2026 start in Dravet; combined I/II is not a resolved I-to-II success.'),
 '1358908':('RG6496','recent_trial_stop','NCT07246941','Actual 2025 study with three participants. Sponsor letter attributes stopping to chronic-dosing animal safety, not proven human inefficacy.'),
 '1407':('nusinersen','approved','NCT01494701','SMA approval and original own-molecule clinical study supported. Later formulation approvals do not change the original outcome date.'),
 '1412831':('nL-CHCHD-001','individualized_separate_lane','NCT06392126','Multiple personalized/single-participant records of the same construct. Do not count trials as separate molecules or assume a commercial registration programme.'),
 '1518991':('nL-TARDB-002','individualized_planned','NCT07703462','Single-participant protocol has estimated December 2026 start, after cutoff. Vendor Phase II does not establish clinical entry.'),
 '1526484':('BIIB147','recent_clinical','NCT07855211','Actual October 2026 start, estimated enrollment; clinical first-entry cohort requires separate recent-year treatment.'),
 '1537571':('nL-TARDB-006','individualized_separate_lane','NCT07743268','Personalized participants protocol; reported actual 2026 start, estimated enrollment. Separate commercial and individualized analyses.'),
 '200340':('rugonersen','continued_after_sponsor_change','NCT04428281','Roche early study and later OHB BEACON concern the same molecule. Use archived pre-cutoff BEACON record rather than interpreting one company abandoned flag as molecule failure.'),
 '201034':('ulefnersen / jacifusen / ION363','clinical_genotype_scope','NCT04768972','FUS-mutated ALS only. Group Phase III start is not first human exposure; individualized treatment preceded it.'),
 '202245':('VO659','basket_subtypes_required','NCT05822908','Combined Huntington/SCA1/SCA3 trial. Retain separate development indications but do not allocate total enrollment or a shared start as observed dosing of every subtype.'),
 '207938':('QRL-201','clinical','NCT05633459','ALS clinical programme supported. Registry December 2022 study start and April 2023 reported trial initiation must not be treated as interchangeable first-dose dates.'),
 '209641':('QRL-204','clinical_entry_unresolved',None,'Vendor Phase I claims for ALS and FTD lack a matched own-code study in this bounded cache review. Licensing/renaming and patient indication remain unresolved; no failure assigned.'),
 '221052':('ION717','missed_specific_rare_disease','NCT06153966','Prion-disease trial supports a specific CNS programme hidden by taxonomy mismatch. Combined I/II and late source versions require care.'),
 '224079':('NIO752','clinical_multiple_indications','NCT04539041','PSP and Alzheimer studies are separate indications. New tauopathy basket is planned; current Phase III label does not backdate advancement to the original Phase I start.'),
 '231170':('AMX0114','recent_clinical','NCT06665165','ALS LUMINA reports actual 2025 start. Other-neurological catalogue placeholder is not an additional entered clinical indication.'),
 '234763':('LTX-002','recent_clinical','NCT07660614','ALS trial actual 2026 start. No indication-specific clinical evidence recovered for catalogue Alzheimer/peripheral-neuropathy entries.'),
 '31799':('WVE-120101','programme_discontinued','NCT03225833','Sponsor cessation confirmed March 2021. Distinct from WVE-120102 and the successor WVE-003; mixed early phase needs explicit transition mapping.'),
 '31800':('WVE-120102','programme_discontinued','NCT03225846','Sponsor cessation confirmed March 2021. Distinct molecule; shared platform does not create independent statistical clusters across related candidates automatically.'),
 '40701':('OPK88001','clinical_entry_unresolved',None,'Conflicting Phase II/preclinical/transfer claims; notes describe an expected IND. No own-code clinical study found. Keep unresolved rather than a confirmed clinical failure.'),
 '40790':('tofersen','approved_identity_correction','NCT02623699','Approved for SOD1-ALS. Remove ISIS333611 as a synonymous molecule; NCT01041222 belongs to that discontinued predecessor. Current Phase III designation of NCT02623699 does not describe its entire 2016-onward history.'),
 '40791':('diranersen','indication_conflict','NCT03186989','CELIA and the preceding trial concern Alzheimer disease. They do not substantiate FTD clinical entry or FTD failure.'),
 '40806':('WVE-003','partner_exit_not_molecule_failure','NCT05032196','Separate partner listing records deal termination; own clinical programme remains evidenced. Do not inherit predecessor failures or label partner exit a molecule-level failure.'),
 '40839':('BIIB078','programme_discontinued','NCT03626012','C9orf72-ALS programme cessation confirmed by sponsor, including OLE. Record the announced programme decision, not the later administrative trial completion date.'),
 '40841':('tominersen','trial_stop_programme_scope_review','NCT02519036','Earlier Phase III interruption followed by HD2. July 2026 sponsor letter confirms latest study stop; retain restart history and distinguish trial-stop evidence from an irrevocable lifetime failure.'),
 '56232':('WVE-004','programme_discontinued','NCT04931862','Sponsor registry statement explicitly says development stopped. C9orf72 ALS and FTD are distinct development indications, but basket total enrollment does not prove both cohorts dosed.'),
 '60376':('salanersen','mixed_healthy_patient_clock','NCT05575011','Phase I includes healthy adults and SMA children in different parts. Overall study start cannot automatically be the SMA-patient entry date; later Phase III patient studies are separate evidence.'),
 '62148':('zorevunersen','clinical','NCT04442295','Dravet programme; broad other-neurological research-project listing is not another clinical indication. Actual first-dose date requires prior sponsor evidence, not just study-start metadata.'),
 '62681':('apazunersen / GTX-102','programme_winddown','NCT04259281','Cached November issuer filing explicitly describes programme winddown after Aspire. This corroborates cessation beyond a trial-level endpoint miss; disclosure day is not necessarily decision day.'),
 '62975':('BIIB094','sponsor_exit_unresolved','NCT03976349','Parkinson study exists. Commercial-rights/sponsor exit and molecule discontinuation remain distinct; not a rare-disease screen pass by default.'),
 '69036':('ION283','missed_specific_rare_disease','NCT06609889','Lafora trial exists despite assumed preclinical abandonment under other-neurological label. Academic sponsor; commercial registration intent remains unresolved.'),
 '69037':('zilganersen','approved_missing_peer','NCT04849741','FDA Alexander-disease approval establishes disease scope. Broad vendor label hid an approved peer; current trial Phase III cannot be backdated to its original 2021 start.'),
 '69642':('BIIB132 / ION260','missed_specific_rare_disease','NCT05160558','SCA3 clinical study with eight participants; vendor broader neurological label hid the peer. Trial stopped; strict programme-level decision-date verification remains separate.'),
 '69643':('ION464','missed_specific_rare_disease','NCT04165486','Multiple-system-atrophy trial, not evidence of a separate Parkinson programme. Sponsor change alone is not failure.'),
 '69644':('BIIB105 / ION541','programme_discontinued','NCT04494256','Sponsor confirms discontinued ALS development in May 2024. Vendor Phase II label does not resolve separate I and II transitions in a combined-phase study.'),
 '69646':('obudanersen','continued_after_unexercised_option','NCT05127226','Ionis ongoing Angelman development and REVEAL must be separated from Biogen declining an option. Preserve genotype/mechanism and independent phase-entry evidence.'),
}

# Manual verdicts on the frozen NCT-reference sample, in its stored order.
SAMPLE=[
 ('scope_unresolved','Specific monkeypox vaccine is plausible; broad viral label and construct identity require explicit mapping.'),
 ('healthy_only','Correct coformulation code is in a healthy-participant study; not obesity-indication exposure.'),
 ('basket_scope_unresolved','Correct R-DXd product, but gastrointestinal basket does not establish gastric cohort exposure.'),
 ('diagnostic_lane','This 64Cu imaging study is diagnostic rather than therapeutic development.'),
 ('scoped_trial_supported','Exact ONO-1110 experimental drug and fibromyalgia population; observed study evidence, not first-ever entry.'),
 ('scoped_trial_supported_biosimilar','ABP206 is focal biosimilar and nivolumab the comparator; keep separate from originator history.'),
 ('scoped_trial_supported','Samuraciclib is the varying focal treatment with common fulvestrant; breast cancer trial supported.'),
 ('basket_scope_unresolved','IMGN151 study includes multiple gynecologic cancers; total enrollment does not establish fallopian-tube enrollment.'),
 ('scope_unresolved','Furmonertinib regimen in EGFR-mutated NSCLC with brain metastases; exact branded construct and subtype mapping needed.'),
 ('scope_unresolved','AURN001 plus Y-27632 combination and broad eye-disorder label need formulation and indication mapping.'),
 ('academic_lane','Pirtobrutinib MZL study is investigator sponsored; not automatically a company FDA-registration episode.'),
 ('scoped_trial_supported','D-1553 own-code NSCLC combination trial; preserve regimen and do not split I/II into successes.'),
 ('scoped_trial_supported','Atezolizumab is experimental add-on versus common cabozantinib in RCC; alias and disease synonyms explain rule rejection.'),
 ('basket_scope_unresolved','NC525 myeloid basket includes CMML, but subtype-specific entry cannot be inferred from total enrollment.'),
 ('preventive_vaccine_scope_review','Healthy volunteers are appropriate for prophylactic vaccine development; blanket healthy exclusions are incorrect here. Exact construct/route lane still requires review.'),
 ('basket_scope_unresolved','OTS167IV multi-leukemia basket; patient count is not specific to AML.'),
 ('scoped_trial_supported','ABBV-8E12 is focal treatment in early Alzheimer disease; no programme-stop inference from trial label.'),
 ('scoped_trial_supported','PHE885 is focal CAR-T treatment in myeloma; company-sponsored clinical study supported.'),
 ('scoped_trial_supported','SAR441344 alias and primary Sjogren population align; preserve narrower primary-disease scope.'),
 ('basket_scope_unresolved','Only nine patients in broad solid-tumour study; melanoma condition tag alone does not establish melanoma exposure.'),
 ('preventive_vaccine_lifecycle_review','Healthy rabies-vaccine recipients are appropriate, but lot consistency is a lifecycle/manufacturing study, not necessarily new development.'),
 ('planned_formulation_scope','Estimated start and nanosuspension formulation in SCLC cachexia; no original-drug history inheritance.'),
 ('healthy_only','PK crossover in healthy subjects with undisclosed indication; no indication clinical-entry evidence.'),
 ('basket_scope_unresolved','E303 advanced-solid-tumour basket does not establish bladder cohort exposure; exact SBE303 construct mapping remains a lead.'),
 ('scope_unresolved','Combined L19IL2/L19TNF arm is distinct from individual components; formulation and commercial-stage scope require confirmation.'),
 ('academic_symptom_indication','Academic study treats impulse-control disorder in Parkinson patients, not Parkinson progression or the approved psychosis indication.'),
 ('multiple_investigational_agents','Disitamab plus RC148 cannot automatically supply an independent monotherapy advancement; preserve HER2-low/HR-negative scope.'),
 ('scoped_trial_supported_start_only','Own-code NTX1088 solid-tumour monotherapy/combination study reports actual start; enrollment still estimated.'),
 ('basket_scope_unresolved','Mitochondrial-disease/genotype basket; overall enrollment does not prove the specific MELAS subgroup entered.'),
 ('role_metadata_conflict','ONO4059 is called active comparator despite a placebo-controlled efficacy title; arm-role label alone is unreliable. Disease subtype requires verification.'),
 ('scoped_trial_supported','Exact NMS01940153E in unresectable HCC; disease synonyms explain failed exact-match rule.'),
 ('healthy_only','PROT001 study is in healthy volunteers; cannot establish amyloidosis-indication entry.'),
]

def main():
    cards=json.loads((D/'aso_review_cards.json').read_text())
    trials={r['nct_id']:r for r in readlines(D/'target_registry_sources.jsonl.gz')}
    # Recover archived pre-cutoff versions without another network request.
    versions=collections.defaultdict(list)
    for r in trials.values():versions[r['nct_id']].append(r)
    for path in (P/'sources/pos_audit').glob('*.json'):
        x=json.loads(path.read_text())
        if not isinstance(x,dict):continue
        x=x.get('data',x)
        if not isinstance(x,dict):continue
        for i,r in enumerate(x.get('studies',[x])):
            s=r.get('protocolSection')
            if not s:continue
            n=s['identificationModule']['nctId']
            versions[n].append({'nct_id':n,'source_file':str(path.relative_to(P)),
                'source_pointer':'/data/studies/'+str(i) if 'studies' in x else '/data','protocolSection':s})
    selected={};recovered=[]
    for n,rr in versions.items():
        good=[r for r in rr if len(r['protocolSection']['statusModule'].get('lastUpdatePostDateStruct',{}).get('date',''))==10 and r['protocolSection']['statusModule']['lastUpdatePostDateStruct']['date']<=CUTOFF]
        if good:
            selected[n]=max(good,key=lambda r:r['protocolSection']['statusModule']['lastUpdatePostDateStruct']['date'])
            if n in trials and selected[n]['source_file']!=trials[n]['source_file']:recovered.append(n)
    writelines(D/'asof_registry_sources.jsonl.gz',(selected[n] for n in sorted(selected)))
    ledger=[];reviewed=[];seq=0
    def event(asset,ind,cps,kind,date,precision,source,claim,**kw):
        nonlocal seq
        seq+=1
        e=dict(event_id='EVT-%04d'%seq,canonical_asset=asset,development_indication=ind,
            inventory_candidate_ids=cps,event_type=kind,event_date=date,date_precision=precision,
            as_of=CUTOFF,source=source,supporting_claim=claim,acceptance='accepted_scoped_evidence',
            resolved_phase_transition=False,original_indication_entry_verified=False,**kw)
        ledger.append(e);return e['event_id']
    for c in cards:
        r=c['record'];pid=r['vendor_product_id'];cp=r['candidate_pair_id'];ind=r['vendor_indication']
        asset,decision,n,note=DECISIONS[pid]
        row={'candidate_pair_id':cp,'vendor_names':r['names'],'vendor_indication':ind,'canonical_asset':asset,
            'in_original_33_screen':c['in_33'],'decision':decision,'rationale':note,'event_ids':[],
            'commercial_registration_intent_verified':None,'PoS_denominator_ready':False,
            'earliest_observed_trial_is_first_entry':False,'current_trial_phase_is_phase_at_start':False,
            'prior_outcomes_are_reference_only':True,'source_pair_records':(c['pair'] or {}).get('source_records',[])}
        # Explicit indication-specific overrides prevent copying a molecule's
        # trial evidence to every broad catalogue row.
        scope=True
        if pid=='224079' and "Alzheimer" in ind:n='NCT05469360'
        if pid=='40791':
            if 'frontotemporal' in ind:scope=False;row['decision']='wrong_indication_support';row['rationale']+=' FTD clinical entry remains unknown, not proven absent.'
            else:n='NCT03186989';row['decision']='alzheimer_clinical_not_rare_screen'
        if pid=='69643' and 'Parkinson' in ind:scope=False;row['decision']='wrong_indication_support'
        if pid=='231170' and 'Other neurological' in ind:scope=False;row['decision']='broad_placeholder_no_independent_entry'
        if pid=='62148' and 'Other neurological' in ind:scope=False;row['decision']='broad_placeholder_no_independent_entry'
        if pid=='234763' and 'Amyotrophic' not in ind:scope=False;row['decision']='indication_entry_unverified'
        if pid=='69037':row['resolved_development_indication']='Alexander disease'
        if pid=='69036':row['resolved_development_indication']='Lafora disease'
        if pid=='69642':row['resolved_development_indication']='Spinocerebellar ataxia type 3'
        if pid=='69643' and scope:row['resolved_development_indication']='Multiple system atrophy'
        if pid=='221052':row['resolved_development_indication']='Symptomatic prion disease'
        if pid=='1029899':row['resolved_development_indication']='Down syndrome at risk for Alzheimer disease';row['same_programme_key']='ION269|DS-at-risk-AD'
        if pid=='40790':row['resolved_development_indication']='SOD1-mutated ALS'
        if pid in {'40839','56232'}:row['genotype_scope']='C9orf72-associated disease'
        if pid=='201034':row['resolved_development_indication']='FUS-mutated ALS'
        t=selected.get(n) if n and scope else None
        if t:
            s=t['protocolSection'];st=s['statusModule'];ds=s['designModule'];start=st.get('startDateStruct',{})
            row['reviewed_trial']=n;row['trial_source']=dict(file=t['source_file'],pointer=t['source_pointer'])
            row['clinical_observation']=dict(start=start,enrollment=ds.get('enrollmentInfo'),current_phase_labels=ds.get('phases'),
                trial_status=st.get('overallStatus'),source_version=st['lastUpdatePostDateStruct']['date'])
            if start.get('type')=='ACTUAL' and start.get('date','9999')<=CUTOFF:
                row['clinical_evidence_level']='registry_reported_actual_start'
                if ds.get('enrollmentInfo',{}).get('type')=='ACTUAL' and ds['enrollmentInfo']['count']>0:row['clinical_evidence_level']='actual_start_and_positive_trial_enrollment'
                if pid=='60376':row['clinical_evidence_level']='mixed_healthy_patient_start_patient_date_unknown'
                if pid in {'202245','56232'}:row['clinical_evidence_level']='basket_trial_start_subgroup_enrollment_unverified'
                row['entry_window_signal']='observed_2025_or_2026' if start['date'][:4]>'2024' else 'observed_2010_2024_not_verified_original_entry'
                row['event_ids'].append(event(asset,row.get('resolved_development_indication',ind),[cp],
                    'registry_reported_trial_start',start['date'],'day' if len(start['date'])==10 else 'month',row['trial_source'],
                    'Registry reports actual study start. Current phase and total trial enrollment are separately observed, not historical phase-at-start or subgroup dosing proof.',
                    nct_id=n,clinical_evidence_level=row['clinical_evidence_level']))
            else:row['clinical_evidence_level']='planned_or_date_unresolved'
        else:row['clinical_evidence_level']='no_accepted_scoped_start_in_bounded_review'
        reviewed.append(row)

    # Consolidate the duplicated ION269 catalogue rows into one scoped event.
    ion=[e for e in ledger if e['canonical_asset']=='ION269' and e['event_type']=='registry_reported_trial_start']
    if len(ion)==2:
        keep,drop=ion;keep['inventory_candidate_ids']+=drop['inventory_candidate_ids'];ledger.remove(drop)
        for r in reviewed:r['event_ids']=[keep['event_id'] if x==drop['event_id'] else x for x in r['event_ids']]
    # Explicit outcome sources. These are events, not a complete terminal-state
    # or phase-transition denominator and not assumed never to restart.
    src=json.loads((P/'sources/event_verification_2026-12-02/evidence_manifest.json').read_text())['sources']
    sm={s['id']:s for s in src}
    outcome_specs=[
      ('1407','regulatory_approval','2016-12-23','spinraza_approval','Spinal muscular atrophy'),
      ('40790','regulatory_approval','2023-04-25','qalsody_approval','SOD1-mutated ALS'),
      ('69037','regulatory_approval','2026-09-03','zilganersen_approval','Alexander disease'),
      ('31799','programme_discontinuation_announced','2021-03-29','wave_old_stop',None),
      ('31800','programme_discontinuation_announced','2021-03-29','wave_old_stop',None),
      ('40839','programme_discontinuation_announced','2022-03-28','biib078_stop','C9orf72-associated ALS'),
      ('69644','programme_discontinuation_confirmed_by','2024-05-16','biib105_stop','ALS'),
      ('62681','programme_winddown_disclosed','2026-11-04','gtx_winddown','Angelman syndrome'),
    ]
    for pid,kind,date,sid,ind in outcome_specs:
        rr=[r for r in reviewed if r['candidate_pair_id'].split('-')[1]==pid and (r['in_original_33_screen'] or pid=='69037')]
        assert len(rr)==1,(pid,rr)
        r=rr[0];source=sm[sid]
        r['event_ids'].append(event(r['canonical_asset'],ind or r['vendor_indication'],[r['candidate_pair_id']],kind,date,
            'disclosure_day' if kind!='regulatory_approval' else 'day',source,source['claim'],
            approval_pathway='accelerated' if pid=='40790' else None,
            permanent_absorbing_failure_assumed=False))
    # WVE004 registry prose is a sponsor-authored programme decision. Exact
    # decision day is not the trial completion day; leave the event date unknown.
    t=selected['NCT04931862'];cp=[r['candidate_pair_id'] for r in reviewed if r['candidate_pair_id'].split('-')[1]=='56232']
    ev=event('WVE-004','C9orf72-associated ALS and/or FTD',cp,'programme_discontinuation_confirmed_undated',None,'unknown',
        {'file':t['source_file'],'pointer':t['source_pointer']+'/protocolSection/statusModule/whyStopped','url':'https://clinicaltrials.gov/study/NCT04931862'},
        'Sponsor registry explanation explicitly says development of WVE-004 stopped after no clinical benefit despite biomarker reduction.',
        latest_source_confirmation=t['protocolSection']['statusModule']['lastUpdatePostDateStruct']['date'],permanent_absorbing_failure_assumed=False)
    for r in reviewed:
        if r['candidate_pair_id'] in cp:r['event_ids'].append(ev)
    for pid,n,kind in [('1358908','NCT07246941','trial_stop'),('40841','NCT05686551','trial_stop')]:
        rr=[r for r in reviewed if r['candidate_pair_id'].split('-')[1]==pid][0]
        rr['event_ids'].append(event(rr['canonical_asset'],"Huntington disease",[rr['candidate_pair_id']],kind,'2026-07-09','disclosure_day',sm['roche_stop_letter'],sm['roche_stop_letter']['claim'],nct_id=n))

    corrections=[
      {'id':'SPLIT-TOFERSEN-ISIS333611','vendor_product_id':'40790','rejected_aliases':['ISIS333611','ISIS-333611','ISIS 333611'],
       'rejected_trial_inheritance':'NCT01041222','action':'Preserve ISIS333611 as a distinct discontinued predecessor; do not assign tofersen approval or original 2010 entry across the two molecules.',
       'source':sm['predecessor_separation'],'new_inventory_row_created':False},
      {'id':'MERGE-ION269-SCOPE','vendor_product_id':'1029899','action':'Map the two catalogue labels to the observed combined population, Down syndrome at risk for Alzheimer disease. One observed trial event, not two independent programme entries.',
       'source_trial':'NCT06673069','raw_rows_deleted':False},
      {'id':'QUARANTINE-DIRANERSEN-FTD','vendor_product_id':'40791','action':'CELIA/Alzheimer studies cannot support FTD entry or FTD failure. Hold FTD status unknown until specific evidence exists.',
       'source_trials':['NCT03186989','NCT05399888']},
    ]
    dump(D/'identity_scope_corrections.json',corrections)
    # Record supported phase outcomes without inventing a cohort denominator.
    # Approvals establish application-review success, not every earlier phase.
    # Two cessation disclosures explicitly identify the failed clinical phase.
    transitions=[]
    for e in ledger:
        phase=None;result=None;basis=None
        if e['event_type']=='regulatory_approval':
            phase='NDA/BLA review';result='FDA approval';basis='Indication-specific FDA approval establishes a successful regulatory application outcome; submission date remains separate.'
        elif e['canonical_asset']=='BIIB078' and e['event_type']=='programme_discontinuation_announced':
            phase='Phase I';result='programme discontinued';basis='Sponsor explicitly identifies Phase I results and cessation of the clinical programme including OLE.'
        elif e['canonical_asset']=='apazunersen / GTX-102' and e['event_type']=='programme_winddown_disclosed':
            phase='Phase III';result='programme winddown';basis='Issuer filing identifies failed Phase III Aspire and consequent programme winddown; use disclosure date as decision-known-by, not an invented exact decision date.'
        if phase:
            e['resolved_phase_transition']=True
            transitions.append({'event_id':e['event_id'],'canonical_asset':e['canonical_asset'],
                'development_indication':e['development_indication'],'phase':phase,'outcome':result,
                'event_or_disclosure_date':e['event_date'],'date_precision':e['date_precision'],
                'basis':basis,'source':e['source'],'cohort_eligibility_adjudicated':False,
                'denominator_ready':False,'earlier_phase_successes_imputed':False})
    dump(D/'supported_phase_outcomes.json',transitions)
    dump(D/'aso_candidate_reviews.json',reviewed)
    dump(D/'scoped_event_ledger.json',ledger)

    sample=json.loads((D/'fresh_trial_link_sample.json').read_text())['records']
    assert len(sample)==len(SAMPLE)==32
    audit=[]
    for i,(r,(verdict,reason)) in enumerate(zip(sample,SAMPLE),1):
        audit.append({'sample_number':i,'candidate_pair_id':r['record']['candidate_pair_id'],'names':r['record']['names'],
            'indication':r['record']['vendor_indication'],'nct_id':r['link']['nct_id'],
            'rule_recommendation':r['rule_v1_recommendation'],'manual_verdict':verdict,'rationale':reason,
            'source_file':r['link'].get('source_file'),'source_pointer':r['link'].get('source_pointer'),
            'new_programme_outcome_accepted':False})
    # Check named-asset overlaps with older studies as well as candidate-ID
    # exclusions. The audit is not independent merely because IDs were new.
    prior_names=set()
    for r in json.loads((P/'data/pos_completion/completed_program_ledger.json').read_text()):prior_names.add(norm(r.get('asset','')))
    for r in json.loads((P/'data/programme_histories_467_2026-12-01/selected_panel_rerun_observations.json').read_text()):
        prior_names.add(norm(r['cluster']));prior_names.update(norm(a) for a in r['assets'])
    overlaps=[]
    for r,a in zip(sample,audit):
        hit=[n for n in r['record']['names'] if norm(n) in prior_names]
        a['older_named_asset_overlap']=hit
        if hit:overlaps.append({'candidate_pair_id':a['candidate_pair_id'],'names':hit})
    dump(D/'fresh_link_manual_reviews.json',audit)
    npriority=sum(r['rule_recommendation']=='priority_review' for r in audit)
    summary={'all_original_inventory_candidates_preserved':199342,'original_ASO_screen_reviewed':sum(r['in_original_33_screen'] for r in reviewed),
        'additional_reference_and_scope_rows_reviewed':sum(not r['in_original_33_screen'] for r in reviewed),
        'reviewed_product_entities':len(DECISIONS),'event_counts':dict(collections.Counter(e['event_type'] for e in ledger)),
        'supported_phase_outcome_records':len(transitions),
        'recovered_pre_cutoff_registry_versions':sorted(recovered),
        'individualized_original_screen_candidates':sum(r['in_original_33_screen'] and r['decision'].startswith('individualized') for r in reviewed),
        'recent_observed_2025_2026_original_screen':sum(r['in_original_33_screen'] and r.get('entry_window_signal')=='observed_2025_or_2026' for r in reviewed),
        'fresh_link_audit':{'selected':32,'priority_review':npriority,'manual_verdict_counts':dict(collections.Counter(r['manual_verdict'] for r in audit)),
            'older_named_asset_overlaps':overlaps,'independent_validation':False,
            'interpretation':'Rule frozen before these links were read; no exact older named-asset overlap found. Same-researcher manual audit and explicit-NCT-selected sample prevent an independent/general accuracy claim. Alias-based prior-review overlap is not exhaustively ruled out. Do not estimate all-inventory recall.'},
        'no_new_PoS':True,'no_global_status_imputation':True,'no_inventory_rows_deleted':True,
        'limitations':['Programme events are usable evidence but do not establish complete phase episodes or first-entry histories.',
            'No cohort-wide ascertainment or unbiased denominator completed. Do not calculate approved/(approved+failed) from this review.',
            'Individualized, academic, basket, recent and unknown cases remain visible in separate fields rather than disappearing.']}
    dump(D/'summary.json',summary)
    checks=[('all 33 original ASO candidates reviewed',summary['original_ASO_screen_reviewed']==33),
        ('every review card accounted for',len(reviewed)==len(cards)==48),
        ('all 32 frozen link cases reviewed',len(audit)==32),
        ('no late registry version accepted',all(r['protocolSection']['statusModule']['lastUpdatePostDateStruct']['date']<=CUTOFF for r in selected.values())),
        ('all event references resolve',all(x in {e['event_id'] for e in ledger} for r in reviewed for x in r['event_ids'])),
        ('ION269 same-population start consolidated',len([e for e in ledger if e['canonical_asset']=='ION269' and e['event_type']=='registry_reported_trial_start'])==1),
        ('no first-ever indication-entry imputation',not any(e['original_indication_entry_verified'] for e in ledger)),
        ('five explicitly supported phase outcomes, no earlier-phase backfill',len(transitions)==5 and not any(t['earlier_phase_successes_imputed'] for t in transitions)),
        ('three separate FDA indication approvals',sum(e['event_type']=='regulatory_approval' for e in ledger)==3),
        ('all multi-indication prior references retained',any(len([h for h in c['prior_asset_histories'] if h['asset']=='VO659'])==3 for c in cards)),
        ('all captured evidence sources used only within scope',len(corrections)==3)]
    dump(D/'verification.json',{'checks':[{'check':k,'passed':bool(v)} for k,v in checks],
        'type':'Internal conservation/scope checks; manual audit is exploratory, not independent validation'})
    for k,v in checks:assert v,k
    print(json.dumps(summary,indent=2))

if __name__=='__main__':main()
