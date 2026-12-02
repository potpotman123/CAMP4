"""Inventory-wide identity, disease, modality and regulatory-reference cleaning.

Every source candidate survives. Mechanical ingredient families are explicitly
separate from adjudicated development programmes. Rarity uses point prevalence,
never annual incidence or a molecule's unrelated orphan designation.
"""
import collections,csv,gzip,hashlib,io,json,re,tarfile,unicodedata,xml.etree.ElementTree as ET,zipfile
from reconstruct_public_history_pilot import P,BASE,dump,readlines,writelines,norm
D=P/'data/full_inventory_2026-12-01'
S=P/'sources/full_inventory_2026-12-01'
D.mkdir(parents=True,exist_ok=True)

def dn(s):
    s=unicodedata.normalize('NFKD',s).lower().replace('’',"'")
    s=re.sub(r"'s\b",'',s)
    for a,b in [('haem','hem'),('leukaem','leukem'),('anaem','anem'),('oest','est'),('oedem','edem'),('oesoph','esoph'),('tumour','tumor'),('paedi','pedi'),('foetal','fetal')]:s=s.replace(a,b)
    return norm(s)

def variants(label):
    # No substring disease matching. Parentheses can supply an exact synonym;
    # an abbreviation has to be at least four characters to be used globally.
    xs={label,re.sub(r'\([^)]*\)','',label).strip()}
    xs.update(v.strip() for v in re.findall(r'\(([^)]+)\)',label) if len(norm(v))>=4)
    return {dn(x) for x in xs if len(dn(x))>=4}

EXTRA_SYNONYMS={
 "Alzheimer's disease":['Alzheimer Disease','Alzheimers Disease'],
 "Parkinson's disease":['Parkinson Disease'],
 'COAD/COPD':['Chronic Obstructive Pulmonary Disease'],
 'Diabetes, type 2':['Type 2 Diabetes Mellitus','Diabetes Mellitus Type 2'],
 'Diabetes, type 1':['Type 1 Diabetes Mellitus','Diabetes Mellitus Type 1'],
 'Arthritis, rheumatoid':['Rheumatoid Arthritis'],
 'Arthritis, psoriatic':['Psoriatic Arthritis'],
 'Arthritis, juvenile idiopathic (JIA)':['Juvenile Idiopathic Arthritis'],
 'Pulmonary fibrosis, idiopathic':['Idiopathic Pulmonary Fibrosis'],
 'Leukaemia, acute myeloid (AML)':['Acute Myeloid Leukemia'],
 'Leukaemia, acute lymphocytic (ALL)':['Acute Lymphoblastic Leukemia'],
 'Leukaemia, chronic lymphocytic (CLL)':['Chronic Lymphocytic Leukemia'],
 'Leukaemia, chronic myeloid (CML)':['Chronic Myeloid Leukemia'],
 'Leukaemia, chronic myelomonocytic (CMML)':['Chronic Myelomonocytic Leukemia'],
 'Leukaemia, hairy cell (HCL)':['Hairy Cell Leukemia'],
 'Thrombocytopaenic purpura, idiopathic (ITP)':['Immune Thrombocytopenia','Idiopathic Thrombocytopenic Purpura'],
 'Primary biliary cirrhosis (PBC)':['Primary Biliary Cholangitis'],
 'Spinal muscular atrophy':['Proximal Spinal Muscular Atrophy'],
 'Dementia, frontotemporal':['Frontotemporal Dementia'],
 'Dementia, Lewy body':['Dementia With Lewy Bodies'],
 'Dementia, cerebrovascular':['Vascular Dementia'],
 'Anaemia, aplastic':['Aplastic Anemia'],
 'Glioblastoma multiforme':['Glioblastoma'],
 'Hepatoma, liver cancer':['Liver Cancer','Hepatocellular Carcinoma'],
 'Bone cancer (Osteosarcoma)':['Osteosarcoma'],
 'Myotonic dystrophy':['Myotonic Dystrophy Type 1','Myotonic Dystrophy Type 2'],
 'Liposomal acid lipase deficiency/Wolman\'s disease/Cholesteryl ester storage disease':['Lysosomal Acid Lipase Deficiency'],
 'CIAS1 Associated Periodic Syndromes (CAPS)':['Cryopyrin-associated Periodic Syndrome'],
 'Sanfilippo syndrome (Mucopolysaccharidosis III or MPS III)':['Mucopolysaccharidosis Type 3'],
 'Hunter syndrome (Mucopolysaccharidosis II or MPS II)':['Mucopolysaccharidosis Type 2'],
 'Hurler\'s syndrome (Mucopolysaccharidosis I or MPS I)':['Mucopolysaccharidosis Type 1'],
 'Morquio syndrome (Mucopolysaccharidosis IV or MPS IV)':['Mucopolysaccharidosis Type 4'],
 'Maroteaux-Lamy disease (Mucopolysaccharidosis VI or MPS VI)':['Mucopolysaccharidosis Type 6'],
 'Sly\'s syndrome (Mucopolysaccharidosis VII or MPS VII)':['Mucopolysaccharidosis Type 7'],
 'Non-Hodgkin lymphoma (NHL)':['Non-Hodgkin Lymphoma'],
 'Non-small cell lung cancer (NSCLC)':['Non-Small Cell Lung Cancer','Non-Small-Cell Lung Carcinoma'],
 'Urea cycle disorders':['Urea Cycle Disorder'],
 'Attention deficit disorder/hyperactivity (ADD/ADHD)':['Attention Deficit Hyperactivity Disorder'],
 'Gastro-oesophageal reflux disease (GORD/GERD)':['Gastroesophageal Reflux Disease'],
 'Retinitis pigmentosa':['Retinitis Pigmentosa'],
}
# Explicit reviewed boundaries; inherited taxonomy remains visible alongside.
CNS_ADD={'Hepatic coma','Foetal alcohol syndrome','Transverse myelitis, acute','Subarachnoid haemorrhage','Cerebral embolism','Cerebral oedema'}
CNS_BOUNDARY={'Niemann-Pick disease',"Gaucher's disease",'Other lysosomal storage disorders',"Wilson's disease",'Mitochondrial disease','Mitochondrial oxidative phosphorylation disorders','Neurogenic bladder','Other neurological indications','Pain, neuropathic','Pain, chronic','Pain, general','Brain cancer','Brain metastases','Glioblastoma multiforme','Glioma','Neoplastic meningitis'}
GENETIC_TECH={'DNA & RNA therapeutics','Gene therapy','Genome Editing','Gene-Modified Cell Therapy'}
SMALL_TECH={'Small molecule chemistry'}
NO_ID_RE=re.compile(r'\b(extract|program|project|undisclosed|unspecified|mixture|vaccine|herbal)\b',re.I)

def references():
    with tarfile.open(S/'orphanet/alignments.json.tar.gz') as t:
        js=json.load(t.extractfile('en_product1.json'))
    disorders=js['JDBOR'][0]['DisorderList'][0]['Disorder']
    idx=collections.defaultdict(set);orpha={}
    for r in disorders:
        code=r['OrphaCode'];name=r['Name'][0]['label']
        syn=[x['label'] for g in r.get('SynonymList',[]) for x in g.get('Synonym',[])]
        group=r.get('DisorderGroup',[{}])[0].get('Name',[{}])[0].get('label')
        mesh=[]
        for g in r.get('ExternalReferenceList',[]):
            for x in g.get('ExternalReference',[]):
                if x.get('Source')=='MeSH' and x.get('DisorderMappingRelation',[{}])[0].get('Name',[{}])[0].get('label','').startswith('E '):mesh.append(x['Reference'])
        orpha[code]=dict(code=code,name=name,synonyms=syn,group=group,exact_mesh=mesh,prevalence=[])
        for x in [name]+syn:
            for k in variants(x):idx[k].add(code)
    root=ET.fromstring(gzip.decompress((S/'orphanet/epidemiology.xml.gz').read_bytes()))
    for r in root.findall('.//Disorder'):
        code=r.findtext('OrphaCode')
        if code not in orpha:continue
        for x in r.findall('./PrevalenceList/Prevalence'):
            orpha[code]['prevalence'].append(dict(id=x.get('id'),type=x.findtext('PrevalenceType/Name'),
                geography=x.findtext('PrevalenceGeographic/Name'),category=x.findtext('PrevalenceClass/Name'),
                value=x.findtext('ValMoy'),qualification=x.findtext('PrevalenceQualification/Name'),
                validation=x.findtext('PrevalenceValidationStatus/Name'),source=x.findtext('Source')))
    return orpha,idx

def rare_point(rs,geo):
    good=[]
    for r in rs:
        if r['geography']!=geo or r['type']!='Point prevalence' or r['validation']!='Validated':continue
        # Zero in a class-only record means no numeric average; never zero disease.
        c=(r.get('category') or '').replace(' ','')
        yes=c in {'<1/1000000','1-9/1000000','1-9/100000','1-5/10000'}
        no=c in {'6-9/10000','>1/1000'}
        if yes or no:good.append((yes,r['id']))
    vals={x[0] for x in good}
    return (next(iter(vals)) if len(vals)==1 else None),[x[1] for x in good]

def taxonomy():
    orpha,idx=references();old=json.loads((BASE/'indication_crosswalk.json').read_text());out=[]
    for r in old:
        lab=r['vendor_label'];vv=variants(lab)
        for x in EXTRA_SYNONYMS.get(lab,[]):vv|=variants(x)
        matches=set().union(*(idx.get(k,set()) for k in vv))
        # Parenthetical disease subtype expansions are discovery, not permission
        # to assign the parent's entire inventory to one rare subtype.
        exact_primary=idx.get(dn(lab),set())|idx.get(dn(re.sub(r'\([^)]*\)','',lab).strip()),set())
        for x in EXTRA_SYNONYMS.get(lab,[]):exact_primary|=idx.get(dn(x),set())
        code=next(iter(exact_primary)) if len(exact_primary)==1 else None
        o=orpha.get(code);pp=o['prevalence'] if o else []
        us,uids=rare_point(pp,'United States');eu,eids=rare_point(pp,'Europe');ww,wids=rare_point(pp,'Worldwide')
        broad=not lab or lab=='Undisclosed' or bool(re.search(r'^(General |Other )|, general$|unspecified|Solid tumour indications',lab,re.I))
        cns=r['draft_cns']
        if lab in CNS_ADD:cns=True
        if lab in CNS_BOUNDARY or not lab or lab=='Undisclosed':cns=None
        if cns is None and r['draft_domain']=='unreviewed_other' and lab not in CNS_BOUNDARY and not broad:cns=False
        # Cancer/supportive-care distinctions are explicit; text screen stays proxy.
        onco=bool(r['oncology_text_signal'])
        if lab in {'Cancer adjunct therapy','Cancer-related bone loss','Anaemia of cancer','Anaemia, chemotherapy-induced','Cachexia (wasting), cancer related','Pain, cancer-induced','Breast cancer, risk reduction','Cervical cancer prophylaxis','Tumour-induced hypercalcaemia'}:onco=None
        if broad and not onco:onco=None
        status='matched_rare_reference' if code else ('ambiguous_reference_match' if exact_primary else 'no_exact_reference_match')
        if broad:us=eu=ww=None
        aliases=set(vv)
        if o and not broad:
            for x in [o['name']]+o['synonyms']:aliases|=variants(x)
        out.append(dict(indication_id=r['indication_id'],vendor_label=lab,candidate_pair_count=r['candidate_pair_count'],
            aliases=sorted(aliases),cns=cns,cns_basis='explicit disease-label classification; CNS/psychiatry/peripheral boundaries preserved',
            inherited_domain=r['draft_domain'],oncology=onco,oncology_basis='disease-label screen; supportive care and broad mixed labels unresolved',
            broad_or_unspecified=broad,diagnostic=r['diagnostic_label_signal'],
            orphanet_code=code,orphanet_match_status=status,orphanet_candidate_codes=sorted(matches),
            orphanet_name=o['name'] if o else None,orphanet_group=o['group'] if o else None,
            orphanet_reference_membership=bool(code) if code else None,
            rare_us_point_prevalence=us,rare_eu_point_prevalence=eu,rare_worldwide_point_prevalence_proxy=ww,
            rarity_evidence_ids=sorted(set(uids+eids+wids)),prevalence_evidence=pp,
            exact_mesh=o['exact_mesh'] if o else [],
            source='sources/full_inventory_2026-12-01/orphanet/',
            limitation='No match is unknown, not nonrare. Worldwide prevalence is a sensitivity proxy, not US prevalence. EU 1-5/10000 class includes its threshold boundary. Broad labels may hide rare subtypes.'))
    dump(D/'disease_crosswalk.json',out)
    return {r['indication_id']:r for r in out}

def fda_index():
    z=zipfile.ZipFile(P/'sources/pos_nested/drugsatfda_2026-11-16.zip')
    def rows(n):return list(csv.DictReader(io.StringIO(z.read(n).decode('utf-8-sig',errors='replace')),delimiter='\t'))
    apps={x['ApplNo']:x for x in rows('Applications.txt')}
    dates={}
    for x in rows('Submissions.txt'):
        if x['SubmissionType']=='ORIG' and x['SubmissionStatus']=='AP':
            date=x['SubmissionStatusDate'][:10]
            if date and date<='2026-11-16':dates[x['ApplNo']]=min(date,dates.get(x['ApplNo'],date))
    idx=collections.defaultdict(dict)
    for x in rows('Products.txt'):
        app=x['ApplNo'];typ=apps.get(app,{}).get('ApplType')
        if app not in dates:continue
        for s in [x['DrugName'],x['ActiveIngredient']]:
            idx[norm(s)][app]=dict(application=app,application_type=typ,original_approval_date=dates[app],
                brand=x['DrugName'],ingredient=x['ActiveIngredient'])
    return idx

def products():
    ps=list(readlines(BASE/'vendor_products.jsonl.gz'));group=collections.defaultdict(list)
    for p in ps:
        gs=p['generic_names']
        small=bool(p['technologies']) and set(p['technologies'])<=SMALL_TECH
        good=small and len(gs)==1 and not NO_ID_RE.search(gs[0]) and len(norm(gs[0]))>=4
        # Do not collapse different combinations, salts, biologics or undefined
        # research code products. Exact ingredient grouping is a candidate family.
        key='ING-'+hashlib.sha256(norm(gs[0]).encode()).hexdigest()[:16] if good else 'VENDOR-'+p['vendor_product_id']
        p['ingredient_family_id']=key;group[key].append(p['vendor_product_id'])
    fda=fda_index();out=[]
    peer=json.loads((P/'data/programme_histories_467_2026-12-01/selected_panel_rerun_observations.json').read_text())
    known={norm(r['cluster']):r for r in peer if r.get('audit_ASO')}
    # Audited ASOs commonly appear as the sodium salt in Evaluate. This is
    # annotation transfer only, not a global salt-stripping identity merge.
    known.update({k+'sodium':v for k,v in list(known.items()) if k.endswith('ersen')})
    for p in ps:
        text=' '.join(p['names']+p['generic_names']+p['mechanisms'])
        dna=bool(set(p['technologies'])&GENETIC_TECH)
        aso=bool(re.search(r'antisense|splice[- ]switch',text,re.I))
        allnames={norm(x) for k in ['names','generic_names','research_codes'] for x in p[k]}
        ks=[known[k] for k in allnames&set(known)]
        aso=True if ks or aso else (None if dna else False)
        if aso is True:dna=True
        it=True if ks and all(x['audit_intrathecal_ASO'] for x in ks) else None
        restore=all(x['audit_restoration_ASO'] for x in ks) if ks else None
        closest=all(x['closest4'] for x in ks) if ks else None
        fmatches={a:x for key in allnames for a,x in fda.get(key,{}).items()}
        out.append(dict(**p,family_size=len(group[p['ingredient_family_id']]),
            family_basis='exact full ingredient expression, small-molecule chemistry only' if p['ingredient_family_id'].startswith('ING-') else 'vendor identity retained',
            family_is_verified_canonical_molecule=False,gene_rna_modality=dna,aso=aso,intrathecal=it,protein_restoration=restore,
            closest_ndd_mechanism=closest,mechanism_evidence='prior audited selected-panel classification' if ks else 'vendor mechanism/technology screen',
            regulatory_product_matches=list(fmatches.values()),
            regulatory_match_warning='Product-level exact alias only. No indication approval or prior-approval exclusion assigned from this match.'))
    writelines(D/'product_identity_crosswalk.jsonl.gz',out)
    dump(D/'ingredient_families.json',{k:v for k,v in group.items() if len(v)>1})
    return {p['vendor_product_id']:p for p in out}

def main():
    taxa=taxonomy();prod=products()
    parents={r['candidate_pair_id']:r for r in readlines(P/'data/programme_histories_467_2026-12-01/full_inventory_history_overlay.jsonl.gz')}
    cs=collections.Counter();rowcount=0;familypairs=set();familymembers=collections.defaultdict(list)
    def clean():
        nonlocal rowcount
        for p in readlines(BASE/'candidate_programmes.jsonl.gz'):
            d=taxa[p['indication_id']];r=prod[p['vendor_product_id']];old=parents[p['candidate_pair_id']]
            fid=r['ingredient_family_id']+'|'+p['indication_id'];familypairs.add(fid);familymembers[fid].append(p['candidate_pair_id'])
            flags=p['flags'];clinical='clinical_or_market_status_signal' in flags
            scope='diagnostic_review' if 'diagnostic_scope_signal' in flags else 'generic_path_review' if 'generic_status_signal' in flags else 'clinical_history_required' if clinical else 'clinical_exposure_unknown'
            cp=dict(candidate_pair_id=p['candidate_pair_id'],vendor_product_id=p['vendor_product_id'],indication_id=p['indication_id'],
                names=p['names'],vendor_indication=p['vendor_indication'],source_rows=p['source_rows'],
                candidate_ingredient_disease_family=fid,canonical_programme_id=p['canonical_programme_id'],
                vendor_clinical_signal=clinical,scope_lane=scope,raw_ww_statuses=p['raw_ww_statuses'],
                vendor_indication_approval_dates=p['vendor_indication_approval_dates'],vendor_flags=flags,
                broad_indication=d['broad_or_unspecified'],cns=d['cns'],oncology=d['oncology'],
                rare_us=d['rare_us_point_prevalence'],rare_eu=d['rare_eu_point_prevalence'],
                rare_worldwide_proxy=d['rare_worldwide_point_prevalence_proxy'],orphanet_reference=d['orphanet_reference_membership'],
                gene_rna=r['gene_rna_modality'],aso=r['aso'],intrathecal=r['intrathecal'],protein_restoration=r['protein_restoration'],closest_ndd_mechanism=r['closest_ndd_mechanism'],
                identity_family_size=r['family_size'],regulatory_product_match_count=len(r['regulatory_product_matches']),
                accepted_current_status=old.get('adjudicated_current_status'),accepted_scoped_history_id=old.get('accepted_scoped_history_id'),
                entry_view_ready=old.get('entry_view_ready',False),phase_view_ready=old.get('phase_view_ready',False),
                evidence_grade='inventory-wide candidate normalization; not a fully adjudicated programme')
            cs['candidates']+=1;cs['clinical_vendor_signal']+=clinical;cs[scope]+=1
            rowcount+=len(p['source_rows'])
            for k in ['cns','oncology','rare_us','rare_eu','rare_worldwide_proxy','orphanet_reference','gene_rna','aso','intrathecal','protein_restoration']:
                cs[k+'_'+str(cp[k])]+=1
            yield cp
    writelines(D/'cleaned_inventory.jsonl.gz',clean())
    writelines(D/'candidate_family_membership.jsonl.gz',({'family':k,'candidate_pair_ids':v} for k,v in sorted(familymembers.items())))
    assert cs['candidates']==199342 and rowcount==350769
    dump(D/'cleaning_summary.json',dict(counts=dict(cs),source_rows=rowcount,vendor_products=len(prod),disease_labels=len(taxa),
         candidate_ingredient_disease_families=len(familypairs),mechanical_duplicate_family_members=199342-len(familypairs),
         adjudicated_cross_vendor_merges=0,
         warning='Family reduction is mechanical discovery, not an approved denominator reduction. All original candidates preserved.'))
    print((D/'cleaning_summary.json').read_text())

if __name__=='__main__':main()
