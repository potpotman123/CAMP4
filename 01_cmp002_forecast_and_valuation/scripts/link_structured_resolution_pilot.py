"""Provenance-preserving candidates; no automatic canonical merges or outcomes."""
import collections, gzip, hashlib, json, re
from structured_resolution_pilot import P, D, S, BASE, norm, readlines, writelines, dump
from reconstruct_public_history_pilot import aliases
from clean_full_inventory import dn

def chembl_rows(endpoint,key):
    for path in sorted((S/'chembl'/endpoint).glob('page_*.json.gz')):
        raw=gzip.decompress(path.read_bytes());meta=json.loads(path.with_suffix('.meta.json').read_text())
        assert hashlib.sha256(raw).hexdigest()==meta['sha256_decoded']
        for i,r in enumerate(json.loads(raw)[key]):yield r,str(path.relative_to(P)),i

def main():
    acquired=json.loads((D/'chembl_acquisition.json').read_text())
    molecules={};index=collections.defaultdict(set)
    for r,src,i in chembl_rows('molecule','molecules'):
        cid=r['molecule_chembl_id'];assert cid not in molecules
        r=dict(r,source_file=src,source_pointer='/molecules/'+str(i));molecules[cid]=r
        for a in [r.get('pref_name')]+[x.get('molecule_synonym') for x in r.get('molecule_synonyms',[])]:
            if a and len(norm(a))>=4:index[norm(a)].add(cid)
    assert len(molecules)==acquired['tables'][0]['total']
    drugs=[];byparent=collections.defaultdict(list);drugids=set()
    for r,src,i in chembl_rows('drug_indication','drug_indications'):
        assert r['drugind_id'] not in drugids;drugids.add(r['drugind_id'])
        r=dict(r,source_file=src,source_pointer='/drug_indications/'+str(i))
        drugs.append(r);byparent[r['parent_molecule_chembl_id']].append(r)
    assert len(drugs)==acquired['tables'][1]['total']
    products={r['vendor_product_id']:r for r in readlines(BASE/'product_identity_crosswalk.jsonl.gz')}
    mappings={};stats=collections.Counter()
    for pid,p in products.items():
        matches=[];parents=set()
        for a in aliases(p):
            ids=index.get(a['key'],set())
            for cid in sorted(ids):
                m=molecules[cid];reported_parent=(m.get('molecule_hierarchy') or {}).get('parent_chembl_id');parent=reported_parent or cid;parents.add(parent)
                matches.append({'vendor_alias':a,'chembl_id':cid,'parent_chembl_id':parent,'parent_hierarchy_reported':bool(reported_parent),'chembl_name':m.get('pref_name'),'molecule_type':m.get('molecule_type'),'source_file':m['source_file'],'source_pointer':m['source_pointer']})
        rr={'vendor_product_id':pid,'names':p['names'],'generic_names':p['generic_names'],'research_codes':p['research_codes'],'parent_candidates':sorted(parents),'matches':matches,
            'status':'unique_parent_candidate' if len(parents)==1 else 'ambiguous_multiple_parents' if parents else 'no_exact_match',
            'canonical_identity_accepted':False,'warning':'A parent ingredient match does not identify formulation, biosimilar, vector or combination programme; source max_phase is not a dated transition or FDA approval.'}
        mappings[pid]=rr;stats[rr['status']]+=1
    writelines(D/'chembl_product_candidates.jsonl.gz',mappings.values())
    diseases=json.loads((BASE/'disease_crosswalk.json').read_text());meshterms=collections.defaultdict(set)
    for r in drugs:
        if r.get('mesh_id') and r.get('mesh_heading'):meshterms[dn(r['mesh_heading'])].add(r['mesh_id'])
    sample=json.loads((D/'fixed_sample.json').read_text())['records']
    sample_parents=set(c for x in sample for c in mappings[x['record']['vendor_product_id']]['parent_candidates'])
    needed=set()
    for parent in sample_parents:
        for r in byparent[parent]:
            for ref in r.get('indication_refs',[]):needed.update(re.findall(r'NCT\d{8}',ref.get('ref_id','')))
    # One scan supplies a reusable term dictionary and source-linked trial packets.
    cached={};trial_n=0
    for file in sorted((P/'sources/full_inventory_2026-12-01/registry').glob('page_*.json.gz')):
        js=json.loads(gzip.decompress(file.read_bytes()))
        for ti,s in enumerate(js['studies']):
            trial_n+=1;p=s['protocolSection'];n=p['identificationModule']['nctId'];derived=s.get('derivedSection',{}).get('conditionBrowseModule',{})
            for m in derived.get('meshes',[]):meshterms[dn(m['term'])].add(m['id'])
            if n in needed:
                cached[n]={'nct_id':n,'source_file':str(file.relative_to(P)),'source_pointer':'/studies/'+str(ti),'protocolSection':p,'condition_meshes':derived.get('meshes',[])}
    assert trial_n==468712
    disease_maps={}
    for d in diseases:
        named=set().union(*(meshterms.get(a,set()) for a in d['aliases'])) if d['aliases'] else set()
        orphan=set(d['exact_mesh'])
        disease_maps[d['indication_id']]={'indication_id':d['indication_id'],'vendor_label':d['vendor_label'],'vendor_aliases':d['aliases'],'broad_indication':d['broad_or_unspecified'],
            'orphanet_exact_mesh_ids':sorted(orphan),'exact_term_mesh_candidates':sorted(named),'mesh_ids':sorted(orphan|named),
            'method':'Orphanet exact cross-reference plus exact normalized preferred MeSH terms observed in cached CTG/ChEMBL; ancestors not used; not an assertion that every indexed trial has a single disease scope.',
            'rarity_changed':False}
    dump(D/'disease_mesh_candidates.json',list(disease_maps.values()))
    writelines(D/'sample_registry_sources.jsonl.gz',cached.values())
    old=collections.defaultdict(set)
    sample_ids={x['record']['candidate_pair_id'] for x in sample}
    sample_fd=collections.defaultdict(list)
    for x in sample:
        r=x['record'];sample_fd[(products[r['vendor_product_id']]['ingredient_family_id'],r['indication_id'])].append(r['candidate_pair_id'])
    for e in readlines(BASE/'registry_family_disease_events.jsonl.gz'):
        for cid in sample_fd.get((e['family'],e['indication_id']),[]):old[cid].add(e['nct_id'])
    packets=[];newlinks=0
    for x in sample:
        r=x['record'];mp=mappings[r['vendor_product_id']];dm=disease_maps[r['indication_id']];mm=set(dm['mesh_ids']);links=[]
        for parent in mp['parent_candidates']:
            for dr in byparent[parent]:
                names={dn(dr.get('mesh_heading') or ''),dn(dr.get('efo_term') or '')}
                disease_match=(bool(dr.get('mesh_id') in mm) or bool(names & set(dm['vendor_aliases']))) and not r['broad_indication']
                if not disease_match:continue
                for ref in dr.get('indication_refs',[]):
                    for nct in sorted(set(re.findall(r'NCT\d{8}',ref.get('ref_id','')))):
                        t=cached.get(nct);p=t['protocolSection'] if t else {};st=p.get('statusModule',{});des=p.get('designModule',{})
                        links.append({'chembl_drugind_id':dr['drugind_id'],'parent_chembl_id':parent,'mesh_id':dr.get('mesh_id'),'efo_id':dr.get('efo_id'),'source_file':dr['source_file'],'source_pointer':dr['source_pointer'],'nct_id':nct,
                            'new_to_baseline_disease_links':nct not in old[r['candidate_pair_id']],'registry_cached':bool(t),'title':p.get('identificationModule',{}).get('briefTitle'),'conditions':p.get('conditionsModule',{}).get('conditions',[]),'phases':des.get('phases',[]),'start':st.get('startDateStruct'),
                            'status':st.get('overallStatus'),'why_stopped':st.get('whyStopped'),'sponsor':p.get('sponsorCollaboratorsModule',{}).get('leadSponsor'),
                            'interventions':p.get('armsInterventionsModule',{}).get('interventions',[]),'arm_groups':p.get('armsInterventionsModule',{}).get('armGroups',[]),
                            'enrollment':des.get('enrollmentInfo'),'source_last_update':st.get('lastUpdatePostDateStruct'),
                            'programme_event_accepted':False})
        distinct={l['nct_id'] for l in links};new=distinct-old[r['candidate_pair_id']];newlinks+=len(new)
        packets.append({'sample':x,'chembl_mapping':mp,'disease_mapping':dm,'baseline_nct_ids':sorted(old[r['candidate_pair_id']]),'candidate_links':links,'distinct_nct_ids':sorted(distinct),'new_nct_ids':sorted(new),'accepted_new_programme_outcomes':0})
    writelines(D/'sample_enrichment_packets.jsonl.gz',packets)
    strata={}
    for split in ['development','holdout','control']:
        rs=[r for r in packets if r['sample']['split']==split]
        strata[split]={'n':len(rs),'exact_parent_candidate':sum(bool(r['chembl_mapping']['parent_candidates']) for r in rs),'disease_link_candidates':sum(bool(r['distinct_nct_ids']) for r in rs),'additional_disease_link_candidates':sum(bool(r['new_nct_ids']) for r in rs),'new_trial_pair_links':sum(len(r['new_nct_ids']) for r in rs)}
    dump(D/'linkage_summary.json',{'molecules':len(molecules),'drug_indications':len(drugs),'all_inventory_product_mapping':dict(stats),'disease_labels_with_mesh_candidates':sum(bool(x['mesh_ids']) for x in disease_maps.values()),'cached_trials_scanned':trial_n,'sample_unique_referenced_trials':len(needed),'sample_trials_found_in_cache':len(cached),'split_results':strata,'new_sample_trial_pair_candidates':newlinks,'validated_programme_outcomes':0,'new_pos_estimate':None,'limitations':['Current source for identity/disease/trial discovery; not historical as-of outcome evidence','Trial links require intervention, formulation, disease-scope, comparator and timing review','Sample holdout is separated from development; no parameter fitting performed','Not a random estimate of entire inventory coverage; strata/controls must not be pooled as such']})
    print(json.dumps(json.loads((D/'linkage_summary.json').read_text()),indent=2))

if __name__=='__main__':main()
