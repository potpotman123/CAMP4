"""Human-reviewed stop statements and conservative full-inventory linkage gates.

No conversion of trial termination to a permanent failure, no indication cross-product,
and no conversion of current phase labels to dated phase transitions.
"""
import collections,gzip,hashlib,json,re
from pathlib import Path
from reconstruct_public_history_pilot import P,BASE,readlines,writelines,dump
O=P/'data/failed_unresolved_expansion_2026-12-01'
S=P/'sources/failed_unresolved_expansion_2026-12-01/disclosures'
CUTOFF='2026-11-16'
# nct: focal agent, candidate vendor IDs, disposition, scope/reason.
REVIEWS={
'NCT02914938':('zandelisib',['36243'],'explicit_historical_programme_stop','MEI programme stop; do not transfer to rituximab or zanubrutinib. Territory and subsequent licensing need checking.'),
'NCT05734196':('INZ-701',['60768'],'study_stop_only','Across-indication programme considerations are given as the reason for this trial stopping; no explicit all-programme discontinuation.'),
'NCT07223294':('SAN 1138',[],'study_stop_only','Generic-equivalence study cancelled as development requirements change. Zero enrollment. Breo is a reference product, not a failed novel programme.'),
'NCT03515551':('IMCnyeso',[],'explicit_historical_programme_stop','Soluble TCR/anti-CD3 molecule. Reject mapping to letetresgene cell therapy. Arm description explicitly says Phase 2 was not initiated.'),
'NCT04333147':('otilimab',['7137'],'explicit_historical_programme_stop','RA programme; limited efficacy and no regulatory submissions. Same evidence group as NCT03970837.'),
'NCT02592967':('JNJ-64041757',['5886'],'explicit_historical_programme_stop','NSCLC programme; lack of efficacy. October 22, 2018 is follow-up cutoff, not necessarily exact decision date.'),
'NCT03941834':('rimegepant',['67776'],'study_stop_only','Trigeminal-neuralgia study stopped after plan adjustment; not evidence of molecule-wide failure.'),
'NCT05406219':('BAY2395840',['209256'],'explicit_historical_programme_stop','Programme stop is explicit, but this renal-PK study never enrolled. Other exposure must be established separately.'),
'NCT01015443':('tecemotide',['288'],'explicit_historical_programme_stop','NSCLC-specific programme discontinuation. Other indications not automatically classified.'),
'NCT03318562':('tomivosertib',['25355'],'study_stop_only','Development focus changed; this does not establish cessation of the molecule or both named indications.'),
'NCT03970837':('otilimab',['7137'],'explicit_historical_programme_stop','Only Asia cohort stopped early in this trial; broader statement says no RA regulatory submissions. Collapse with otilimab RA group.'),
'NCT00460317':('motesanib / AMG706',['246'],'explicit_historical_programme_stop','Amgen development exit after NSCLC primary-objective failure. Check other sponsors/geographies before final status.'),
'NCT04150029':('sabatolimab',['5008'],'explicit_historical_programme_stop','Novartis programme termination after negative trials. Do not assign failure to venetoclax/azacitidine.'),
'NCT03884517':('BAT8003',['61864'],'study_stop_only','Safety risk and trial termination explicit; molecule-wide cessation not explicit in this passage.'),
'NCT06507891':('TQ-A3334',['55009','59703'],'explicit_historical_programme_stop','NSCLC project stop; identity duplicated across vendor IDs. IL-12 description match is a biomarker, not the administered drug. Do not classify HBV.'),
'NCT03681951':('GSK3145095',['64828'],'study_stop_only','Portfolio review caused trial termination. Passage alone does not establish global development exit.'),
'NCT01856439':('ProSavin / OXB-101',['11727'],'explicit_historical_programme_stop','Original ProSavin development ended; a distinct successor does not rescue this molecule.'),
'NCT04998747':('AMG701 SC',['59364'],'explicit_historical_programme_stop','SC-formulation development stopped for business reasons. Zero enrolled here; do not infer no IV exposure or IV programme failure.'),
'NCT05148195':('envofolimab + BD0801',[],'study_stop_only','Combination trial terminated after strategy adjustment; do not fail every constituent or background chemotherapy.'),
'NCT04425070':('ATG-010 / selinexor',['5073'],'study_stop_only','Study strategy change; preserve specific lymphoma scope, no molecule-wide or approval reversal.'),
'NCT05054543':('uproleselan',['4982'],'explicit_historical_programme_stop','Sponsor discontinuation in Chinese AML programme. Worldwide continuation must be checked separately.'),
'NCT03912831':('KITE-439',['47270'],'explicit_historical_programme_stop','Programme termination explicit. HPV16-positive basket; no automatic separate enrolled disease cohorts.'),
'NCT04601610':('KN046 + ningatinib',['215705'],'study_stop_only','Ambiguous translated strategy-adjustment text; trial stop, not two molecule failures.'),
'NCT01467492':('telaprevir',['40'],'postmarketing_trial_stop','Phase IV study; early stopping after primary endpoint is not preapproval development failure.'),
'NCT04892446':('magrolimab',['39443'],'explicit_historical_programme_stop','Investigational programme closure explicit in multiple-myeloma trial; do not assign to combination partners.'),
'NCT07159828':('AXN-2510',['208186'],'explicit_historical_programme_stop','Investigational programme stopped. Vendor alias to palverafusp remains identity review, not automatic canonical merge.'),
'NCT03994705':('Descartes-11',['62662'],'explicit_historical_programme_stop','Further development stopped after Phase I enrollment completed. Trial completion does not imply phase success.'),
'NCT04476797':('GC4711 / rucosopasem',['60045'],'explicit_historical_programme_stop','Development halted after pancreatic-trial futility. NSCLC combination study is not an independently observed pancreatic cohort.'),
'NCT01962337':('FPA008 / cabiralizumab',['5895'],'explicit_historical_programme_stop','RA-only discontinuation, not failure of all cancer programmes for this molecule.'),
'NCT02690350':('U3-1784',['38782'],'explicit_historical_programme_stop','Programme discontinued for business reasons. Solid-tumour basket needs enrollment-level disease resolution.'),
'NCT02805660':('mocetinostat',['4947'],'deprioritization_not_permanent_failure','Sponsor deprioritization caused trial stop. Subsequent investigator/partner work and indication scope need review; durvalumab is not failed.'),
'NCT05870748':('luveltamab tazevibulin',['58934'],'deprioritization_not_permanent_failure','REFRaME programme stopped for business reasons; later partner/restart needs checking. Do not fail comparator chemotherapy or supportive drugs.')}

def link_gate(pid,ev):
    flags=[]
    if pid=='5829' and any(e['alias_key']=='imcnyeso' for e in ev):flags.append('quarantine_imcnyeso_letecel_identity_conflict')
    if pid=='5961' and any(e['alias_key'] in ('gs9411','p680') for e in ev):flags.append('quarantine_gs9411_p1037_alias_conflict')
    if all(e['match_type']=='description_code_candidate' for e in ev):flags.append('description_only_not_administered_identity')
    if all(e['other_vendor_products_sharing_key']>0 for e in ev):flags.append('only_shared_aliases')
    if all(e['arm_types'] and set(e['arm_types'])<={'ACTIVE_COMPARATOR','PLACEBO_COMPARATOR','SHAM_COMPARATOR'} for e in ev):flags.append('comparator_only_role_requires_review')
    if not any(e['intervention_type'] in ('DRUG','BIOLOGICAL','GENETIC') for e in ev):flags.append('non_drug_label_requires_review')
    if any(e['match_type']=='formulation_suffix_removed_candidate' for e in ev):flags.append('formulation_removed_requires_review')
    # This is a review-priority signal, not acceptance: unique aliases can still be wrong.
    clear=not flags and any(e['match_type']=='exact_intervention_alias' and e['other_vendor_products_sharing_key']==0 for e in ev)
    return flags,clear

def run():
    sample=json.loads((O/'new_stop_passage_sample_32.json').read_text());assert set(REVIEWS)=={r['nct_id'] for r in sample}
    reviewed=[];groups=collections.defaultdict(list)
    for r in sample:
        agent,pids,disposition,note=REVIEWS[r['nct_id']]
        e={k:r[k] for k in ('nct_id','title','conditions','current_phase_labels','study_start','enrollment','last_update_posted','why_stopped','source','quality_flags')}
        e.update(focal_agent=agent,vendor_product_ids_for_review=pids,disposition=disposition,review_note=note,
                 source_url='https://clinicaltrials.gov/study/'+r['nct_id'],decision_date=None,
                 decision_known_by=r['last_update_posted'],current_permanent_failure=False,
                 phase_transition_inferred=False,indication_enrollment_proven=False)
        if disposition=='explicit_historical_programme_stop':groups[agent].append(r['nct_id'])
        reviewed.append(e)
    dump(O/'stop_passage_adjudications.json',reviewed)
    dump(O/'historical_stop_groups.json',[{'focal_agent':k,'supporting_trials':v,'current_status':'requires_restart_scope_and_date_review','not_independent_trials':True} for k,v in groups.items()])
    counts=collections.Counter();prod_clear=collections.defaultdict(set);prod_all=collections.defaultdict(set);prod_gates=collections.defaultdict(collections.Counter)
    def screened():
        for r in readlines(O/'priority_trial_product_candidates.jsonl.gz'):
            for c in r['product_candidates']:
                pid=c['vendor_product_id'];flags,clear=link_gate(pid,c['evidence']);counts.update(flags)
                counts['candidate_product_trial_edges']+=1;prod_all[pid].add(r['nct_id']);prod_gates[pid].update(flags)
                if clear:prod_clear[pid].add(r['nct_id']);counts['unambiguous_exact_alias_review_edges']+=1
                yield {'nct_id':r['nct_id'],'vendor_product_id':pid,'review_flags':flags,
                       'unambiguous_exact_alias_for_review':clear,'accepted_programme_link':False}
    writelines(O/'screened_product_trial_links.jsonl.gz',screened())
    pairs=[]
    for r in readlines(O/'full_candidate_review_queue.jsonl.gz'):
        pid=r['vendor_product_id'];r.update(unambiguous_exact_alias_trial_candidates=len(prod_clear[pid]),
            product_link_review_flags=dict(prod_gates[pid]),adjudicated_current_status=None)
        if r['candidate_pair_id']=='EV-34071-71c6f9f41d0c':
            r.update(adjudicated_current_status='active_rolling_nda_submission',status_evidence_id='ALXN1840_RESTART',status_scope='Wilson disease; submission not yet complete as of filing')
        if r['candidate_pair_id']=='EV-1543-aa070c7e6186':
            r.update(adjudicated_current_status='active_nda_submitted',status_evidence_id='ADRABETADEX_RESTART',status_scope='infantile-onset NPC subset; not all Niemann-Pick disease')
        if r['candidate_pair_id']=='EV-60713-f51ba81a03b9':
            r.update(adjudicated_current_status='clinical_development_discontinued_last_verified',status_evidence_id='GS9411_EXPOSURE_AND_STOP',status_scope='CF-intended development; primary report published 2013; later restart not established in bounded search')
        pairs.append(r)
    writelines(O/'adjudicated_full_inventory_queue.jsonl.gz',pairs)
    summary={'reviewed_stop_passages':len(reviewed),'dispositions':dict(collections.Counter(r['disposition'] for r in reviewed)),
        'distinct_historical_stop_groups':len(groups),'sample_has_permanent_failures_assigned':False,
        'identity_and_role_gate_counts':dict(counts),'products_with_unambiguous_exact_alias_review_edges':len([p for p,v in prod_clear.items() if v]),
        'candidate_pairs_with_unambiguous_exact_alias_trial_candidates':sum(r['unambiguous_exact_alias_trial_candidates']>0 for r in pairs),
        'all_candidate_pairs_retained':len(pairs),'pair_statuses_updated_with_primary_evidence':sum(r['adjudicated_current_status'] is not None for r in pairs),
        'stop_regex_precision_on_fixed_new_sample':sum(r['disposition']=='explicit_historical_programme_stop' for r in reviewed)/len(reviewed),
        'warning':'Sample evaluates wording only, not permanent failure accuracy, sampling coverage or a PoS denominator. No new PoS.'}
    dump(O/'adjudication_summary.json',summary);print(json.dumps(summary,indent=2))

if __name__=='__main__':run()
