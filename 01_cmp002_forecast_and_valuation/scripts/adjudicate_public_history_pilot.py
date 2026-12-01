"""Versioned, explicit pilot decisions. These do not certify a whole programme history."""
import collections, json
from pathlib import Path
from reconstruct_public_history_pilot import P, OUT, BASE, CUTOFF, dump, readlines, writelines, date_bounds

records={r['nct_id']:r for r in readlines(OUT/'registry_selected.jsonl.gz')}
products={r['vendor_product_id']:r for r in readlines(BASE/'vendor_products.jsonl.gz')}
manifest=json.loads((OUT/'pilot_manifest.json').read_text())
retrieval={r['vendor_product_id']:r for r in json.loads((OUT/'retrieval_results.json').read_text())}
sample=json.loads((BASE/'validation_sample_40.json').read_text())

# Explicit review decisions grounded in the trial's intervention, population and descriptions.
# Basket eligibility does NOT establish that that indication enrolled on trial start day.
reviews={
 '1022':('scope_and_history_review', ['NCT00154388'], 'Search capped. MDS/PDGFR-rearranged approval scope is narrower than source label. GIST and paediatric later-use records cannot supply the adult MDS development history.'),
 '1219':('no_pair_history_link',[], 'Photofrin hits include oesophageal and oral/head-neck dysplasia; no cervical-dysplasia study identified in this query. The previously rejected 1995 approval remains wrong indication.'),
 '1418':('accepted_specific_trial_links',['NCT01706783','NCT02229851'], 'Adult GHD Phase I and Phase III studies match. Healthy-volunteer and paediatric studies kept separate. These two studies alone do not establish a Phase II transition.'),
 '1834':('scope_and_history_review',[], 'Capped sargramostim search includes supportive treatment, immune adjuncts and unrelated lung conditions. Do not count every cancer study as development of Leukine to treat NSCLC.'),
 '3333':('scope_and_history_review',[], 'Megestrol appears in cancer/cachexia and hormone-treatment studies. Broad solid-tumour label and old originator versus later formulations need scope review; search hits are not independent programmes.'),
 '4841':('accepted_specific_trial_links',['NCT02250170','NCT03158324'], 'OPB-111077 has actual-start Phase I solid-tumour and Phase II refractory-solid-tumour records. Earliest 2012 start lacks an actual/estimated flag. Programme abandonment remains unverified; subtype, sponsor-intent and phase-history review remains.'),
 '6806':('no_query_hits',[], 'Old fixed combination; no tested brand hit does not establish no trials or failure. Do not match every polythiazide or reserpine trial.'),
 '7616':('no_query_hits',[], 'No CYT001-DerQb hit under tested code. A different Cytos vaccine code cannot be substituted without identity evidence.'),
 '9111':('formulation_identity_review',['NCT01881282'], 'Trial describes compound carraghenates cream in haemorrhoids, Phase IV. The source product formulation still needs confirmation; Phase IV is not evidence of a new preapproval transition.'),
 '17726':('no_query_hits',[], 'No tested Cardio-Clean/HMW code match. Catalogue clinical-status assertion remains unverified.'),
 '23490':('formulation_identity_review',[], 'DC-CIK is a treatment class used in many protocols, not a demonstrated unique cell-product identity. Do not merge independent preparations or sponsors.'),
 '27954':('no_query_hits',[], 'Research-family name; no clinical record identified. Preserve nonclinical candidate rather than calling failure.'),
 '30153':('no_query_hits',[], 'No tested CEP3095 hit; not evidence of programme failure.'),
 '30554':('no_query_hits',[], 'DTP-VAX query has no hit. Generic vaccine class omitted deliberately; this is unresolved product identity/coverage, not absence of vaccine trials.'),
 '32918':('accepted_basket_scope_only',['NCT04068597'], 'Inobrodib Phase I/II includes NHL alongside other blood cancers. The overall start does not prove NHL cohort entry. Myeloma Phase III started after cutoff and is a different indication.'),
 '41993':('rejected_wrong_indication',['NCT05614245'], 'E6020 is an adjuvant in a withdrawn coronavirus-vaccine study with no participant enrolled; neither trypanosomiasis entry nor failure is established.'),
 '42187':('retrospective_scope_link_cutoff_review',['NCT06694701'], 'Emapalumab sepsis study identified; sponsor is a research institute and treatment arms are labelled active comparator despite being the target treatment. Latest cached posting is after cutoff; historical ascertainment and commercial intent remain unresolved.'),
 '42617':('no_query_hits',[], 'No product-specific Vi-antigen hit. Broad typhoid-vaccine name omitted to avoid merging unrelated vaccines.'),
 '44156':('accepted_specific_trial_links',['NCT05050942','NCT02299089'], 'CAM2029 NET studies identified. Phase III GEP-NET start is actual; older Phase II has month-only start without actual flag. Acromegaly success cannot be transferred to NET.'),
 '48531':('no_query_hits',[], 'Generic aprepitant deliberately withheld as an identity key for the DRRL-labelled product. Generic-equivalence and formulation identity need confirmation.'),
 '49940':('not_queried_unspecified_identity',[], 'Cancer Research Project (SAK) has no identified molecule; kept in catalogue, outside verified clinical denominator.'),
 '50020':('no_query_hits',[], 'Medi-Jector is a delivery-device/product identity issue. Generic human insulin trials cannot supply a unique drug-development history.'),
 '53141':('no_query_hits',[], 'No Osoprol-TD name hit; unresolved clinical-history coverage.'),
 '55987':('accepted_basket_scope_only',['NCT03058289'], 'INT230-6 basket includes lymphoma, but NHL-specific enrollment and intended cohort need confirmation. PORT1 also retrieves unrelated catheter/other oncology records; those are rejected leads.'),
 '59808':('scope_and_history_review',[], 'Miltefosine produces many leishmaniasis trials across disease forms, territories, formulations and later uses. Originator identity and original FDA disease scope must be separated before transition attribution.'),
 '59986':('no_query_hits',[], 'Neither tested QRX002 nor source alternate QXR002 returns a hit. Do not substitute another drug with a similar code or another indication.'),
 '67955':('accepted_basket_scope_only',['NCT04060342'], 'GB1275 basket explicitly includes oesophageal cancer. Trial terminated for lack of clear benefit, but this does not date oesophageal cohort entry or independently establish an indication-specific programme termination.'),
 '69394':('no_query_hits',[], 'No tested ORV/OST code hit. Preserve aliases and nonclinical classification uncertainty.'),
 '100157':('scope_and_history_review',[], 'Docetaxel search capped at 200 of 3182 records. Originator/generic, experimental/comparator, combinations and oesophageal population require separation. Truncation cannot define a development denominator.'),
 '100319':('no_pair_history_link',[], 'Phentolamine hits do not establish the vague other-dermatoses programme. Same ingredient in ophthalmic, dental or haemodynamic studies cannot be assigned here.'),
 '201594':('not_queried_unspecified_identity',[], 'Research collaboration is not an identified molecule. Retained without invented clinical entry.'),
 '207479':('accepted_basket_scope_only',['NCT05076760'], 'MEM-288 is described as an intratumoral injection; strict full-name equality misses it. NSCLC expansions are explicit, but first basket start cannot date each added cohort.'),
 '208622':('accepted_specific_trial_links',['NCT05193604'], 'Actual-start pancreatic-cancer TQB2858 Phase I trial matches. Sponsor strategy caused trial termination; whole-programme failure and termination date remain separate unresolved questions.'),
 '222697':('accepted_specific_trial_links',['NCT06747923'], 'SB17170 actual-start Phase II IPF study matches. Earlier oncology Phase I and healthy-volunteer PK work are not automatically IPF Phase I entry.'),
 '223107':('rejected_wrong_indication',['NCT06643117','NCT06551064'], 'FYB206 trials concern NSCLC and melanoma, not an oesophageal clinical programme. Pembrolizumab originator trials were withheld. Phase III stopped because sponsor considered further efficacy trial unnecessary, not because biosimilar failed.'),
 '223332':('planned_only_or_basket_ambiguity',['NCT07110363','NCT06404905'], 'Lung-specific BT02 record is not yet recruiting with estimated start. Actual-start solid-tumour basket alone does not establish lung cohort entry. No observed lung phase transition accepted.'),
 '229138':('accepted_specific_trial_links',['NCT05793684'], 'AD816 appears in Period B intervention description, not intervention name. Experimental combination and OSA population match; actual start supports Phase II trial entry only.'),
 '230471':('no_query_hits',[], 'No tested LIS22 hit; preserve unknown history.'),
 '1162791':('no_query_hits',[], 'No exact esaconazole sulfoate hit; do not silently correct to another azole.'),
 '1445533':('no_query_hits',[], 'No tested HX011 hit; no failure inference.')
}

review_rows=[]
for s in sample:
    pid=s['candidate_pair_id'].split('-')[1]
    status,ncts,reason=reviews[pid]
    review_rows.append({'candidate_pair_id':s['candidate_pair_id'],'vendor_product_id':pid,
        'names':s['names'],'indication':s['indication'],'sampling_stratum':s['stratum'],
        'inclusion_probability':s['inclusion_probability'],'design_weight':s['design_weight'],
        'retrieval_status':retrieval[pid]['retrieval_status'],'query_total':retrieval[pid]['total_count'],
        'review_status':status,'reviewed_example_trials':ncts,'reason':reason,
        'complete_programme_history':False,'programme_outcome':'not_adjudicated_in_this_pass',
        'phase_view_ready':False,'entry_view_ready':False})
dump(OUT/'fixed_sample_40_linkage_review.json',review_rows)

# Scope keys are stable and visibly differ from Evaluate's often broader indication labels.
specs=[
 ('1418','adult_GHD','NCT01706783','single_disease','Adults with GHD; experimental somapacitan'),
 ('1418','adult_GHD','NCT02229851','single_disease','Adults with GHD; experimental somapacitan'),
 ('4841','refractory_solid_tumours','NCT02250170','basket','Experimental OPB-111077 in solid tumours'),
 ('4841','refractory_solid_tumours','NCT03158324','basket','Experimental OPB-111077; refractory solid-tumour Phase II'),
 ('208622','pancreatic_cancer','NCT05193604','single_disease','Experimental TQB2858, pancreatic cancer'),
 ('222697','IPF','NCT06747923','single_disease','Experimental SB17170, IPF'),
 ('229138','OSA','NCT05793684','single_disease','AD816 explicitly named in intervention Period B description'),
 ('44156','GEP_NET','NCT05050942','single_disease','Experimental CAM2029 depot, GEP-NET'),
 ('32918','NHL','NCT04068597','basket','NHL explicit within multi-disease haematological basket'),
 ('207479','NSCLC','NCT05076760','basket','NSCLC cohorts explicit; original basket start not cohort start'),
 ('67955','oesophageal_cancer','NCT04060342','basket','Oesophageal cohort eligibility explicit; enrollment date not isolated'),
 ('40839','C9orf72_ALS','NCT03626012','single_disease','BIIB078 experimental; genetically scoped ALS'),
 ('40839','C9orf72_ALS','NCT04288856','extension','Extension trial is not an independent phase success'),
 ('1407','SMA','NCT01494701','single_disease','Nusinersen early SMA study'),
 ('1407','infantile_SMA','NCT02193074','single_disease','ENDEAR infantile SMA scope; not all later age groups'),
 ('62148','Dravet','NCT04442295','single_disease','STK-001 combined-phase study; no separate Phase II start inferred'),
 ('62148','Dravet','NCT04740476','extension','SWALLOWTAIL extension not independent advancement decision'),
 ('62148','Dravet','NCT06872125','single_disease','Experimental zorevunersen pivotal study'),
 ('62681','Angelman','NCT04259281','single_disease','Ultragenyx ASO, not Grace betamethasone'),
 ('62681','Angelman','NCT06617429','single_disease','Pivotal Angelman ASO trial'),
 ('62681','Angelman','NCT06415344','extension','Phase III-labelled extension predates pivotal; exclude as advancement proxy'),
 ('69646','Angelman','NCT05127226','single_disease','ION582 combined-phase study'),
 ('69646','Angelman','NCT06914609','single_disease','Obudanersen REVEAL Phase III'),
 ('200340','Angelman','NCT04428281','single_disease','RO7248824 early Angelman study'),
 ('200340','Angelman','NCT07605429','single_disease','Rugonersen BEACON found in prior cache; current query missed free-name alias')
]
links=[];events=[]
for pid,scope,nct,population,reason in specs:
    r=records[nct];p=r['protocol'];st=p['statusModule'];start=st.get('startDateStruct',{})
    lo,hi=date_bounds(start.get('date'))
    link_id=f'EVPROD-{pid}|{scope}|{nct}'
    link={'link_id':link_id,'vendor_product_id':pid,'programme_scope':scope,'nct_id':nct,
        'decision':'accepted_trial_scope_link','population_type':population,'reason':reason,
        'record_hash':r['record_hash'],'sources':r['sources'],
        'trial_link_does_not_certify_complete_programme_history':True}
    links.append(link)
    if start.get('type')=='ACTUAL' and hi and hi<=CUTOFF and r['selection']=='latest_cached_update_by_cutoff':
        events.append({'event_id':link_id+'|study_entry','event_type':'observed_trial_entry',
            'link_id':link_id,'vendor_product_id':pid,'programme_scope':scope,'nct_id':nct,
            'date':start['date'],'date_lower':lo,'date_upper':hi,'date_meaning':'registry actual study enrollment start',
            'current_phase_labels':p.get('designModule',{}).get('phases',[]),
            'event_scope':population,'disease_cohort_entry_on_this_date_verified':population=='single_disease',
            'first_indication_entry_verified':False,'first_dose_verified':False,
            'historical_phase_at_start_verified':False,'phase_transition_ready':False,
            'evidence_status':'trial_entry_observed; historical phase and complete programme history not certified',
            'record_hash':r['record_hash'],'source_url':'https://clinicaltrials.gov/study/'+nct,
            'source_files':sorted({s['file'] for s in r['sources']})})

rejected=[
 {'vendor_product_id':'62681','nct_id':'NCT05531890','decision':'rejected_wrong_molecule',
  'reason':'Grace Therapeutics oral betamethasone shares GTX-102 code with Ultragenyx Angelman ASO.'},
 {'vendor_product_id':'55987','nct_id':'NCT00516360','decision':'rejected_wrong_molecule',
  'reason':'PORT1 lexical search lead is a neonatal catheter antiseptic study, not INT230-6.'},
 {'vendor_product_id':'55987','nct_id':'NCT01212718','decision':'rejected_wrong_molecule',
  'reason':'PORT1 lexical search lead concerns an unrelated colorectal protocol, not INT230-6.'},
 {'vendor_product_id':'41993','nct_id':'NCT05614245','decision':'rejected_wrong_indication_and_no_exposure',
  'reason':'Coronavirus vaccine adjuvant trial withdrawn before enrollment, not trypanosomiasis.'},
 {'vendor_product_id':'223107','nct_id':'NCT06643117','decision':'rejected_for_oesophageal_programme',
  'reason':'FYB206 NSCLC trial cannot become an oesophageal development sample.'},
 {'vendor_product_id':'223332','nct_id':'NCT07110363','decision':'rejected_as_observed_entry',
  'reason':'Estimated start and not-yet-recruiting status do not establish lung cancer trial entry.'},
 {'vendor_product_id':'32918','nct_id':'NCT07772024','decision':'rejected_after_cutoff_and_wrong_indication',
  'reason':'Myeloma Phase III started November 18, after November 16 cutoff; sampled indication is NHL.'},
 {'vendor_product_id':'1418','nct_id':'NCT01514500','decision':'held_healthy_volunteer_vs_disease_entry',
  'reason':'Healthy-subject study cannot be assigned to all GHD indications merely because condition fields list them.'}
]
for r in rejected:
    if r['nct_id'] in records:r['sources']=records[r['nct_id']]['sources']
dump(OUT/'adjudicated_trial_links.json',links)
dump(OUT/'rejected_and_held_examples.json',rejected)
writelines(OUT/'accepted_trial_entry_events.jsonl.gz',events)

# Independently checked primary sponsor disclosure; registry extension stop reason corroborates scope.
disclosure={'source_url':'https://investors.biogen.com/node/25326','retrieved':'2026-12-01',
 'access_method':'web primary-page extraction; direct HTTP retrieval returned 403',
 'disclosure_date':'2022-03-28','source_locator':'release heading and results paragraph',
 'quote':'the BIIB078 clinical development program will be discontinued, including its ongoing open-label extension study.',
 'paraphrase':'Biogen and Ionis announced the decision to stop BIIB078 after no demonstrated clinical benefit in the C9orf72 ALS Phase I study.',
 'corroborating_nct':'NCT04288856','corroborating_record_hash':records['NCT04288856']['record_hash'],
 'source_independence':'Sponsor press release and sponsor-supplied registry are consistent, not independent experimental evidence.'}
dump(P/'sources/public_history_reconstruction_2026-12-01/disclosures/biib078_primary_review.json',disclosure)
programme_events=[{'event_id':'EVPROD-40839|C9orf72_ALS|discontinuation_announcement',
 'vendor_product_id':'40839','source_candidate_pair_id':'EV-40839-2e6b6359ad95','programme_scope':'C9orf72_ALS',
 'event_type':'programme_discontinuation_announced','decision_date':'2022-03-28',
 'date_meaning':'public announcement date; operational wind-down date not separately identified',
 'phase_at_decision':'PHASE1','phase_evidence':'Sponsor explicitly describes Phase I results and programme discontinuation.',
 'reason':'no demonstrated clinical benefit','approval_outcome_inferred':False,
 'supports_phase1_discontinuation_opportunity':True,'complete_programme_history':False,
 'source_file':'sources/public_history_reconstruction_2026-12-01/disclosures/biib078_primary_review.json',
 'source_url':disclosure['source_url'],'cutoff':CUTOFF}]
writelines(OUT/'adjudicated_programme_events.jsonl.gz',programme_events)

strata=collections.defaultdict(collections.Counter)
for r in review_rows:
    stratum=r['sampling_stratum'].split('|')[0]
    strata[stratum]['sampled']+=1
    strata[stratum]['any_query_hit']+=r['retrieval_status'] in ['complete_hits','page_cap_incomplete']
    strata[stratum][r['retrieval_status']]+=1
summary={'fixed_sample_reviewed':len(review_rows),'review_dispositions':dict(collections.Counter(x['review_status'] for x in review_rows)),
    'query_coverage_by_status_stratum':dict(strata),'accepted_trial_scope_links':len(links),
    'accepted_actual_trial_entry_observations':len(events),'reviewed_rejections_or_holds':len(rejected),
    'programme_discontinuation_announcements_verified':len(programme_events),
    'fully_reconstructed_new_programmes':0,'new_funnel_pos_estimates':0,
    'limitations':['Query-hit rates are retrieval measures, not validated clinical-history completeness.',
    'Stratified equal allocation is not an unweighted population sample. No population accuracy estimate is claimed.',
    'Exact intervention-name equality misses description-only, formulation-suffix and free-base/salt aliases.',
    'Arm role labels are not sufficient alone: emapalumab study labels its target treatment active comparator.',
    'Company disclosure API could not be demonstrated end to end because direct SEC requests returned HTTP 403.',
    'Combined phases and Phase III-labelled extensions cannot automatically create phase transitions.']}
dump(OUT/'pilot_adjudication_summary.json',summary)
print(json.dumps(summary,indent=2))
