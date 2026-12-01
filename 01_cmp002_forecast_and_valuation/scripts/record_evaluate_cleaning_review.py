"""Record the bounded human/assistant catalogue audit and reference-rule crosswalk.

Notes are adjudication inputs, not algorithmic inference. They refer to the
fixed sample selected before review; new source versions require a new audit.
"""
import json
from pathlib import Path
import clean_evaluate_inventory as c

O=c.OUT
BIO='https://go.bio.org/rs/490-EHZ-999/images/ClinicalDevelopmentSuccessRates2011_2020.pdf'
SOG='https://www.fda.gov/drugs/news-events-human-drugs/fda-approves-weekly-therapy-adult-growth-hormone-deficiency'
GLE='https://www.accessdata.fda.gov/scripts/opdlisting/oopd/detailedIndex.cfm?cfgridkey=209105'
PHO='https://www.accessdata.fda.gov/scripts/opdlisting/oopd/detailedIndex.cfm?cfgridkey=035589'
PHOL='https://dailymed.nlm.nih.gov/dailymed/fda/fdaDrugXsl.cfm?setid=5c4841b4-fbc0-4163-8ee1-cb28629cbfbf&type=display'

NOTES={
'EV-7616-71299573dfaa':'Allergy vaccine is a class description, not a unique active ingredient. Keep CYT001-DerQb distinct. General-allergy indication needs scope mapping; abandonment remains vendor-only.',
'EV-59986-5e2603613769':'QRX002 code retained. PTSD is a psychiatry branch; no dated failure or entry inferred from abandoned Phase I.',
'EV-53141-e86f148cbfca':'Osoprol-TD has Phase II and preclinical abandonment listings. Preserve both company rows; do not count two failed programmes or erase clinical exposure signal.',
'EV-48531-ef4c9d802d04':'Aprepitant (DRRL) is not automatically the originator aprepitant path. Generic/reformulation identity review required. Current US nondevelopment is not proof of never having US intent.',
'EV-4841-722ff5aa7a0a':'OPB-111077 broad solid-tumour entry and commercial abandonment unverified. Bounded registry search found later formulation and DLBCL study leads; neither resolves this solid-tumour programme. Full primary registry page returned 403.',
'EV-1834-fbc82faaff50':'Leukine/sargramostim in NSCLC must not inherit any approval in another disease. Clinical history, indication intent and abandonment require confirmation.',
'EV-23490-9dbfb60b6d74':'DC-CIK Cell Therapy Program is a descriptive cell-product identity. Different manufacturing products/cohorts must not be merged by class name; company-sponsored intent needs evidence.',
'EV-208622-b4a5b40c3ab1':'TQB2858 pancreatic programme retained as a failed-status candidate, not a confirmed failure. Need dates and phase episode history.',
'EV-229138-da006c591220':'AD816 has two generic ingredients. Treat combination path separately; neither component approval transfers. OSA is a CNS boundary case, not automatic neurology.',
'EV-222697-b5108a9e4931':'SB17170 IPF Phase II signal retained; neither clinical entry nor rare-disease membership verified by current stage.',
'EV-42187-8d4b7361c668':'Gamifant/emapalumab sepsis is its own programme; do not transfer an approved parent-drug indication to sepsis.',
'EV-59808-f0cfb8108f52':'Miltefosine vendor entity is Phase III and US not in development. Need formulation, sponsor and geography history; originator approval must not automatically attach.',
'EV-32918-06cf81d09f22':'Inobrodib NHL: valid discovery lead; broad lymphoma subtype, FDA intent and first indication exposure still require history.',
'EV-230471-722ff5aa7a0a':'LIS22 code/construct identity and pursued tumour cohorts unresolved. Solid-tumour label cannot be expanded into every cancer.',
'EV-207479-fbc82faaff50':'MEM-288 oncolytic virus requires separate construct/modality review. The gene/RNA technology screen is not exhaustive for engineered oncolytic viruses.',
'EV-223332-59f13aee8ec3':'BT02 lung-cancer record retained. Code alone does not distinguish biosimilar/novel product; subtype and development path remain unknown.',
'EV-50020-51fb019d7178':'Medi-Jector Vision Insulin OTC name suggests a delivery-product/device path. Insulin generic field must not collapse this into first development of insulin. Needs device/formulation evidence.',
'EV-9111-3e82f166781f':'Titanoreine has a three-ingredient formulation and marketed/disposed listings. Disposition is not programme failure; WW marketing is not FDA approval.',
'EV-42617-d6d6b7fac33d':'Typhoid Vi antigen vaccine identity requires construct/formulation specificity; same generic vaccine descriptor is not enough to merge products.',
'EV-30554-cf3ad3c122a1':'Diphtheria-Tetanus-Pertussis Vaccine is a combination with multi-disease use. Do not manufacture distinct independent development paths without evidence.',
'EV-69394-b35201d172b4':'ORV-499 is disposed at Phase I, not explicitly abandoned. Retain unresolved status and seek receiving sponsor; do not recode disposed as failed.',
'EV-67955-68e28fecfcbd':'GB1275 is disposed at Phase II. Search licensing/sponsor history before any failure designation.',
'EV-55987-06cf81d09f22':'INT230-6/PORT1 has active, abandoned and transferred listings. Keep common vendor identity and all statuses; reconcile sponsors. Combination generic and plant-extract category require review.',
'EV-44156-7f771a3466dd':'Oclaiz/CAM2029 has active and abandoned Phase III listings. Formulation-specific history required; do not inherit octreotide approval or declare programme failure from one listing.',
'EV-17726-99d9c6497543':'Cardio-Clean HMW 02Ap has only abandoned preclinical status. Retain in exposure-unknown inventory; do not count as clinical failure.',
'EV-41993-d817f1df48c8':'E6020 trypanosomiasis vaccine/preclinical record retained for scope review, not a clinical denominator.',
'EV-201594-fb428c913062':'BioMarin-Deep Genomics Research Project is a collaboration/project identity, not an identified molecule. Gene/RNA category cannot supply a drug sample.',
'EV-1162791-b820bef81150':'Esaconazole sulfoate is explicitly pre-filing generics. Generic scope-review lane correctly triggered; no clinical exposure assumed.',
'EV-30153-b35201d172b4':'CEP3095 colorectal programme is preclinical-only in snapshot. History needed before clinical inclusion; no failure assigned.',
'EV-1445533-c51588f20d35':'HX011 melanoma is preclinical with nonspecific biotechnology category. Construct identity and clinical entry unknown.',
'EV-49940-722ff5aa7a0a':'Cancer Research Project (SAK) is a project-level label, not established molecule identity. Research abandonment is not Phase I failure.',
'EV-27954-2a8452dd6878':'Neo-tanshinlactones appears to describe a compound family; exact entity needs review. Abandoned preclinical signal not clinical failure.',
'EV-6806-aa031c94ba9b':'Renese-r is a combination with 1963 vendor approval and later withdrawal. Keep approval and withdrawal separate; old approval alone does not make it a new 2010-24 entrant.',
'EV-100319-6af32b9c90cd':'Phentolamine other-dermatoses vendor approval requires exact label/formulation check. Broad indication and old date cannot be assumed a qualifying novel programme.',
'EV-1418-51dedc8f6b43':'FDA confirms Sogroya/somapacitan adult GHD approval on 2020-08-28. Exact disease approval supported; first clinical entry and full phase history still missing.',
'EV-1219-4ae9c2f23f80':'Photofrin cervical-dysplasia row carries 1995-12-27 FDA date. FDA identifies that date with esophageal cancer; label reviewed does not list cervical dysplasia. Reject this date as evidence of cervical-dysplasia approval; do not infer programme failure.',
'EV-223107-68e28fecfcbd':'FYB206 oesophageal row says Filed and gives FDA date 2027-09-30, after the snapshot. Quarantine as nonhistorical date claim. Biosimilar/originator linkage still requires source evidence.',
'EV-3333-722ff5aa7a0a':'Megace broad solid-tumour row requires labelled indication refinement. 1971 vendor date is not evidence of approval for every solid tumour or recent entry.',
'EV-1022-8e25357258ac':'FDA confirms Gleevec 2006-10-19 approval specifically for adult MDS/MPD with PDGFR rearrangements. Refine broad MDS label; do not generalize success to all MDS.',
'EV-100157-68e28fecfcbd':'Docetaxel oesophageal record aggregates 25 company rows, two FDA dates and abandoned-approved/marketed/transferred statuses. Generic-product approvals and indication-specific approval must be separated; raw listing count is not programme count.',
}

def save(name,obj): (O/name).write_text(json.dumps(obj,indent=2,ensure_ascii=False)+'\n')

def main():
    sample=json.loads((O/'validation_sample_40.json').read_text())
    assert set(NOTES)=={x['candidate_pair_id'] for x in sample}
    evidence={
        'EV-1418-51dedc8f6b43':{'decision':'indication_approval_date_corroborated','event_date':'2020-08-28','approved_scope':'Adults with growth hormone deficiency','sources':[SOG]},
        'EV-1219-4ae9c2f23f80':{'decision':'reject_vendor_date_as_proof_of_this_indication_approval','event_date_rejected_for_pair':'1995-12-27','approved_scope_on_that_date':'Obstructing esophageal cancer; not cervical dysplasia','sources':[PHO,PHOL]},
        'EV-1022-8e25357258ac':{'decision':'date_corroborated_but_label_requires_genotype_refinement','event_date':'2006-10-19','approved_scope':'Adult MDS/MPD associated with PDGFR gene rearrangements','sources':[GLE]},
        'EV-4841-722ff5aa7a0a':{'decision':'abandonment_not_independently_verified','sources':['https://jrct.mhlw.go.jp/latest-detail/jRCT2071230033','https://jrct.mhlw.go.jp/latest-detail/jRCT2080224718'],'access':'Search excerpts only; full first record returned 403. Do not promote to verified phase/event.'},
    }
    reviews=[]
    for s in sample:
        k=s['candidate_pair_id']
        reviews.append({'candidate_pair_id':k,'review_date':'2026-12-01','stratum':s['stratum'],
            'selection_probability':s['inclusion_probability'],'design_weight':s['design_weight'],
            'source_rows':s['source_rows'],'review_scope':'Catalogue identity/scope/status/date triage; not full programme history',
            'finding':NOTES[k], 'primary_source_check':evidence.get(k),
            'clinical_entry_verified':False,'complete_phase_history_verified':False,
            'rare_status_verified':False,'eligible_for_pos':False})
    save('validation_sample_40_review.json',reviews)
    save('bounded_source_adjudications.json',{'retrieved':'2026-12-01','records':evidence,
        'sampling':'Primary-source checks targeted within the preselected 40, not a new representative outcome sample.',
        'sources_independent_of_vendor':True,'can_estimate_overall_error_rate':False,
        'events_promoted_to_analysis':0,'reason':'No complete eligible programme identities/histories or representative event denominator yet.'})
    crosswalk=[
        ('Sample unit','30','explicit','Drug-indication development paths; lead and nonlead','Candidate vendor pairs retained until programme identity verified','Vendor product ID is not assumed molecule ID'),
        ('Registration scope','5-6','explicit','Company-sponsored FDA-registration development','Separate FDA intent and sponsor fields; unknown until evidence','WW inventory is broader; current US nondevelopment is not historical exclusion'),
        ('Investigator studies','5','explicit','Investigator-sponsored studies excluded','Separate academic continuation from company programme status','Do not rescue commercially abandoned drug based only on investigator trial'),
        ('Combinations','5','explicit','Combinations with other investigational drugs excluded','Combination ingredients/path tagged for review','Fixed-dose products and combinations of approved drugs require explicit path rule'),
        ('Generics/biosimilars','30','explicit','Generics excluded; biosimilars included','Generic status signal routed to review; biosimilar distinction retained','CMP-novelty sensitivity may exclude biosimilars, separately labelled'),
        ('Event calendar','30-31','explicit','Dated advancement/suspension during reference window','Preserve 2011-01-01 to 2020-11-30 reference view','No entry-date restriction imposed on calendar-event view'),
        ('Outcome evidence','30-31','explicit','Curated histories from disclosures/company communication','Vendor snapshot stored as claims; observed dated events required','No unsourced phase reconstruction or no-news failure assumption'),
        ('Rare definition','13','explicit','US or EU rarity threshold; reported rare comparison excludes oncology','US-primary and US-or-EU classifications separate; all-rare then nononcology nested layers','Not all orphan drug indications rare; no broad-to-subtype propagation'),
        ('Missing failed transitions','26','explicit','Capture of failures affects estimated rates','Retain failed/unknown candidates and report missingness','Incomplete histories cannot justify restricting to well-documented successes'),
        ('Predictive imputation','Part II','explicit_scope_distinction','Predictive feature imputation is separate from Part I historical calculations','No imputed approvals or suspensions','No transplant of machine-learning imputation to outcome ledger'),
        ('Molecule deduplication','30-31','unspecified_in_published_detail','No executable entity-resolution rules provided','Exact aliases generate review groups; no fuzzy automatic merge','Our versioned identity policy, not BIO replication'),
        ('Restarts, retries, combined phases','30-31','not_exhaustively_specified','Published transition categories do not resolve all edge cases','Keep observed events/episodes separate; adjudicate before rates','Detailed episode policy to finalize against history pilot before calculation'),
        ('CNS/psychiatry/Alzheimer branch','7-10,27','partly_explicit','Neurology and psychiatry are separate; no Alzheimer-excluded rate supplied','Draft label taxonomy and separate all-CNS branch','Not a validated reproduction of BIO taxonomy; Alzheimer attribution untested'),
    ]
    save('bio_rule_crosswalk.json',[dict(zip(['rule','source_pages','documentation','reference_method','our_implementation','departure_or_sensitivity'],r),source_url=BIO) for r in crosswalk])
    save('milestone_status.json',{'date':'2026-12-01','full_catalogue_mechanical_pass':'complete and reconciled',
        'fixed_sample_catalogue_triage':40,'regression_sample_preserved':24,
        'primary_checks':{'date_confirmed_exact_scope':1,'date_confirmed_narrower_scope':1,'wrong_indication_date_rejected':1,'failed_status_inconclusive_search':1},
        'indication_source_labels_preserved':853,'draft_neurology_related_label_assignments':144,
        'unreviewed_other_labels':709,'prevalence_classification':'not completed',
        'canonical_molecule_programme_adjudication':'not completed','historical_event_enrichment':'not completed',
        'new_pos_calculation':'not supported','vendor_access':'Evaluate redirected to password login on 2026-12-01; no history-field catalogue inspected this turn',
        'next_action':'After sign-in, test a small dated programme-history export across approved, abandoned, active and unknown candidates; then adjudicate phase episodes and eligibility before scaling.'})
    print('Saved 40 catalogue reviews, bounded evidence, BIO crosswalk and milestone status.')

if __name__=='__main__':main()
