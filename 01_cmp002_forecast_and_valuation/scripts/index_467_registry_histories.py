"""All-status registry evidence index and REVIEW candidates; no automatic PoS fits."""
import collections,gzip,hashlib,json,re
from consolidate_467_histories import P,D,S,PREV,CUTOFF,inputs
from reconstruct_public_history_pilot import dump,writelines,norm,date_bounds

DISEASE_RULES=[
('Non-small cell lung cancer',r'non.?small|nsclc'),('Squamous-cell lung cancer',r'(lung|nsclc).*(squamous)|squamous.*(lung|nsclc)'),
('Small-cell lung and gynecologic cancers',r'small.cell|ovarian|gynecol'),('Breast cancer',r'breast|mammary'),('Prostate cancer',r'prostat'),
('Solid tumors',r'solid|cancer|carcinoma|neoplasm|tumor|tumour'),('Hematologic malignancies',r'leukemia|leukaemia|lymphoma|myeloma|myelodyspl|hematologic|haematologic'),
('Type 2 diabetes',r'type.?2|type.?ii|t2dm|non.insulin.dependent'),('Type 2 diabetes with obesity',r'type.?2|type.?ii|t2dm'),
('Idiopathic pulmonary fibrosis',r'idiopathic pulmonary fibrosis|\bipf\b'),('Pulmonary arterial hypertension',r'pulmonary arterial hypertension|\bpah\b'),
('Parkinson disease',r'parkinson'),('Alzheimer disease',r'alzheimer'),('Major depressive disorder',r'depress'),('Fibromyalgia',r'fibromyal'),
('Rheumatoid arthritis',r'rheumatoid'),('Psoriatic arthritis',r'psoriatic arthritis'),('Ulcerative colitis',r'ulcerative colitis'),('Crohn disease',r'crohn'),
('Asthma',r'asthma'),('Eosinophilic asthma',r'asthma'),('Myelodysplastic syndrome',r'myelodyspl|\bmds\b'),('Acute myeloid leukemia',r'acute myelo|\baml\b'),
('Multiple myeloma',r'multiple myeloma|plasma cell myeloma'),('Chronic lymphocytic leukemia',r'chronic lymphocytic|\bcll\b'),
('Non-Hodgkin lymphoma',r'non.hodgkin|\bnhl\b'),('B-cell non-Hodgkin lymphoma',r'non.hodgkin|\bnhl\b|b.cell lymphoma'),
('B-cell acute lymphoblastic leukemia',r'acute lymphoblastic|acute lymphocytic|b.cell.*\ball\b|b.precursor'),
('Diffuse large B-cell lymphoma',r'diffuse large|\bdlbcl\b'),('Large B-cell lymphoma',r'large b.cell|\bdlbcl\b'),
('Glioblastoma',r'glioblastoma|\bgbm\b|gliosarcoma'),('Malignant glioma',r'glioma|glioblastoma|gliosarcoma|astrocytoma|oligodendroglioma'),
('Cystic fibrosis',r'cystic fibrosis'),('Duchenne muscular dystrophy',r'duchenne|\bdmd\b'),('Focal-onset seizures',r'focal|partial|epilepsy|seizure'),
('Mucopolysaccharidosis IIIB',r'mucopolysaccharidosis.*(3.?b|iii.?b)|sanfilippo.?b|mps.?iii.?b|mps.?3.?b'),
('Mucopolysaccharidosis II',r'mucopolysaccharidosis.*ii\b|mps.?ii\b|hunter'),('Wilson disease',r'wilson'),('Niemann-Pick disease type C',r'niemann.pick'),
('Progressive supranuclear palsy',r'progressive supranuclear|\bpsp\b'),('Huntington disease',r'huntington'),
('C9ORF72-associated amyotrophic lateral sclerosis',r'amyotrophic|\bals\b'),('C9ORF72-associated ALS and frontotemporal dementia',r'amyotrophic|\bals\b|frontotemporal|\bftd\b'),
('Chronic hepatitis B',r'hepatitis.?b|\bhbv\b'),('Hepatitis C',r'hepatitis.?c|\bhcv\b'),('Nonalcoholic steatohepatitis',r'steatohepatitis|\bnash\b|\bmash\b'),
('COVID-19',r'covid|sars.cov.2|coronavirus'),('COVID-19 prevention',r'covid|sars.cov.2|coronavirus'),('Atopic dermatitis',r'atopic|eczema'),
('Chronic spontaneous urticaria',r'urticaria'),('Phenylketonuria',r'phenylketon|\bpku\b|phenylalanine hydroxylase'),
('Pompe disease',r'pompe|acid maltase|glycogen storage disease.*ii'),('Ornithine transcarbamylase deficiency',r'ornithine|\botc\b'),
('Gaucher disease type 1',r'gaucher'),('Gaucher disease type 3',r'gaucher'),('Hemophilia A',r'h[ae]+mophilia.?a|factor.?viii'),('Hemophilia B',r'h[ae]+mophilia.?b|factor.?ix'),
('Sarcoma',r'sarcoma'),('Melanoma',r'melanoma'),('Uveal melanoma',r'uveal|ocular melanoma'),('Colorectal cancer',r'colorectal|colon|rectal'),
('Gastric and gastroesophageal cancer',r'gastric|gastroesoph|stomach|esophag'),('Pancreatic cancer',r'pancrea'),('Bladder cancer',r'bladder|urothel'),
('Urothelial carcinoma',r'urothel|bladder'),('Renal cell carcinoma',r'renal.cell|kidney cancer|\brcc\b'),('Liver carcinoma',r'hepatocellular|liver.cancer|liver.carcinoma'),
('Head and neck cancer',r'head.and.neck|head.*neck|hnscc|scchn'),('Cholangiocarcinoma',r'cholangio|biliary'),
('Relapsing multiple sclerosis',r'multiple sclerosis|\brms\b'),('Multiple sclerosis',r'multiple sclerosis'),('Generalized myasthenia gravis',r'myasthenia'),
('Ataxia telangiectasia',r'ataxia.?telang'),('Adrenomyeloneuropathy',r'adrenomyelo|\bamn\b|adrenoleuko'),('Sickle cell disease',r'sickle'),
('Prader-Willi syndrome',r'prader'),('Obesity',r'obes|overweight'),('Hyperlipidemia',r'hyperlipid|dyslipid|cholesterol'),('Hypercholesterolemia',r'cholesterol|hyperlipid|dyslipid'),
('Cervical cancer',r'cervi'),('Endometrial cancer',r'endometr'),('Kidney transplant tolerance',r'kidney.*transplant|renal.*transplant|kidney.allograft|transplant.*kidney'),
('Neurological autoimmune diseases',r'multiple sclerosis|neuromyelitis|mogad|myasthenia'),('Paroxysmal nocturnal hemoglobinuria',r'paroxysmal nocturnal|\bpnh\b'),
('Follicular lymphoma',r'follicular'),('Follicular and marginal-zone lymphoma',r'follicular|marginal'),('Hodgkin lymphoma',r'(?<!non.)hodgkin'),
('B-cell lymphoma',r'b.cell|non.hodgkin|lymphocytic'),('Myeloid malignancies',r'myelo|mastocytosis'),
('Inflammatory bowel disease',r'colitis|crohn|inflammatory.bowel'),('Diabetic gastroparesis',r'gastroparesis'),('Chronic obstructive pulmonary disease',r'copd|chronic.obstructive'),
('Lumbosacral radiculopathy pain',r'radiculopathy'),('Postherpetic neuralgia',r'post.herpe|post.shingles|neuralgia'),('Primary insomnia',r'insomnia|sleep.initiation'),
('Schizophrenia',r'schizophren'),('Otitis media',r'otitis'),('Tonsillitis and pharyngitis',r'tonsill|pharyng'),('HIV infection',r'\bhiv\b|human.immunodeficiency'),
('Stress urinary incontinence',r'stress.*incontinence'),('Respiratory syncytial virus infection',r'respiratory.syncytial|\brsv\b'),('Acromegaly',r'acromegal'),
('Carcinoid syndrome',r'carcinoid'),('Polycythemia vera',r'polycyth[ae]+mia'),('Myelofibrosis',r'myelofibros'),('Ankylosing spondylitis',r'ankylosing|axial.spondylo'),
('Warm autoimmune hemolytic anemia',r'autoimmune.h[ae]+molytic'),('Diffuse cutaneous systemic sclerosis',r'systemic.sclerosis|scleroderma'),('Acute respiratory distress syndrome',r'acute.respiratory.distress|\bards\b'),
('Rotator cuff tendinopathy',r'rotator.cuff'),('Hidradenitis suppurativa',r'hidradenitis'),('Idiopathic inflammatory myopathies',r'myopath|myositis'),
('OTO F',r'otoferlin|\botof\b'),('Refractory chronic cough',r'cough'),('Hypertriglyceridemia',r'hypertriglycer'),('Opioid use disorder',r'opioid'),
]

def scope_match(h,p):
    scope=h['therapeutic_scope']
    if scope=='UNRESOLVED':return False
    text=' '.join(p['conditionsModule'].get('conditions',[]))+' '+p['identificationModule'].get('briefTitle','')
    patterns=dict(DISEASE_RULES)
    patterns.update({'Cardiovascular disease prevention':r'cardiovascular|coronary|atherosclero|acute.coronary',
      'Gaucher disease type 3':r'gaucher.{0,30}(type.?3|type.?iii|gd3)',
      'Gaucher disease type 1':r'gaucher.{0,30}(type.?1|type.?i\b|gd1)',
      'OTOF-related hearing loss':r'otoferlin|otof|hearing.loss',
      'Major depressive disorder':r'major.depress|depressive.disorder|treatment.resistant.depress'})
    if scope in patterns:return bool(re.search(patterns[scope],text,re.I))
    # The automatic fallback is only a review candidate, never adjudicated entry.
    words=[w for w in re.findall('[a-z]+',scope.lower()) if len(w)>4 and w not in ['disease','associated','cancer','tumors','syndrome','positive','negative','therapy','treatment']]
    return bool(words) and all(w[:7] in text.lower() for w in words[:3])

def drug_match(h,p):
    ints=p.get('armsInterventionsModule',{}).get('interventions',[])
    evidence=[]
    for i,it in enumerate(ints):
        texts=[it.get('name','')]+it.get('otherNames',[])
        for a in h['retrieval_aliases']:
            if ' + ' in a:continue
            key=norm(a)
            if len(key)<4:continue
            for t in texts:
                tk=norm(t)
                if key==tk or (len(key)>=5 and key in tk):
                    evidence.append({'alias':a,'intervention':it['name'],'intervention_type':it.get('type'),
                        'match':'normalized_exact' if key==tk else 'name_contains_alias','arm_labels':it.get('armGroupLabels',[])})
    if ' + ' in h['focal_name']:
        whole=norm(' '.join(it.get('name','')+' '+' '.join(it.get('otherNames',[])) for it in ints))
        parts=h['focal_name'].split(' + ')
        if all(norm(x) in whole for x in parts):
            evidence.append({'alias':h['focal_name'],'intervention':'multiple component interventions; same-arm assignment requires review','match':'combination_components_present','intervention_type':None,'arm_labels':[]})
    return evidence

def main():
    acq=json.loads((D/'registry_acquisition.json').read_text());versions=collections.defaultdict(list)
    for batch in acq:
        for src in batch['pages']:
            raw=gzip.decompress((P/src['file']).read_bytes());assert hashlib.sha256(raw).hexdigest()==src['decoded_sha256']
            for i,s in enumerate(json.loads(raw).get('studies',[])):
                p=s['protocolSection'];n=p['identificationModule']['nctId']
                versions[n].append({'protocol':p,'source':{'file':src['file'],'pointer':f'/studies/{i}/protocolSection','decoded_sha256':src['decoded_sha256']}})
    # Existing pre-cutoff stop versions are preserved alongside new ones.
    byfile=collections.defaultdict(list)
    for r in inputs():byfile[r['source']['file']].append(r)
    for fn,rs in byfile.items():
        raw=gzip.decompress((P/fn).read_bytes());obj=json.loads(raw)
        for r in rs:
            assert hashlib.sha256(raw).hexdigest()==r['source']['decoded_sha256']
            p=obj['studies'][int(r['source']['pointer'].split('/')[2])]['protocolSection']
            versions[r['nct_id']].append({'protocol':p,'source':r['source']})
    canonical={}
    for n,vs in versions.items():
        def posted(v):return v['protocol']['statusModule'].get('lastUpdatePostDateStruct',{}).get('date','9999')
        good=[v for v in vs if posted(v)<=CUTOFF]
        chosen=max(good or vs,key=posted)
        canonical[n]=dict(chosen,source_version_pre_cutoff=bool(good))
    writelines(D/'all_status_registry_index.jsonl.gz',({'nct_id':n,**v} for n,v in sorted(canonical.items())))
    hs=json.loads((D/'consolidated_histories.json').read_text());outputs=[];pack=[]
    extra=json.loads((D/'supplemental_aliases.json').read_text())['aliases']
    for i,h in enumerate(hs,1):
        h['retrieval_aliases']=sorted(set(h['retrieval_aliases']+extra.get(h['focal_name'],[])))
        hits=[]
        for n,v in canonical.items():
            p=v['protocol'];matches=drug_match(h,p)
            if not matches and n not in h['stop_nct_ids']:continue
            st=p['statusModule'];design=p.get('designModule',{});en=design.get('enrollmentInfo',{})
            start=st.get('startDateStruct',{});lo,hi=date_bounds(start.get('date'))
            title=p['identificationModule'].get('briefTitle','')
            sm=scope_match(h,p)
            original=n in h['stop_nct_ids']
            # Candidates can be demoted by manual review. Actual start denotes
            # first enrollment, not first dosing. Combined phases remain unsplit.
            why=st.get('whyStopped','')
            nodose=bool(re.search(r'no subjects.{0,30}(dosed|treated)|prior to.{0,30}administration|no (subjects|patients|participants).{0,20}(enrolled|treated)',why,re.I))
            base=bool(matches and sm and v['source_version_pre_cutoff'] and lo and lo<=CUTOFF and not nodose and st['overallStatus'] not in ['WITHDRAWN','NOT_YET_RECRUITING'])
            entry=bool(base and start.get('type')=='ACTUAL' and en.get('type')=='ACTUAL' and en.get('count',0)>0)
            inclusive=bool(base and en.get('type')=='ACTUAL' and en.get('count',0)>0 and start.get('type') in ['ACTUAL',None])
            # Wrong-agent original evidence must never become entry on a title match.
            hits.append({'nct_id':n,'title':title,'conditions':p.get('conditionsModule',{}).get('conditions',[]),
                'scope_match_candidate':sm,'focal_matches':matches,'start':start,'start_bounds':[lo,hi],
                'enrollment':en,'phases':design.get('phases',[]),'status':st['overallStatus'],
                'last_update_posted':st.get('lastUpdatePostDateStruct',{}).get('date'),
                'sponsor':p.get('sponsorCollaboratorsModule',{}).get('leadSponsor',{}),
                'why_stopped':why,'source_version_pre_cutoff':v['source_version_pre_cutoff'],
                'original_stop_record':original,'explicit_nonexposure_pattern':nodose,
                'entry_review_candidate':entry,'inclusive_start_review_candidate':inclusive,
                'arms':p.get('armsInterventionsModule',{}).get('armGroups',[]),
                'healthy_volunteers_allowed':p.get('eligibilityModule',{}).get('healthyVolunteers'),
                'source':v['source']})
        candidates=sorted([r for r in hits if r['entry_review_candidate']],key=lambda r:(r['start_bounds'][0],r['nct_id']))
        inclusive_candidates=sorted([r for r in hits if r['inclusive_start_review_candidate']],key=lambda r:(r['start_bounds'][0],r['nct_id']))
        stop_known=min(r['known_by'] for r in h['source_stop_evidence'])
        later=[r for r in hits if r['focal_matches'] and r['scope_match_candidate'] and r['source_version_pre_cutoff'] and r['start_bounds'][0] and r['start_bounds'][0]>stop_known and r['status'] not in ['WITHDRAWN','UNKNOWN']]
        h.update(review_index=i,registry_hit_count=len(hits),entry_candidates=candidates,inclusive_entry_candidates=inclusive_candidates,
            later_start_candidates=later,all_trial_evidence=hits)
        outputs.append(h)
        first=candidates[0] if candidates else None
        line=f"{i:03} {h['focal_name']} | {h['therapeutic_scope']} | stops={len(h['stop_nct_ids'])} | hits={len(hits)}"
        if first:line+=f"\n FIRST {first['nct_id']} {first['start']['date']} {','.join(first['phases'])} n={first['enrollment']['count']} {first['title']} | {';'.join(first['conditions'])}"
        else:line+='\n FIRST none supported automatically'
        if later:line+='\n LATER '+ ' / '.join(f"{r['nct_id']} {r['start']['date']} {r['status']} {r['title']}" for r in later[:4])
        pack.append(line)
    dump(D/'registry_history_candidates.json',outputs)
    (D/'entry_restart_review_packet.txt').write_text('\n'.join(pack)+'\n')
    dump(D/'registry_linkage_summary.json',{'unique_trials':len(canonical),'pre_cutoff_versions':sum(v['source_version_pre_cutoff'] for v in canonical.values()),'history_groups':len(hs),'with_entry_candidates':sum(bool(h['entry_candidates']) for h in outputs),'with_later_start_candidates':sum(bool(h['later_start_candidates']) for h in outputs),'warning':'Linkage and date candidates only; manual review required. Missing match/entry/restart does not establish absence.'})
    print((D/'registry_linkage_summary.json').read_text())

if __name__=='__main__':main()
