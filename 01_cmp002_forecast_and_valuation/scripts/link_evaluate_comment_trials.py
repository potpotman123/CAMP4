"""Use explicit trial IDs in the full export, reusing the existing registry cache."""
import collections
import gzip
import json
import re
from reconstruct_public_history_pilot import P, readlines, writelines, dump, norm

D = P/'data/evaluate_enrichment_2026-12-02'
B = P/'data/full_inventory_2026-12-01'
CODE_GROUPS = {
    '63957': ['KPG121'], '15805': ['YH12852','PCS12852'],
    '18057': ['ALT801','N801','c264scTCRIL2'], '61663': ['CTP692','deutarserine'],
    '201034': ['jacifusen','ION363'], '224079': ['NIO752'],
}


def main():
    refs = {}; aliases = {}; pp = {}
    for p in readlines(D/'product_facts.jsonl.gz'):
        pid=p['vendor_product_id']; f=p['vendor_fields']
        aa = collections.defaultdict(set)
        for k in ['Product','Research Codes','Other Brand Names']:
            for item in f.get(k,[]):
                for x in item['value'].split(';'):
                    if len(norm(x))>=4: aa[norm(x)].add(k)
        aliases[pid]=aa
    for r in readlines(D/'enriched_full_inventory.jsonl.gz'):
        pp[r['candidate_pair_id']]={k:r[k] for k in ['vendor_product_id','names','vendor_indication',
            'candidate_ingredient_disease_family','indication_id']}
    for r in readlines(D/'comment_leads.jsonl.gz'):
        cp=r['candidate_pair_id']
        if not cp: continue
        for n in re.findall(r'\bNCT\s*(\d{8})\b',r['text'],re.I):
            refs.setdefault((cp,'NCT'+n),[]).append({'comment_id':r['comment_id'],
                'source_record':r['first_source_record']})
    targets={n for cp,n in refs}
    # Prior family links are only a novelty comparator, not ground truth.
    prior=set()
    for r in readlines(B/'registry_family_disease_events.jsonl.gz'):
        if r['nct_id'] in targets:
            prior.add((r['family']+'|'+r['indication_id'],r['nct_id']))
    code_lookup=collections.defaultdict(set)
    for pid,cc in CODE_GROUPS.items():
        for c in cc: code_lookup[norm(c)].add(pid)
    cache={}; corrected=[]; scanned=0
    for path in sorted((P/'sources/full_inventory_2026-12-01/registry').glob('page_*.json.gz')):
        with gzip.open(path,'rt') as f: data=json.load(f)
        for i,r in enumerate(data['studies']):
            scanned+=1; s=r['protocolSection']; n=s['identificationModule']['nctId']
            ints=s.get('armsInterventionsModule',{}).get('interventions',[])
            matched=set()
            for v in ints:
                # Only explicit names and aliases, no substring matching of titles.
                for a in [v.get('name','')]+v.get('otherNames',[]): matched.update(code_lookup.get(norm(a),set()))
            if n in targets or matched:
                item={'nct_id':n,'source_file':str(path.relative_to(P)), 'source_pointer':'/studies/'+str(i),
                    'protocolSection':s,'condition_meshes':r.get('derivedSection',{}).get('conditionBrowseModule',{}).get('meshes',[])}
                cache[n]=item
                if matched: corrected.append({'nct_id':n,'vendor_product_ids':sorted(matched),
                    'identity_accepted':False,'warning':'Code collision possible; sponsor, mechanism and indication must be checked'})
    writelines(D/'comment_trial_registry_sources.jsonl.gz',(cache[k] for k in sorted(cache)))
    dump(D/'identity_case_cached_trial_candidates.json',corrected)
    counts=collections.Counter(); rows=[]
    for (cp,n),source in sorted(refs.items()):
        p=pp[cp]; row={'candidate_pair_id':cp,'vendor_product_id':p['vendor_product_id'],
            'names':p['names'],'vendor_indication':p['vendor_indication'],'nct_id':n,'comment_references':source,
            'present_in_registry_cache':n in cache,
            'already_in_prior_family_disease_links':(p['candidate_ingredient_disease_family'],n) in prior,
            'new_accepted_identity_or_phase_event':False}
        counts['pair_trial_references']+=1
        counts['already_in_prior_family_disease_links']+=row['already_in_prior_family_disease_links']
        if n in cache:
            r=cache[n];s=r['protocolSection'];st=s['statusModule']; ds=s['designModule'];
            ints=s.get('armsInterventionsModule',{}).get('interventions',[])
            aa=aliases[p['vendor_product_id']]; hits=[]
            for v in ints:
                for field,ns in [('name',[v.get('name','')]),('otherNames',v.get('otherNames',[]))]:
                    for a in ns:
                        if norm(a) in aa:hits.append({'registry_field':field,'registry_value':a,
                            'vendor_alias_fields':sorted(aa[norm(a)]),'intervention':v})
            conditions=s.get('conditionsModule',{}).get('conditions',[])
            disease=norm(p['vendor_indication']) in {norm(c) for c in conditions}
            update=st.get('lastUpdatePostDateStruct',{}).get('date','')
            row.update(source_file=r['source_file'],source_pointer=r['source_pointer'],
                exact_product_or_research_alias_hits=hits, exact_indication_text_match=disease,
                conditions=conditions, phases=ds.get('phases',[]),
                enrollment=ds.get('enrollmentInfo'),start=st.get('startDateStruct'),
                overall_status=st.get('overallStatus'),why_stopped=st.get('whyStopped'),
                lead_sponsor=s.get('sponsorCollaboratorsModule',{}).get('leadSponsor'),
                registry_version_not_later_than_cutoff=bool(update and update<='2026-11-16'))
            counts['references_found_in_cache']+=1
            counts['found_not_in_prior_family_disease_links']+=not row['already_in_prior_family_disease_links']
            counts['references_with_exact_product_or_research_alias']+=bool(hits)
            counts['references_with_exact_indication_text']+=disease
            counts['references_with_both_exact_signals']+=bool(hits) and disease
        else: counts['references_missing_from_cache']+=1
        rows.append(row)
    writelines(D/'comment_trial_links.jsonl.gz',rows)
    dump(D/'comment_trial_linkage_summary.json',dict(counts=counts,source_pairs=len({cp for cp,n in refs}),
        source_trial_ids=len(targets),found_source_trial_ids=len(targets&set(cache)),
        source_pairs_with_found_reference=len({r['candidate_pair_id'] for r in rows if r['present_in_registry_cache']}),
        source_pairs_with_found_reference_not_in_prior_links=len({r['candidate_pair_id'] for r in rows if r['present_in_registry_cache'] and not r['already_in_prior_family_disease_links']}),
        cached_registry_trials_scanned=scanned,new_network_requests=0,
        warning='Vendor citation establishes a lead, not correct drug role, disease equivalence, first clinical entry or programme outcome. Existing family links may themselves be wrong.',
        missing_trial_ids=sorted(targets-set(cache))))
    print(json.dumps(json.loads((D/'comment_trial_linkage_summary.json').read_text()),indent=2),flush=True)


if __name__=='__main__':main()
