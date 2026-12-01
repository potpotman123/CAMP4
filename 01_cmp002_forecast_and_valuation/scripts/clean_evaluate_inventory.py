"""Reversible first-pass catalogue cleaning. No clinical histories or PoS imputed.

Python stdlib only. Run from any directory. Frozen input/output versions in RULES.
Outputs are candidate entities, not adjudicated development programmes.
"""
import collections
import csv
import datetime as dt
import gzip
import hashlib
import json
import re
import unicodedata
from contextlib import contextmanager
from pathlib import Path

P = Path(__file__).resolve().parents[1]
SRC = P / 'sources/evaluate_expansion_2026-11-19/all_status_all_indications.csv.gz'
OLD = P / 'data/pos_all_drugs_expansion'
OUT = P / 'data/evaluate_cleaning_2026-12-01'
RULES = {
    'version': '2026-12-01.1', 'source_snapshot': '2026-11-19',
    'planned_outcome_cutoff': '2026-11-16', 'execution_date': '2026-12-01',
    'source_sha256': 'ff40304dae2096e2295a1c70e172cdb9dd532900ffc35a93513859dd68e0dddd',
    'normalization': 'Unicode NFKC, whitespace collapse and casefold for lookup only; punctuation, salts, formulation and raw text retained.',
    'identity': 'Same vendor unique-product ID is a vendor entity, not verified molecular equivalence. Cross-ID exact aliases generate review groups, never automatic merges.',
    'indications': 'One stable ID per source label. No ontology collapse or broad-to-subtype expansion. Draft label taxonomy is separate from reviewed disease membership.',
    'status': 'Preserve stage and company disposition on separate axes. No phase-transition or programme failure inferred from cross-sectional status.',
    'dates': 'Parse ISO strings, preserve comments, retain conflicts. Product approval and product IND cannot establish indication entry/approval. Parsed precision is not verified precision.',
    'rare': 'US-primary and BIO-US-or-EU fields remain null pending disease-specific evidence; orphan designation is not propagated between indications.',
    'modality': 'Technology is a vendor signal; DNA/RNA does not establish ASO, and ASO does not establish intrathecal route.',
    'CNS': 'Draft CNS includes brain/spinal cord, motor-neuron ALS/SMA, selected neurodevelopmental/neurodegenerative disorders. Peripheral muscle/nerve diseases, psychiatry and CNS oncology have explicit separate sensitivities. Unmapped labels remain unreviewed.',
    'exclusion': 'No records deleted. Diagnostic/generic/reformulation/preclinical flags route review and are not confirmed scientific exclusions.',
    'phase_view': 'Requires canonical programme, scope, dated observed transition and phase episode. 2011-01-01 to 2020-11-30 reference window; contemporary window requires separate declaration.',
    'entry_view': 'Requires indication-specific clinical entry, scope and outcome ascertainment. 2010-2024 primary entry window; newer entrants separate. No ten-year inactivity failure assumption.',
    'validation_sample': 'Freeze four hash-ranked candidates in each of five status-evidence x two oncology-signal strata (40 total). Seed 20261201-cleaning-audit. Catalogue audit only until histories checked. Preserve prior 24 as regression set.',
    'external_collection_stop': 'No mass name queries. Check vendor history access and use a bounded diverse pilot before scaling. Ask before materially expensive collection.',
}

def norm(s):
    return ' '.join(unicodedata.normalize('NFKC', s).split()).casefold()

def sid(prefix, value):
    return prefix + hashlib.sha256(value.encode()).hexdigest()[:16]

def present(s):
    return s not in ('', '-')

def dump(name, obj):
    (OUT/name).write_text(json.dumps(obj, indent=2, ensure_ascii=False)+'\n')

@contextmanager
def writer(name):
    with (OUT/name).open('wb') as f:
        with gzip.GzipFile(filename='', mode='wb', fileobj=f, mtime=0) as z:
            yield lambda obj: z.write((json.dumps(obj, ensure_ascii=False, separators=(',', ':'))+'\n').encode())

def read_lines(path):
    with gzip.open(path, 'rt') as f:
        for line in f:
            yield json.loads(line)

def parse_status(raw):
    if not present(raw):
        return {'disposition': 'missing', 'stage': None, 'clinical_or_market_signal': False}
    if raw == 'Not in Development (USA)':
        return {'disposition': 'not_in_development_usa', 'stage': None, 'clinical_or_market_signal': False}
    disposition, stage = 'current_listing', raw
    for prefix, disposition_name in [('Transferred (M&A)', 'transferred'), ('Disposed', 'disposed'), ('Abandoned', 'abandoned'), ('Suspended', 'suspended')]:
        if raw.startswith(prefix+' - '):
            disposition, stage = disposition_name, raw[len(prefix)+3:]
            break
    assert stage in {'Phase I','Phase II','Phase III','Filed','Approved','Marketed','Withdrawn','Pre-clinical','Research project','Pre-filing (generics)','Unclassified'}, raw
    return {'disposition': disposition, 'stage': stage,
            'clinical_or_market_signal': stage in {'Phase I','Phase II','Phase III','Filed','Approved','Marketed','Withdrawn'}}

def split_set(s):
    return {x.strip() for x in s.split('|') if x.strip()}

# These explicit source-label assignments are analyst screening judgments, not
# an independently validated BIO/ontology crosswalk or rarity classification.
CNS_GROUPS = {
    'alzheimers': "Alzheimer's disease",
    'other_neurodegenerative': "Dementia, Lewy body|Dementia, cerebrovascular|Dementia, frontotemporal|Dementia, senile|Huntington's disease|Parkinson's disease|Progressive supranuclear palsy|Transmissible spongiform encephalopathies/Prion disease",
    'motor_neuron': 'Amyotrophic lateral sclerosis (ALS)|Spinal muscular atrophy',
    'epilepsy_neurodevelopmental': "Angelman syndrome|Autism spectrum disorders (ASD)|Cerebral palsy|Cockayne syndrome|Down syndrome|Dravet syndrome (epilepsy)|Dyslexia|Epilepsy, general|Foetal alcohol syndrome|Fragile X syndrome|Lennox-Gastaut syndrome (epilepsy)|Lesch-Nyhan syndrome|Prader-Willi syndrome|Rett syndrome|Seizures, general|Tuberous sclerosis",
    'neuroinflammatory': 'Multiple sclerosis (MS) unspecified|Multiple sclerosis (symptoms)|Neuromyelitis optica (NMO)|Primary-Progressive MS (PPMS)|Relapsing-Remitting MS (RRMS)|Secondary-Progressive MS (SPMS)|Transverse myelitis, acute',
    'headache_migraine': 'Cluster headaches|Migraine',
    'cerebrovascular_injury': 'Cerebral embolism|Cerebral oedema|Spinal cord injury|Stroke, acute|Subarachnoid haemorrhage|Transient ischaemic attacks (TIAs)|Traumatic brain injury',
    'neurogenetic_metabolic': "Batten disease|Cerebrotendinous xanthomatosis (CTX)|Friedreich's ataxia|Krabbe's disease/Globoid cell leukodystrophy (GLD)|Metachromatic leukodystrophy|Mitochondrial encephalopathy, lactic acidosis, and stroke-like episodes (MELAS)|Sanfilippo syndrome (Mucopolysaccharidosis III or MPS III)|Spinocerebellar ataxia|Tay-Sachs & Sandhoff's disease",
    'other_cns': "Amnesia|Cervical dystonia|Essential tremor|Hepatic encephalopathy|Mild cognitive impairment|Muscle spasticity|Narcolepsy|Progressive multifocal leukoencephalopathy (PML)|Restless legs syndrome|Stiff person syndrome|Subacute sclerosing panencephalitis (SSPE)|Tardive dyskinesia|Tourette's syndrome",
}
PSYCH = split_set('Alcohol dependence|Anorexia nervosa|Attention deficit disorder/hyperactivity (ADD/ADHD)|Binge eating disorder|Bipolar disorder|Bulimia nervosa|Cocaine addiction|Depression|Generalised anxiety|Hypomania|Impulse control disorders|Obsessive compulsive disorders (OCDs)|Opioid addiction|Other psychoses|Panic attacks|Phobias|Post-traumatic stress disorder|Psychosis, acute|Schizophrenia|Smoking cessation|Social anxiety disorder')
PERIPHERAL = split_set('Becker muscular dystrophy|Carpal tunnel syndrome|Charcot-Marie-Tooth disease|Chronic inflammatory demyelinating polyneuropathy (CIDP)|Diabetic neuropathy|Duchenne muscular dystrophy|Facioscapulohumeral muscular dystrophy (FSHD)|Guillain-Barré syndrome|Inclusion body myositis|Lambert-Eaton myasthenic syndrome|Limb-girdle muscular dystrophy|Multifocal motor neuropathy (MMN)|Muscular dystrophy|Myasthenia gravis|Myotonic dystrophy|Peripheral neuropathy|Post-herpetic neuralgia')
BOUNDARY = split_set("Agitation|Blepharospasm|Circadian rhythm sleep disorders|DiGeorge syndrome|Hunter syndrome (Mucopolysaccharidosis II or MPS II)|Hurler's syndrome (Mucopolysaccharidosis I or MPS I)|Insomnia|Leber's hereditary optic neuropathy|Meningitis|Meningitis, cryptococcal AIDS related|Meningitis, viral|Mitochondrial disease|Mitochondrial oxidative phosphorylation disorders|Neurogenic bladder|Niemann-Pick disease|Obstructive sleep apnoea (OSA)|Optic neuritis|Other neurological indications|Other sleep disorders|Other lysosomal storage disorders|Spinal stenosis|Stroke prophylaxis, general|Stroke prophylaxis, secondary to acute coronary syndrome (ACS)|Stroke prophylaxis, secondary to atrial fibrillation (AF)|Tinnitus|Vertigo|Ménière's disease")
CNS_ONCO = split_set('Brain cancer|Brain metastases|Glioblastoma multiforme|Glioma|Neoplastic meningitis')
ONCO_RE = re.compile(r'cancer|carcinoma|tumou?r|leukaemia|lymphoma|myeloma|melanoma|sarcoma|glioma|glioblastoma|neuroblastoma|retinoblastoma|malignan|myelodysplastic|myelofibrosis|polycythaemia vera|macroglobulin', re.I)
DIAG_LABELS = split_set('MRI investigations|Myocardial perfusion imaging (MPI)|Nuclear imaging|Other imaging|Ultrasound procedures|X-Ray procedures')

def label_record(label, count):
    group, cns, domain, mapped = None, None, 'unreviewed_other', False
    for g, labels in CNS_GROUPS.items():
        if label in split_set(labels):
            group, cns, domain, mapped = g, True, 'cns', True
    if label in PSYCH: group, cns, domain, mapped = 'psychiatry', False, 'psychiatry', True
    if label in PERIPHERAL: group, cns, domain, mapped = 'peripheral_neuromuscular', False, 'peripheral', True
    if label in BOUNDARY or label.startswith('Pain,'): group, cns, domain, mapped = 'boundary_review', None, 'boundary', True
    if label in CNS_ONCO: group, cns, domain, mapped = 'cns_oncology', False, 'oncology', True
    onco = bool(ONCO_RE.search(label))
    broad = label == 'Undisclosed' or bool(re.search(r'general|other|unspecified|solid tumour|muscular dystrophy$', label, re.I))
    return {'indication_id': sid('IND-', label), 'vendor_label': label, 'normalized_label': norm(label),
        'candidate_pair_count': count, 'canonical_disease_id': None, 'disease_identity_review': 'source_label_retained',
        'draft_domain': domain, 'draft_neurology_group': group, 'draft_cns': cns,
        'draft_taxonomy_rule': 'explicit_label_set_v1' if mapped else 'not_reviewed',
        'oncology_text_signal': onco, 'oncology_confirmed': None,
        'diagnostic_label_signal': label in DIAG_LABELS, 'broad_or_undisclosed_signal': broad,
        'rare_us': None, 'rare_bio_us_or_eu': None, 'rarity_evidence': [],
        'subtype_or_programme_review_required': broad or domain in {'boundary','oncology'},
        'classification_status': 'draft_label_screen; programme and prevalence adjudication pending'}

def stage_stratum(p):
    if p['fda_indication_dates']: return 'vendor_indication_approval_date'
    if p['active_abandoned_disagreement']: return 'disputed_or_other_clinical'
    if p['active_clinical_signal']: return 'active_clinical_no_approval_date'
    if p['abandoned_clinical_signal']: return 'abandoned_clinical_no_approval_date'
    if p['clinical_stage_signal']: return 'disputed_or_other_clinical'
    return 'no_clinical_status_signal'

def main():
    OUT.mkdir(exist_ok=True)
    digest=hashlib.sha256()
    with gzip.open(SRC,'rb') as f:
        for b in iter(lambda:f.read(1<<20),b''): digest.update(b)
    assert digest.hexdigest()==RULES['source_sha256'], 'Source changed'
    pairs={r['candidate_pair_id']:r for r in read_lines(OLD/'candidate_pairs.jsonl.gz')}
    by_key={(r['vendor_product_id'],r['vendor_indication']):r for r in pairs.values()}
    labels=json.loads((OLD/'indication_labels.json').read_text())
    indications={k:label_record(k,v) for k,v in sorted(labels.items())}
    dump('rules.json', RULES)
    dump('indication_crosswalk.json', list(indications.values()))
    products={}
    # Accumulate sparse product-level aliases; do not cross-merge vendor IDs.
    for p in pairs.values():
        pid=p['vendor_product_id']
        x=products.setdefault(pid, {k:set() for k in ['names','generic_names','research_codes','technologies','mechanisms','companies','listing_ids']})
        for k in ['names','generic_names','technologies','mechanisms']: x[k].update(p[k])
        for expression in p['research_codes']:
            x['research_codes'].update(v.strip() for v in expression.split(';') if v.strip())
    aliases=collections.defaultdict(lambda:collections.defaultdict(set))
    for pid,p in products.items():
        for kind in ['names','generic_names','research_codes']:
            for alias in p[kind]:
                if norm(alias) not in {'','-','unknown','not available','undisclosed'}:
                    aliases[(kind,norm(alias))][pid].add(alias)
    collisions={k:v for k,v in aliases.items() if len(v)>1}
    collision_products=set(pid for group in collisions.values() for pid in group)
    generic_collisions=set(pid for (kind,_),group in collisions.items() if kind=='generic_names' for pid in group)
    # Dates and comments are observations, NOT accepted outcome events.
    profile=collections.defaultdict(collections.Counter)
    raw_hashes={}; exact_duplicates=[]; raw_statuses=set(); dates_n=0; date_issues=[]
    pair_comment_flags=collections.defaultdict(set)
    rows_seen=0
    with writer('source_row_map.jsonl.gz') as write_map, writer('date_observations.jsonl.gz') as write_date:
        with gzip.open(SRC,'rt',encoding='utf-8-sig',newline='') as f:
            reader=csv.DictReader(f); columns=reader.fieldnames
            for rownum,r in enumerate(reader,2):
                rows_seen+=1
                p=by_key[(r['Unique Product Records|Record Id'],r['Indication Level 3'])]
                pid=p['vendor_product_id']; cp=p['candidate_pair_id']
                products[pid]['companies'].add(r['Company']);products[pid]['listing_ids'].add(r['Products|Record Id'])
                rawkey=hashlib.sha256(json.dumps(r,sort_keys=True).encode()).hexdigest()
                prior=raw_hashes.setdefault(rawkey,rownum)
                if prior!=rownum: exact_duplicates.append({'source_row':rownum,'identical_to_row':prior,'candidate_pair_id':cp})
                write_map({'source_row':rownum,'candidate_pair_id':cp,'vendor_product_id':pid,
                    'vendor_listing_id':r['Products|Record Id'],'vendor_indication_record_id':r['Indications|Record Id'],
                    'indication_id':indications[r['Indication Level 3']]['indication_id'], 'company':r['Company'],
                    'raw_row_sha256':rawkey, 'identical_to_row':prior if prior!=rownum else None})
                for k,v in r.items():
                    if not present(v): profile['missing_by_field'][k]+=1
                for key in ['WW Indication Status (Current)','USA Indication Status (Current)','Technology','Technological Category']:
                    profile[key][r[key]]+=1
                raw_statuses.update([r['WW Indication Status (Current)'],r['USA Indication Status (Current)']])
                for field,meaning,scope in [('FDA Approval Date','vendor_product_fda_approval','vendor_product'),('FDA Approval Date (Indication)','vendor_indication_fda_approval','candidate_pair'),('US IND Filing Date','vendor_product_us_ind_filing','vendor_product')]:
                    raw,comment=r[field],r[field+'|Cmt']
                    if not present(raw) and not comment: continue
                    parsed=None;issues=[]
                    if present(raw):
                        try: parsed=dt.date.fromisoformat(raw).isoformat()
                        except ValueError: issues.append('invalid_iso_date')
                        if parsed and parsed>RULES['source_snapshot']: issues.append('after_source_snapshot')
                        if parsed and parsed>RULES['planned_outcome_cutoff']: issues.append('after_planned_outcome_cutoff')
                    else: issues.append('comment_without_structured_date')
                    if comment:
                        pair_comment_flags[cp].add('date_comment_present')
                        if re.search(r'estimat|not available|no .*letter|no .*data|judg[e]?ment|unknown|previous',comment,re.I):
                            issues.append('date_comment_qualifier_requires_review')
                            pair_comment_flags[cp].add('qualified_date_claim')
                    if 'after_source_snapshot' in issues:
                        pair_comment_flags[cp].add('future_date_claim')
                        if field=='FDA Approval Date (Indication)':
                            pair_comment_flags[cp].add('future_indication_approval_claim')
                    obj={'observation_id':sid('OBS-',str(rownum)+'|'+field),'candidate_pair_id':cp,
                        'vendor_product_id':pid,'scope':scope,'source_row':rownum,'source_field':field,
                        'date_meaning':meaning,'raw_date':raw,'parsed_date':parsed,
                        'parsed_precision':'day_string_not_verified' if parsed else None,
                        'comment':comment,'issues':issues,'source_snapshot':RULES['source_snapshot'],
                        'evidence_grade':'vendor_claim_unverified','accepted_analysis_event':False}
                    write_date(obj); dates_n+=1
                    profile['date_observation_issues'].update(issues)
                    if issues:date_issues.append({'observation_id':obj['observation_id'],'candidate_pair_id':cp,'issues':issues})
    dump('field_profile.json',dict(profile))
    dump('status_crosswalk.json',{s:parse_status(s) for s in sorted(raw_statuses)})
    dump('exact_duplicate_rows.json',exact_duplicates)
    with writer('date_review_queue.jsonl.gz') as write:
        for r in date_issues:write(r)
    with writer('alias_review_groups.jsonl.gz') as write:
        for (kind,alias),members in sorted(collisions.items()):
            write({'group_id':sid('ALIAS-',kind+'|'+alias),'alias_type':kind,'normalized_alias':alias,
                'vendor_product_ids':sorted(members),'raw_aliases':sorted({a for ss in members.values() for a in ss}),
                'decision':'review_only_no_merge','reason':'Shared generic/alias can represent distinct formulations, biosimilars or constructs.'})
    with writer('vendor_products.jsonl.gz') as write:
        for pid,p in sorted(products.items()):
            write({'product_id':'EVPROD-'+pid,'vendor_product_id':pid,**{k:sorted(v) for k,v in p.items()},
                'canonical_molecule_id':None,'identity_status':'vendor_entity_retained_pending_molecular_review',
                'cross_id_alias_review':pid in collision_products})
    # Catalogue candidates and triage preserve all 199k records. No exclusion
    # because a failed/uncertain record lacks a public paper trail.
    qc=collections.Counter(); lanes=collections.Counter(); strata=collections.defaultdict(list)
    missingness=collections.defaultdict(collections.Counter); signal_counts=collections.Counter()
    with writer('candidate_programmes.jsonl.gz') as write, writer('review_queue.jsonl.gz') as write_q:
        for cp,p in sorted(pairs.items()):
            pid=p['vendor_product_id']; lab=indications[p['vendor_indication']]; prod=products[pid]
            statuses=[parse_status(s) for s in p['ww_statuses']]
            flags=[]
            diagnostic='In vivo diagnostics' in p['technologies'] or lab['diagnostic_label_signal']
            generic=any(s['stage']=='Pre-filing (generics)' for s in statuses)
            nonclinical_only=bool(statuses) and all(s['stage'] in {'Pre-clinical','Research project'} for s in statuses)
            rna=bool({'DNA & RNA therapeutics','Gene therapy','Genome Editing','Gene-Modified Cell Therapy'} & set(p['technologies']))
            text=' | '.join(p['names']+p['mechanisms'])
            aso=bool(re.search(r'antisense|splice[- ]switch|oligonucleotide',text,re.I))
            for flag,test in [('diagnostic_scope_signal',diagnostic),('generic_status_signal',generic),
                ('only_nonclinical_status_signal',nonclinical_only),('clinical_or_market_status_signal',p['clinical_stage_signal']),
                ('active_abandoned_conflict',p['active_abandoned_disagreement']),('multiple_date_values',bool(p['date_conflict_fields'])),
                ('blank_ww_status',not p['ww_statuses']),('shared_alias_across_vendor_ids',pid in collision_products),
                ('shared_generic_expression_across_vendor_ids',pid in generic_collisions),
                ('broad_or_undisclosed_indication',lab['broad_or_undisclosed_signal']),
                ('gene_rna_technology_signal',rna),('aso_or_oligonucleotide_text_signal',aso),
                ('transfer_or_disposal_present',any(s['disposition'] in {'transferred','disposed'} for s in statuses)),
                ('suspension_present',any(s['disposition']=='suspended' for s in statuses))]:
                if test:flags.append(flag)
            flags+=sorted(pair_comment_flags[cp]); qc.update(flags)
            lane='diagnostic_scope_review' if diagnostic else 'generic_path_review' if generic else 'clinical_or_market_history_needed' if p['clinical_stage_signal'] else 'clinical_exposure_unknown'
            lanes[lane]+=1
            # Screening signals are deliberately not verified membership flags.
            draft_membership={'all_cns':lab['draft_cns'],'gene_rna_signal':rna,'aso_text_signal':aso}
            priority='cns_rna' if lab['draft_cns'] and (rna or aso) else 'conflict' if p['active_abandoned_disagreement'] or p['date_conflict_fields'] else 'routine'
            o={'candidate_pair_id':cp,'vendor_product_id':pid,'product_id':'EVPROD-'+pid,
                'indication_id':lab['indication_id'],'vendor_indication':p['vendor_indication'],
                'names':p['names'],'source_rows':p['source_rows'],'source_row_count':len(p['source_rows']),
                'canonical_molecule_id':None,'canonical_programme_id':None,
                'identity_status':'candidate_only','raw_ww_statuses':p['ww_statuses'],'raw_us_statuses':p['us_statuses'],
                'vendor_indication_approval_dates':p['fda_indication_dates'],'vendor_product_approval_dates':p['fda_product_dates'],
                'vendor_product_ind_filing_dates':p['ind_dates'],'date_conflict_fields':p['date_conflict_fields'],
                'flags':flags,'review_lane':lane,'priority':priority,'draft_membership':draft_membership,
                'commercial_development_status':'not_adjudicated','fda_indication_approval':'not_adjudicated',
                'first_indication_clinical_entry':None,'us_registration_intent':None,
                'rare_us':None,'rare_bio_us_or_eu':None,'aso_verified':None,'intrathecal_verified':None,
                'protein_restoration_verified':None,'closest_ndd_verified':None,
                'phase_view_ready':False,'entry_view_ready':False,'confirmed_exclusion':False,
                'readiness_reason':'canonical programme, scope and dated history not yet adjudicated'}
            write(o)
            reasons=['programme_identity_review','historical_event_data_needed','us_registration_scope_review','rarity_evidence_needed']
            reasons += [x for x in flags if x not in {'clinical_or_market_status_signal','gene_rna_technology_signal','aso_or_oligonucleotide_text_signal'}]
            write_q({'candidate_pair_id':cp,'priority':priority,'lane':lane,'reasons':reasons})
            strat=stage_stratum(p)+'|'+('oncology_text_signal' if lab['oncology_text_signal'] else 'no_oncology_text_signal')
            strata[strat].append(cp)
            for dimension,value in [('status_evidence',stage_stratum(p)),('modality_signal','gene_rna' if rna else 'other'),('draft_domain',lab['draft_domain'])]:
                m=missingness[dimension+'|'+value];m['candidates']+=1
                m['with_ind_date']+=bool(p['ind_dates']);m['with_indication_fda_date']+=bool(p['fda_indication_dates'])
                m['with_clinical_stage_signal']+=p['clinical_stage_signal'];m['no_verified_entry_or_transition_history']+=1
            if lab['draft_cns']:signal_counts['draft_cns_candidate_pairs']+=1
            if lab['draft_neurology_group']=='alzheimers':signal_counts['alzheimers_label_candidate_pairs']+=1
            if lab['draft_cns'] and rna:signal_counts['draft_cns_gene_rna_candidate_pairs']+=1
            if lab['draft_cns'] and aso:signal_counts['draft_cns_oligo_text_candidate_pairs']+=1
    sample=[]
    for stratum,ids in sorted(strata.items()):
        chosen=sorted(ids,key=lambda x:hashlib.sha256(('20261201-cleaning-audit'+x).encode()).hexdigest())[:4]
        for cp in chosen:
            p=pairs[cp]
            sample.append({'candidate_pair_id':cp,'stratum':stratum,'stratum_n':len(ids),'sample_n':len(chosen),
                'inclusion_probability':len(chosen)/len(ids),'design_weight':len(ids)/len(chosen),
                'names':p['names'],'generic_names':p['generic_names'],'research_codes':p['research_codes'],
                'indication':p['vendor_indication'],'technologies':p['technologies'],'mechanisms':p['mechanisms'],
                'ww_statuses':p['ww_statuses'],'us_statuses':p['us_statuses'],'source_rows':p['source_rows'],
                'fda_indication_dates':p['fda_indication_dates'],'ind_dates':p['ind_dates'],
                'audit_status':'selected_before_manual_inspection','history_accuracy':None})
    dump('validation_sample_40.json', sample)
    prior=json.loads((OLD/'quality_sample_review.json').read_text())
    for r in prior:
        assert r['candidate_pair_id'] in pairs
    dump('prior_24_regression.json',{'all_retained':True,'n':len(prior),'reviews_path':'../pos_all_drugs_expansion/quality_sample_review.json',
        'gate_counts':dict(collections.Counter(r['gate'] for r in prior)),
        'no_registry_search_is_used_to_approve_merge_or_outcome':True,
        'false_match_examples_preserved':['Galantamine 1-Day Patch vs oral galantamine','Gynoxin vs fixed combination','Enwylma vs originator denosumab','Wayrilz ITP vs other indications']})
    dump('missingness_by_stratum.json',dict(missingness))
    # An empty ACCEPTED ledger is explicit; vendor observations are separate.
    with writer('accepted_event_ledger.jsonl.gz'): pass
    summary={'version':RULES['version'],'raw_rows':rows_seen,'vendor_products':len(products),'candidate_pairs':len(pairs),
        'indication_labels':len(indications),'exact_duplicate_raw_rows':len(exact_duplicates),
        'cross_id_alias_groups':len(collisions),'products_with_cross_id_alias':len(collision_products),
        'alias_groups_by_kind':dict(collections.Counter(k[0] for k in collisions)),
        'approved_cross_id_merges':0,'date_observations':dates_n,'date_review_observations':len(date_issues),
        'future_date_claim_pairs':sum('future_date_claim' in v for v in pair_comment_flags.values()),
        'future_indication_approval_claim_pairs':sum('future_indication_approval_claim' in v for v in pair_comment_flags.values()),
        'candidate_flags':dict(qc),'exclusive_review_lanes':dict(lanes),'draft_taxonomy_counts':dict(collections.Counter(x['draft_domain'] for x in indications.values())),
        'catalogue_signal_counts_not_pos_denominators':dict(signal_counts),
        'validation_sample_n':len(sample),'independently_history_adjudicated_new_sample':0,
        'analysis_ready_new_programmes':0,'accepted_events':0,'confirmed_exclusions':0,
        'pos_estimate':None,'analysis_readiness':'not ready: current catalogue does not contain dated transition histories',
        'source_rows_dropped':0,'source_sha256':digest.hexdigest()}
    dump('cleaning_summary.json',summary)
    dump('data_dictionary.json',{
        'source_row_map.jsonl.gz':{'unit':'original CSV data row (first data row = 2)','key':'source_row','meaning':'Reversible source mapping including product listing, company, candidate and indication. Source unchanged.'},
        'vendor_products.jsonl.gz':{'unit':'vendor unique-product ID','key':'product_id','meaning':'Alias/company/technology catalogue; canonical molecule null until adjudication.'},
        'indication_crosswalk.json':{'unit':'original indication label','key':'indication_id','meaning':'853 labels, draft clinical taxonomy, rarity and ontology IDs left unknown. False CNS for explicit peripheral/psychiatric/oncology groups is a scope rule, not biological absence.'},
        'candidate_programmes.jsonl.gz':{'unit':'vendor product x source indication label','key':'candidate_pair_id','meaning':'All candidates retained with review lanes. Not canonical programmes. Null=unknown, false readiness=not eligible for calculation yet, not failed drug.'},
        'alias_review_groups.jsonl.gz':{'unit':'exact normalized alias shared by distinct IDs','key':'group_id','meaning':'Potential duplicate/formulation family; no merge authorization.'},
        'date_observations.jsonl.gz':{'unit':'source row x date field with date or comment','key':'observation_id','meaning':'Vendor claims including comments; do not count repeated claims as independent events. Product dates may repeat across indications.'},
        'accepted_event_ledger.jsonl.gz':{'unit':'independently adjudicated programme event','key':'event_id','meaning':'Empty at this milestone. No phase events inferred.'},
        'review_queue.jsonl.gz':{'unit':'candidate','key':'candidate_pair_id','meaning':'Reasons overlap; lane is exclusive. Missing history separate from scientific exclusion.'},
        'date_review_queue.jsonl.gz':{'unit':'date observation requiring review','key':'observation_id','meaning':'Comment qualification, missing date, future or invalid date; not evidence of failure.'},
        'status_crosswalk.json':{'unit':'distinct WW or USA vendor status string','meaning':'Company disposition separated from stage. Mapping is syntactic; not adjudicated programme outcomes.'},
        'validation_sample_40.json':{'unit':'sampled candidate','meaning':'Five status-evidence groups x oncology signal; four deterministic hash draws each. Weighted review possible only after adjudication. No history error estimate yet.'},
        'missingness_by_stratum.json':{'unit':'dimension and group','meaning':'Overlapping descriptive coverage summaries; not exclusions or approval denominators.'},
    })
    print(json.dumps(summary,indent=2))

if __name__=='__main__': main()
