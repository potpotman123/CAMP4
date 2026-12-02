"""Record bounded human-read source interpretations and verify the full import.

This is an exploratory quality review, not independent accuracy calibration of
all 199k records. It does not promote current vendor statuses to programme events.
"""
import collections
import csv
import gzip
import hashlib
import json
from reconstruct_public_history_pilot import P, readlines, writelines, dump

D=P/'data/evaluate_enrichment_2026-12-02'
S=P/'sources/evaluate_enrichment_2026-12-02'
OLD=P/'data/structured_resolution_pilot'

# Manually read full exported comments/subtypes/routes and cited cached records.
COMMENT_REVIEWS = {
 '11113': ('assumption_not_confirmed_stop', 'Ramorelix: absent from a May 2001 presentation; text explicitly calls abandonment assumed. Do not use this as an observed dated failure.'),
 '1219': ('commercial_rights_not_programme_stop', 'Photofrin: product notes concern rights sales and termination of marketing/distribution agreements. Listing Termination Date cannot be applied to every cancer indication as failure.'),
 '1418': ('internally_conflicting_history', 'Sogroya/premature delivery: assumed abandoned since 2021 sits beside a February 2023 ongoing Phase III statement. Verify indication and trial; do not select the convenient status.'),
 '15805': ('identity_quarantine_retained', 'YH12852: gastroparesis export has only a dot placeholder in one row, not substantive evidence. Keep the revaprazan crosswalk quarantined; primary Processa trial uses PCS12852 and a 5HT4 mechanism.'),
 '18057': ('distinct_construct_supported', 'N-801: scTCR STAR product comment and fusion-protein/interleukin subtype support the existing Altor IL2-construct identity. Do not inherit Altimmune pemvidutide histories merely because both use ALT-801.'),
 '202218': ('planned_trial_not_clinical_entry', 'DSP-0390: October 2024 active/not-yet-recruiting wording is not evidence that the referenced trial dosed patients. Keep earlier independently reviewed study distinct.'),
 '223107': ('reference_product_separation', 'FYB206: Reference Brand is Keytruda. A reference-brand link is useful for distinguishing products; it does not authorize copying original pembrolizumab trial/approval history into the FYB206 programme.'),
 '40839': ('explicit_discontinuation_lead', 'BIIB078: March 2022 discontinued in Phase I wording is stronger than absence-based abandonment. Vendor note remains a lead; use the previously captured sponsor evidence for any accepted programme outcome.'),
 '61663': ('isotope_identity_preserved', 'CTP-692: explicitly deuterated D-serine. Ordinary D-serine studies remain separate; the own-code Phase II schizophrenia trial is usable trial evidence.'),
 '62681': ('trial_failure_and_forecasts_mixed', 'GTX-102: notes combine a claimed Aspire primary-endpoint miss, Aurora activity, and broker launch assumptions. Neither trial result nor modeled launch date is a programme-level outcome. No new failure assigned.'),
 '63957': ('permission_not_advancement', 'KPG-121: June 2024 IND permission for a Phase II/III trial is not actual Phase II/III initiation. July 2023 completed Phase I is a vendor lead. Do not inherit lenalidomide histories.'),
 '1407': ('territory_and_formulation_scope', 'Spinraza notes mix US/UK/EU/Japan, higher-dose/formulation approvals, reimbursement and planned PDUFA dates. Do not read the latest comment as the original disease-indication approval.'),
 '200340': ('planned_and_observed_claims_separate', 'Rugonersen notes differ by listing: a March 2026 planned Phase III initiation and a July 2026 claimed US start with NCT ID. Exact registry linkage can test the latter; no automatic dated transition.'),
}

TRIAL_REVIEWS = [
 ('61663','Schizophrenia','NCT04158687','accept_scoped_trial_identity',
  'Concert-sponsored Phase II: exact CTP-692 experimental arms, schizophrenia, actual start 2019-11-26 and 326 actual participants. This is the deuterated drug, not a D-serine parent trial.'),
 ('15805','Gastroparesis','NCT05270460','accept_scoped_trial_identity',
  'Processa-sponsored Phase II in gastroparesis: PCS12852 experimental arms, 5HT4 alias, actual start 2022-03-09, 25 actual participants. Distinct from revaprazan.'),
 ('18057','Melanoma','NCT01029873','accept_scoped_trial_identity',
  'Altor ALT-801 with cisplatin in metastatic melanoma, 22 actual participants and February 2010 actual start. Preserve metastatic scope; combined Phase I/II is not two resolved transitions.'),
 ('18057','Bladder cancer','NCT01625260','accept_scoped_trial_identity',
  'Altor ALT-801/c264scTCR-IL2 in BCG-failure non-muscle-invasive bladder cancer, 12 actual participants, actual start 2012-03-30. Preserve this narrower indication; terminated trial does not prove programme failure.'),
 ('201034','Amyotrophic lateral sclerosis (ALS)','NCT04768972','accept_scoped_trial_identity',
  'Ionis ION363 experimental arm in FUS-mutated ALS, Phase III, actual start 2021-06-14 and 89 actual participants. Preserve FUS genotype. Does not establish original first dose or efficacy success.'),
 ('224079','Progressive supranuclear palsy','NCT04539041','accept_scoped_trial_identity',
  'Novartis NIO752 is an explicitly named ASO in PSP; actual Phase I start 2021-02-16 and 59 actual participants. Vendor product-level IT route is separately retained, not inferred from missing registry route text.'),
 ('18057','Leukaemia, acute myeloid (AML)','NCT01478074','reject_clinical_entry_from_this_trial',
  'Withdrawn trial with actual enrollment zero. Confirms exported withdrawal-before-enrollment wording; neither clinical exposure nor clinical failure may be created from this registration.'),
 ('15805',None,'NCT01870674','molecule_exposure_only_healthy_volunteers',
  'Healthy male Phase I study of YH12852; confirms molecule exposure but is not a clinical start for all of its disease indications.'),
 ('15805','Constipation','NCT03381703','patient_scope_not_established',
  'Absorption/metabolism/excretion and absolute bioavailability study. A condition label of constipation is insufficient to establish a therapeutic patient cohort; full eligibility is not in this cache.'),
 ('61663',None,'NCT03778320','separate_drug_and_comparator_healthy_study',
  'Healthy-volunteer comparison of CTP-692 versus D-serine explicitly distinguishes the two drugs. It is not schizophrenia-indication exposure.'),
 ('61663',None,'NCT03830463','molecule_exposure_only_healthy_volunteers',
  'Healthy-volunteer safety/PK study, actual enrollment 42; do not backfill schizophrenia entry.'),
 ('61663',None,'NCT03880253','molecule_exposure_only_healthy_volunteers',
  'Healthy-volunteer multiple-ascending-dose study, actual enrollment 30; do not backfill schizophrenia entry.'),
 ('18057',None,'NCT04561245','reject_reused_code_wrong_molecule',
  'Altimmune pemvidutide/ALT-801 obesity trial belongs to a different construct and sponsor from Altor ALT-801/N-801. Reject this code collision.'),
 ('224079','Progressive supranuclear palsy','NCT07498426','trial_identity_supported_enrollment_unverified',
  'NIO752 PSP-Richardson Phase III trial lists actual start but estimated enrollment 300. Supports the trial identity/start claim, not actual enrollment of 300 or a resolved Phase II success.'),
 ('224079',None,'NCT07868328','planned_basket_trial_not_entry',
  'NIO752 primary-tauopathy basket: not yet recruiting, estimated start and enrollment. Do not assign patient exposure or a transition to each listed indication.'),
]


def main():
    samples=json.loads((D/'fixed_sample_enrichment.json').read_text())
    products={r['vendor_product_id']:r for r in readlines(D/'product_facts.jsonl.gz')}
    pairs={(r['vendor_product_id'],r['vendor_indication']):r['candidate_pair_id'] for r in readlines(D/'enriched_full_inventory.jsonl.gz')}
    bypid=collections.defaultdict(list)
    for (pid,ind),cp in pairs.items():bypid[pid].append((ind,cp))
    reviews=[]; strata=collections.defaultdict(collections.Counter)
    for r in samples:
        pid=r['candidate_pair_id'].split('-')[1]; st=r['sampling']['stratum'][0]
        strata[st]['n']+=1;strata[st]['with_indication_comment']+=bool(r['pair_fields'].get('Indication Comment'))
        for tag in ['assumed_abandonment','stop_or_suspension_wording','dated_month_token']:
            strata[st][tag]+=tag in r['comment_tags']
        strata[st]['reference_brand_present']+=r['signals']['vendor_reference_brand_present']
        if pid in COMMENT_REVIEWS:
            verdict,note=COMMENT_REVIEWS[pid]
            reviews.append({'candidate_pair_id':r['candidate_pair_id'],'names':r['names'],'indication':r['indication'],
                'verdict':verdict,'rationale':note,'source_fields':{'product':r['product_fields'],'indication':r['pair_fields']},
                'outcome_change_accepted':False})
    assert len(reviews)==len(COMMENT_REVIEWS)
    dump(D/'manual_comment_reviews.json',reviews)
    dump(D/'fixed_sample_field_coverage.json',{'sample_n':len(samples),'strata':strata,
        'design':'Same frozen 160 records, including purposive controls. Coverage, not representative population prevalence or independent accuracy validation.',
        'manual_comment_cases_reviewed':len(reviews)})
    trials={r['nct_id']:r for r in readlines(D/'comment_trial_registry_sources.jsonl.gz')}
    trial_reviews=[]
    for pid,ind,n,verdict,note in TRIAL_REVIEWS:
        # Require exact vendor indication identity; no invented near-match IDs.
        cp=pairs.get((pid,ind)) if ind is not None else None
        if verdict=='accept_scoped_trial_identity' and cp is None:
            raise ValueError(('Vendor indication needs explicit mapping',pid,ind,bypid[pid]))
        r=trials[n];s=r['protocolSection'];st=s['statusModule'];ds=s['designModule']
        accepted=verdict=='accept_scoped_trial_identity'
        if accepted:
            assert ds['enrollmentInfo']['type']=='ACTUAL' and ds['enrollmentInfo']['count']>0
            assert st['startDateStruct']['type']=='ACTUAL'
            assert st['lastUpdatePostDateStruct']['date']<='2026-11-16'
        trial_reviews.append({'vendor_product_id':pid,'candidate_pair_id':cp,'vendor_indication':ind,
            'nct_id':n,'verdict':verdict,'rationale':note,'source_file':r['source_file'],'source_pointer':r['source_pointer'],
            'registry_url':'https://clinicaltrials.gov/study/'+n,
            'trial_identity_accepted':accepted,'programme_outcome_accepted':False,'resolved_phase_transition_accepted':False,
            'first_ever_indication_entry_accepted':False, 'registry_start':st.get('startDateStruct'),
            'registry_enrollment':ds.get('enrollmentInfo'),'registry_phases':ds.get('phases')})
    dump(D/'manual_trial_reviews.json',trial_reviews)
    accepted=[r for r in trial_reviews if r['trial_identity_accepted']]
    dump(D/'accepted_scoped_trial_links.json',accepted)
    # A compact overlay attaches the six reviewed links without overwriting any
    # frozen record or asserting that all inherited family links were reviewed.
    dump(D/'reviewed_evidence_overlay.json',{
        'candidate_updates':[{'candidate_pair_id':r['candidate_pair_id'],'validated_trial_identity':r['nct_id'],
            'phase_transition_accepted':False,'outcome_changed':False} for r in accepted],
        'prior_identity_quarantines_retained':json.loads((OLD/'identity_corrections.json').read_text())})

    checks=[]
    def ck(name,v):checks.append({'check':name,'passed':bool(v)});assert v,name
    count=0; correction_count=0
    original=readlines(OLD/'enriched_full_inventory.jsonl.gz')
    enriched=readlines(D/'enriched_full_inventory.jsonl.gz')
    for old,new in zip(original,enriched):
        extra=new.pop('evaluate_enrichment');ckname='all prior fields retained'
        if old!=new:raise AssertionError((ckname,old['candidate_pair_id']))
        correction_count+=bool(new['structured_enrichment']['identity_correction_id']);count+=1
    ck('every prior field unchanged in all 199342 rows',count==199342 and next(original,None) is None and next(enriched,None) is None)
    ck('all 17 prior identity-quarantined pairs retained',correction_count==17)
    # Raw source hash, independent of the importer's initial compression hash.
    sha=hashlib.sha256()
    with gzip.open(S/'full_export.csv.gz','rb') as f:
        for c in iter(lambda:f.read(1024*1024),b''):sha.update(c)
    ck('lossless archive matches original download hash',sha.hexdigest()==json.loads((S/'export_manifest.json').read_text())['uncompressed_sha256'])
    # Direct source audit of every field in the frozen 160-pair packet, including
    # column alignment. First-source pointers are verified, not just count totals.
    wanted=collections.defaultdict(list)
    for r in samples:
        pid=r['candidate_pair_id'].split('-')[1]
        for scope,ff in [('product',r['product_fields']),('indication',r['pair_fields'])]:
            for k,values in ff.items():
                for v in values:wanted[v['first_source_record']].append((pid,r['indication'],scope,k,v['value']))
    examined=0
    with gzip.open(S/'full_export.csv.gz','rt',encoding='utf-8-sig',newline='') as f:
        for n,r in enumerate(csv.DictReader(f),2):
            for pid,ind,scope,k,val in wanted.get(n,[]):
                assert r['Unique Product Records|Record Id']==pid
                assert r[k]==val
                if scope=='indication':assert r['Indication Level 3']==ind and r['Indications|Record Id']
                examined+=1
    ck('all fixed-sample field values and source scopes verified',examined==sum(map(len,wanted.values())))
    ck('six accepted scoped trial links have actual positive enrollment/start',len(accepted)==6)
    ck('no accepted programme outcomes or resolved phase transitions',not any(r['programme_outcome_accepted'] or r['resolved_phase_transition_accepted'] for r in trial_reviews))
    ck('zero-enrollment AML trial explicitly rejected',any(r['nct_id']=='NCT01478074' and r['verdict']=='reject_clinical_entry_from_this_trial' for r in trial_reviews))
    ck('all 13 manually read vendor cases have source text',len(reviews)==13)
    dump(D/'verification.json',{'checks':checks,'source_field_observations_checked':examined,
        'distinct_source_records_checked':len(wanted),'manual_trial_reviews':len(trial_reviews),
        'new_scoped_trial_identity_links':len(accepted),'new_programme_outcomes':0,
        'limitations':'Retention/source checks and a bounded exploratory interpretation audit. Not an accuracy estimate for the full universe.'})
    print(json.dumps({'checks':len(checks),'source_fields_verified':examined,'trial_reviews':len(trial_reviews),
        'accepted_trial_identity_links':len(accepted)},indent=2))


if __name__=='__main__':main()
