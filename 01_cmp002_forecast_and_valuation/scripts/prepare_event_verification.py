"""Prepare a bounded, reproducible verification packet from cached data only."""
import collections,gzip,hashlib,json,re
from pathlib import Path
from reconstruct_public_history_pilot import P, readlines,writelines,dump,norm

D=P/'data/event_verification_2026-12-02'
E=P/'data/evaluate_enrichment_2026-12-02'
OLD=P/'data/structured_resolution_pilot'

def extract_ids(x):
    out=set()
    if isinstance(x,dict):
        cp=x.get('candidate_pair_id')
        if cp:out.add(cp)
        for v in x.values():out.update(extract_ids(v))
    elif isinstance(x,list):
        for v in x:out.update(extract_ids(v))
    return out

def bucket(r):
    s=' '.join(r['raw_ww_statuses']).lower()
    if 'marketed' in s or 'approved' in s:return 'approval_claim'
    if 'abandon' in s and 'phase' in s:return 'clinical_stop_claim'
    if 'phase' in s and 'abandon' not in s:return 'active_clinical_claim'
    return 'mixed_or_other_claim'

def recommendation(link,r,trial):
    s=trial['protocolSection'] if trial else {}
    arms={a['label']:a['type'] for a in s.get('armsInterventionsModule',{}).get('armGroups',[])}
    hits=link.get('exact_product_or_research_alias_hits',[])
    focal=any(h['registry_field']=='name' and any(arms.get(a)=='EXPERIMENTAL' for a in h['intervention'].get('armGroupLabels',[])) for h in hits)
    tests={
        'primary_name_in_experimental_arm':focal,
        'exact_disease_text':link.get('exact_indication_text_match',False),
        'industry_lead':(link.get('lead_sponsor') or {}).get('class')=='INDUSTRY',
        'actual_positive_enrollment':(link.get('enrollment') or {}).get('type')=='ACTUAL' and (link.get('enrollment') or {}).get('count',0)>0,
        'actual_start':(link.get('start') or {}).get('type')=='ACTUAL',
        'pre_cutoff_version':link.get('registry_version_not_later_than_cutoff',False),
        'no_known_identity_quarantine':not r['structured_enrichment']['identity_correction_id'],
        'no_healthy_title':not re.search(r'healthy (?:volunteer|subject|participant)',s.get('identificationModule',{}).get('briefTitle',''),re.I),
    }
    return all(tests.values()),tests

def main():
    D.mkdir(parents=True,exist_ok=True)
    mask={r['candidate_pair_id']:r['product_signal_enriched_mask'] for r in readlines(E/'candidate_funnel_membership.jsonl.gz')}
    rows={r['candidate_pair_id']:r for r in readlines(E/'enriched_full_inventory.jsonl.gz')}
    ids={cp for cp,m in mask.items() if m[5] is True}
    prior=json.loads((P/'data/pos_audit/program_ledger.json').read_text())
    older=json.loads((P/'data/programme_histories_467_2026-12-01/selected_panel_rerun_observations.json').read_text())
    refnames=collections.defaultdict(list)
    for r in prior:refnames[norm(r['asset'])].append(r)
    productids={rows[cp]['vendor_product_id'] for cp in ids}
    products={}
    for r in readlines(E/'product_facts.jsonl.gz'):
        aliases=[]
        for k in ['Product','Generic Name','Research Codes']:
            for x in r['vendor_fields'].get(k,[]):aliases.extend(x['value'].split(';'))
        keys={norm(a.strip()) for a in aliases}
        keys.update(k[:-6] for k in list(keys) if k.endswith('sodium'))
        known=sorted(keys&set(refnames))
        if r['vendor_product_id'] in productids or known:
            r['prior_asset_alias_hits']=known;products[r['vendor_product_id']]=r
    known_extra={cp for cp,r in rows.items() if r['vendor_product_id'] in products and cp not in ids}
    wanted=ids|known_extra
    cards={cp:dict(record=rows[cp],funnel_mask=mask[cp],in_33=cp in ids,
        product=products[rows[cp]['vendor_product_id']],pair=None,prior_asset_histories=[],registry_candidates=[]) for cp in wanted}
    for r in readlines(E/'pair_enrichment.jsonl.gz'):
        if r['candidate_pair_id'] in cards:cards[r['candidate_pair_id']]['pair']=r
    family_to_cp=collections.defaultdict(list)
    for cp,c in cards.items():
        family_to_cp[c['record']['candidate_ingredient_disease_family']].append(cp)
        for a in c['product']['prior_asset_alias_hits']:c['prior_asset_histories'].extend(refnames[a])
    target_ncts=set();pointers={}
    for c in cards.values():
        for r in c['prior_asset_histories']:
            if r.get('entry_trial'):target_ncts.add(r['entry_trial'])
        for x in (c['pair'] or {}).get('vendor_fields',{}).get('Indication Comment',[]):
            target_ncts.update('NCT'+n for n in re.findall(r'\bNCT\s*(\d{8})',x['value']))
    for r in readlines(P/'data/full_inventory_2026-12-01/registry_family_disease_events.jsonl.gz'):
        k=r['family']+'|'+r['indication_id']
        for cp in family_to_cp.get(k,[]):
            cards[cp]['registry_candidates'].append(r);target_ncts.add(r['nct_id'])

    # Never silently call a re-used product a fresh audit observation.
    excluded=set();exclusion_sources=[]
    for folder in ['data/structured_resolution_pilot','data/evaluate_enrichment_2026-12-02',
        'data/evaluate_cleaning_2026-12-01','data/full_inventory_2026-12-01',
        'data/pos_all_drugs_expansion','data/public_history_reconstruction_2026-12-01',
        'data/failed_unresolved_expansion_2026-12-01','data/programme_histories_467_2026-12-01']:
        for f in (P/folder).glob('*.json'):
            if any(k in f.name for k in ['sample','manual','review','accepted_scoped']):
                x=json.loads(f.read_text());got=extract_ids(x)
                if got:excluded.update(got);exclusion_sources.append(str(f.relative_to(P)))
    excluded.update(wanted)
    excluded_pids={cp.split('-')[1] for cp in excluded}
    trials={r['nct_id']:r for r in readlines(E/'comment_trial_registry_sources.jsonl.gz')}
    bins=collections.defaultdict(list)
    for link in readlines(E/'comment_trial_links.jsonl.gz'):
        r=rows[link['candidate_pair_id']]
        if r['vendor_product_id'] in excluded_pids:continue
        yes,tests=recommendation(link,r,trials.get(link['nct_id']))
        item={'record':r,'link':link,'rule_v1_recommendation':'priority_review' if yes else 'requires_resolution',
            'rule_tests':tests,'trial':trials.get(link['nct_id'])}
        bins[(bucket(r),yes)].append(item)
    chosen=[];seen=set()
    for k,items in sorted(bins.items()):
        order=sorted(items,key=lambda r:hashlib.sha256(('event-verification-v1|'+r['record']['candidate_pair_id']+'|'+r['link']['nct_id']).encode()).hexdigest())
        n=0
        for r in order:
            pid=r['record']['vendor_product_id']
            if pid in seen:continue
            chosen.append(r);seen.add(pid);n+=1
            if n==4:break
    # Fill sparse-stratum deficits from the remaining hash order, retaining strata.
    allitems=sorted((r for xs in bins.values() for r in xs),key=lambda r:hashlib.sha256(('fill-v1|'+r['record']['candidate_pair_id']+'|'+r['link']['nct_id']).encode()).hexdigest())
    for r in allitems:
        if len(chosen)>=32:break
        pid=r['record']['vendor_product_id']
        if pid not in seen:chosen.append(r);seen.add(pid)
    assert len(chosen)==32
    dump(D/'fresh_trial_link_sample.json',{'design':'Frozen deterministic stratified sample of 32 previously unreviewed products from explicit-NCT-reference candidates; not all-inventory recall sample',
        'exclusion_sources':exclusion_sources,'excluded_prior_product_count':len(excluded_pids),
        'available_strata':{str(k):len(v) for k,v in bins.items()},'records':chosen})
    target_ncts.update(r['link']['nct_id'] for r in chosen)
    # Broader product-code discovery, retaining ambiguous code hits for review.
    alias_lookup=collections.defaultdict(set)
    for pid,p in products.items():
        for k in ['Product','Generic Name','Research Codes']:
            for x in p['vendor_fields'].get(k,[]):
                for a in x['value'].split(';'):
                    if len(norm(a))>=4:alias_lookup[norm(a)].add(pid)
    cache={};extra=collections.defaultdict(set)
    for path in sorted((P/'sources/full_inventory_2026-12-01/registry').glob('page_*.json.gz')):
        with gzip.open(path,'rt') as f:data=json.load(f)
        for i,r in enumerate(data['studies']):
            s=r['protocolSection'];n=s['identificationModule']['nctId'];hits=set()
            for v in s.get('armsInterventionsModule',{}).get('interventions',[]):
                for a in [v.get('name','')]+v.get('otherNames',[]):hits.update(alias_lookup.get(norm(a),set()))
            if n in target_ncts or hits:
                cache[n]={'nct_id':n,'source_file':str(path.relative_to(P)),'source_pointer':'/studies/'+str(i),'protocolSection':s}
                for pid in hits:extra[pid].add(n)
    for cp,c in cards.items():c['product_alias_trial_candidates']=sorted(extra[c['record']['vendor_product_id']])
    dump(D/'aso_review_cards.json',[cards[k] for k in sorted(cards)])
    writelines(D/'target_registry_sources.jsonl.gz',(cache[k] for k in sorted(cache)))
    dump(D/'preparation_summary.json',{'original_screen_candidates':len(ids),'additional_reference_candidates':len(known_extra),
        'product_entities':len(products),'cached_trials_retained':len(cache),'fresh_sample':len(chosen),
        'new_network_requests':0,'all_original_inventory_records_preserved':len(rows)})
    print(json.dumps(json.loads((D/'preparation_summary.json').read_text()),indent=2))

if __name__=='__main__':main()
