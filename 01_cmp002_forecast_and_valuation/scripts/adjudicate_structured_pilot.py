"""Explicit review of every new-link sample pair and full-inventory overlays."""
import collections, gzip, hashlib, json
from structured_resolution_pilot import P,D,S,BASE,readlines,writelines,dump

# One reviewed, deterministically selected trial per new-link pair. These are
# not reviews of all 1,159 references and not a representative accuracy estimate.
NOTES={
'37933':('wrong_product_scope','Lilly basal-insulin trial does not identify Oramed oral ORMD-0801.'),
'227683':('wrong_product_scope','Novartis secukinumab trial cannot be assigned to BR201 from a shared generic name.'),
'36477':('confirmed_trial_identity','MSTT1041A asthma/COPD antibody is the named experimental intervention in a COPD trial; academic lead retained as such, not an industry transition.'),
'61175':('formulation_unresolved','Trial describes semisolid danazol from Lumara, but the vendor record is Viramal VML-0501. Similar route does not establish the same development programme.'),
'142':('wrong_intervention_role','Study develops K-757 in healthy overweight volunteers; no evidence that this is Januvia obesity development.'),
'221623':('confirmed_trial_identity','SHR-1210 is the differentiating experimental agent added to chemotherapy; phase III, 596 actual enrollment. Combination design does not by itself disqualify drug development evidence.'),
'1495':('no_clinical_exposure','Academic combination trial reports zero actual enrollment. It cannot establish copanlisib clinical entry or a programme failure.'),
'8611':('confirmed_trial_identity','BIBF1120 is explicitly studied in recurrent glioblastoma. Academic study, legacy month-only start and missing arm metadata retained; no commercial transition inferred.'),
'35721':('confirmed_trial_identity','Full intervention and summary identify ZK811752/BAY86-5047, placebo-controlled endometriosis phase II with 110 actual enrollment. Date is 2005-02, before inception window.'),
'389':('wrong_product_scope','LAS41008 formulation is not established as the Tecfidera programme; shared dimethyl fumarate is insufficient.'),
'18057':('confirmed_trial_identity_corrected_crosswalk','Trial identifies Altor c264scTCR-IL2/ALT-801, matching N-801 vendor sponsor/mechanism. ChEMBL pemvidutide parent link is wrong. Combined I/II with six actual enrollment is not two transitions.'),
'61663':('wrong_molecule_parent_rollup','ChEMBL parent of deuterated CTP-692 rolls up to D-serine; this selected trial studies undeuterated D-serine. Do not inherit its history.'),
'8556':('wrong_product_scope','Originator MabThera phase IV activity does not establish BI 695500 biosimilar development.'),
'34702':('indication_scope_unresolved','Esophageal squamous cancer is more specific than generic squamous-cell carcinoma vendor label; academic combination trial cannot resolve its regulatory indication scope.'),
'1235':('postapproval_or_formulation','Phase IV extended-release zileuton activity; no new preapproval phase transition accepted for Zyflo.'),
'100861':('wrong_intervention_role','Cilostazol 100mg BID is the active comparator; K-134 is the experimental molecule.'),
'26467':('wrong_intervention_role','Glycerine is the active comparator to docusate/sorbitol; no Bioglicerol development event.'),
'2419':('wrong_intervention_role','Levocetirizine/Xyzall is the active comparator; bilastine is the experimental treatment.'),
'58724':('formulation_unresolved','NexMed nail-lacquer trial and topical Lamisil product cannot be conflated via terbinafine.'),
'57852':('confirmed_trial_identity','Janssen trial explicitly studies teclistamab in myeloma combinations. Retain regimen context; this is not proof of a new molecule-indication phase advancement.'),
'1961':('wrong_product_scope','Lilly basal-insulin trial is not MannKind inhaled Afrezza development.'),
'100494':('postapproval_or_formulation','MT-1186 oral edaravone extension is authentic ingredient evidence, but route/regimen and prior approval prevent treating it as original entry.'),
'1433455':('wrong_product_scope','Obinutuzumab/rituximab chemo trial is not identified as BendaReady formulation development; backbone exposure is insufficient.'),
'916':('postapproval_or_formulation','Full trial description confirms niraparib despite intervention spelling; China maintenance trial follows original US approval and cannot supply original entry.'),
'27063':('wrong_intervention_role','Metformin is a comparator/background in dapagliflozin development; not a Predial transition.'),
'16420':('wrong_product_scope','Docetaxel background in an itacitinib trial does not identify the Docecal formulation programme.'),
'61158':('formulation_unresolved','CSPC liposomal irinotecan trial does not establish identity with the vendor Nanotecan product.'),
'1343930':('wrong_product_scope','Genentech original trastuzumab emtansine trial cannot establish modified Accum-Kadcyla construct history.'),
'35472':('wrong_product_scope','Rituximab backbone in an ibrutinib trial cannot identify the MYCNX product.'),
'1458568':('wrong_product_scope','Sanofi dupilumab history cannot be inherited by a separate 9MW4113 programme.'),
'9928':('wrong_intervention_role','Famotidine is the active comparator in a lafutidine trial; not a Fluxid phase advancement.'),
'25224':('wrong_product_scope','Janssen phase IV paliperidone ER activity does not identify DLP-115 development.'),
'24045':('wrong_product_scope','A liver-cancer embolization regimen does not identify BCL-101-specific development.'),
'100136':('postapproval_or_formulation','Jazz Xyrem trial does not establish entry of each generic sodium-oxybate vendor listing; it also follows original approval.'),
'1291126':('wrong_product_scope','Eisai eribulin/PEGPH20 trial does not establish Ounalin product identity.'),
'1326576':('wrong_product_scope','Tanabe MP-214 oral history does not establish Foresee FP-017/FP-018 cariprazine product development.'),
'100585':('postapproval_or_formulation','Pfizer sildenafil phase IV exposure is not a new generic product programme transition.'),
'14882':('formulation_unresolved','Faes trial gives estimated start/enrollment and no Salofalk-specific identity; not a dated exposed clinical cohort.'),
'7453':('wrong_product_scope','TD0025/Rocket1h trial does not identify Nasal sildenafil development.'),
'66570':('wrong_product_scope','Genentech trastuzumab/T-DM1 trial cannot establish EG12014/Herwenda biosimilar history.'),
'61874':('confirmed_trial_identity','BAT2206/Bio-Thera is explicitly experimental against Stelara in psoriasis: actual start 2021-07-06, 556 actual enrollment, phase III. Keep biosimilar sensitivity separate.'),
'5827':('confirmed_trial_identity','AC0010/ACEA trial explicitly treats NSCLC; phase I, seven actual enrollment. Repeat PK study is not proven first-ever entry.'),
'5784':('confirmed_trial_identity','PF-06291874/Pfizer is experimental monotherapy for type2 diabetes; phase II, actual enrollment172, month-only start2014-08. Preserve date precision.'),
'27209':('wrong_product_scope','Genentech originator trastuzumab history cannot establish GNR-027 biosimilar development.'),
'67716':('wrong_intervention_role','Methotrexate is within a transplant/GVHD regimen across many malignancies; no CML-specific methotrexate programme inferred.'),
'202754':('wrong_product_scope','Academic oxytocin study does not establish the specific TNX-2900 formulation programme.'),
'67697':('wrong_product_scope','Temozolomide backbone in neuroblastoma chemoimmunotherapy does not identify Kizfizo formulation development.'),
'4949':('confirmed_trial_identity','Amatuximab is added to the same pemetrexed/cisplatin backbone in experimental versus placebo arms: phaseII,124actual enrollment. Business-reason trial termination remains trial-scoped.'),
'1407':('postapproval_or_formulation','Biogen nusinersen higher-dose extension is authentic activity after initial approval; no new PhaseIII transition in original programme.'),
'202218':('confirmed_trial_identity','DSP-0390/Sumitomo in high-grade glioma is a relevant subtype link. Actual start exists, but enrollment39 is estimated; no actual exposed count or programme outcome assigned.'),
'223107':('wrong_product_scope','Merck pembrolizumab combination trial cannot establish FYB206 biosimilar development.'),
}

def main():
    packet=json.loads((D/'manual_review_packet.json').read_text());assert len(packet)==len(NOTES)==51
    reviews=[];accepted=[]
    for x in packet:
        z=x['selected_link'];pid=z['vendor_product_id'];l=z['link'];verdict,note=NOTES[pid]
        confirmed=verdict.startswith('confirmed_trial_identity')
        rr={'candidate_pair_id':x['candidate_pair_id'],'vendor_product_id':pid,'names':x['product'],'indication':x['indication'],'split':x['split'],
            'nct_id':l['nct_id'],'source_url':'https://clinicaltrials.gov/study/'+l['nct_id'],
            'verdict':verdict,'reason':note,'confirmed_new_trial_identity_link':confirmed,'programme_outcome_accepted':False,
            'phase_transition_accepted':False,'other_references_for_this_pair_reviewed':False}
        reviews.append(rr)
        if confirmed:accepted.append(dict(rr,phases=l['phases'],start=l['start'],enrollment=l['enrollment'],overall_trial_status=l['status'],why_stopped=l['why_stopped'],evidence_scope='scoped registry observation; not programme outcome or first-ever entry'))
    dump(D/'manual_link_reviews.json',reviews);dump(D/'accepted_trial_identity_links.json',accepted)
    corrections=[
      {'id':'IDENT-KPG121','vendor_product_id':'63957','action':'quarantine generic lenalidomide and history inferred through it','basis':'NCI calls KPG-121 a lenalidomide analog; sponsor describes its own CRL4-CRBN modulator. An analog is a distinct molecule.','source_ids':['kpg121_nci','kpg121_company'],'confirmed_wrong_merge':True},
      {'id':'IDENT-ALT801','vendor_product_id':'18057','action':'reject CHEMBL5095142 pemvidutide parent link; keep Altor IL2 fusion trial identity','basis':'NCT01670994 describes Altor c264scTCR-IL2; NCI/published first-in-human paper confirm IL2/TCR fusion. ALT-801 reused by pemvidutide; research code alone is not globally unique.','source_ids':['alt801_nci','alt801_paper'],'confirmed_wrong_merge':True},
      {'id':'IDENT-YH12852','vendor_product_id':'15805','action':'quarantine vendor generic revaprazan and history inferred through it pending molecular reconciliation','basis':'Company-hosted filing identifies YH12852/PCS12852 as a selective 5HT4 agonist. Vendor record also mixes potassium ATPase mechanism with 5HT4. No direct PCS12852/YH12852 synonym supports the ChEMBL revaprazan hit.','source_ids':['yh12852_company'],'confirmed_wrong_merge':False,'classification':'identity contradiction; do not claim fully reconciled chemical identity'},
      {'id':'IDENT-CTP692','vendor_product_id':'61663','action':'retain CHEMBL4650463 molecular identity; prohibit automatic history inheritance from parent CHEMBL285123','basis':'Vendor deuterated D-serine/CTP-692 matches ChEMBL DEUTARSERINE, but parent rollup supplies ordinary D-serine studies. Selected NCT00322023 lists undeuterated D-serine. Isotope-specific development remains separate.','source_ids':['chembl molecule CHEMBL4650463','NCT00322023'],'confirmed_wrong_merge':True},
    ]
    dump(D/'identity_corrections.json',corrections)
    mappings={r['vendor_product_id']:r for r in readlines(D/'chembl_product_candidates.jsonl.gz')}
    diseases={r['indication_id']:r for r in json.loads((D/'disease_mesh_candidates.json').read_text())}
    corr={r['vendor_product_id']:r for r in corrections};trialmap=collections.defaultdict(list)
    for a in accepted:trialmap[a['candidate_pair_id']].append(a['nct_id'])
    counts=collections.Counter();sample_records={x['record']['candidate_pair_id']:x for x in json.loads((D/'fixed_sample.json').read_text())['records']}
    def enriched():
        for r in readlines(BASE/'full_inventory_history_master.jsonl.gz'):
            pid=r['vendor_product_id'];m=mappings[pid];di=diseases[r['indication_id']];cor=corr.get(pid)
            rr=dict(r,structured_enrichment={'chembl_parent_candidates':m['parent_candidates'],'chembl_match_status':m['status'],'mesh_candidates':di['mesh_ids'],
                'identity_correction_id':cor['id'] if cor else None,'canonical_identity_accepted':False,'validated_additional_trial_ids':trialmap[r['candidate_pair_id']],
                'raw_prior_values_preserved':True,'programme_outcome_changed':False,'pooled_phase_history_allowed':False})
            counts['all_candidates']+=1;counts['with_chembl_candidates']+=bool(m['parent_candidates']);counts['with_mesh_candidates']+=bool(di['mesh_ids']);counts['affected_by_identity_correction']+=bool(cor)
            yield rr
    writelines(D/'enriched_full_inventory.jsonl.gz',enriched())
    assert counts['all_candidates']==199342
    # Each sampled record receives a disposition, including all no-new-link cases.
    bysample={r['candidate_pair_id']:r for r in reviews};dispositions=[]
    for cid,x in sample_records.items():
        dispositions.append({'candidate_pair_id':cid,'split':x['split'],'status_claim_stratum':x['stratum'][0],
            'disposition':bysample[cid]['verdict'] if cid in bysample else 'no_additional_trial_link_candidate',
            'confirmed_new_trial_identity_link':bysample.get(cid,{}).get('confirmed_new_trial_identity_link',False),
            'status_changed':False})
    dump(D/'all_sample_dispositions.json',dispositions)
    summary={'full_inventory':dict(counts),'sample_n':160,'pairs_with_new_link_candidates_reviewed':51,'new_trial_identity_links_confirmed':len(accepted),'selected_links_not_accepted':51-len(accepted),
        'verdict_counts':dict(collections.Counter(r['verdict'] for r in reviews)),
        'confirmed_by_split':dict(collections.Counter(r['split'] for r in accepted)),
        'new_approved_or_failed_programmes':0,'new_phase_transitions':0,'new_pos_estimate':None,
        'interpretation':'51 selected links reviewed, one for every sample pair with additional candidates. Counts do not validate all1159 links or estimate global precision.160 includes128stratified records plus32controls. Holdout review was exploratory after development, not a completed independent accuracy validation. Outcome uncertainty remains.'}
    dump(D/'adjudication_summary.json',summary);print(json.dumps(summary,indent=2))

if __name__=='__main__':main()
