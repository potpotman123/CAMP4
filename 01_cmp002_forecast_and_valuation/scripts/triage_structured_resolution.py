"""Separate ingredient references from programme evidence before manual review."""
import collections, hashlib, json, re
from structured_resolution_pilot import P,BASE,D,readlines,writelines,dump,norm

def main():
    products={x['vendor_product_id']:x for x in readlines(BASE/'product_identity_crosswalk.jsonl.gz')}
    review=[];alllinks=[]
    for packet in readlines(D/'sample_enrichment_packets.jsonl.gz'):
        sample=packet['sample'];r=sample['record'];p=products[r['vendor_product_id']]
        primary={norm(x) for x in p['names']+p['research_codes'] if len(norm(x))>=4}
        generic={norm(x) for x in p['generic_names'] if len(norm(x))>=4}
        seen=set();new=[]
        for l in packet['candidate_links']:
            if not l['new_to_baseline_disease_links'] or l['nct_id'] in seen:continue
            seen.add(l['nct_id']);armtypes={a['label']:a.get('type') for a in l['arm_groups']}
            specific=[];ingredient=[];synonym=[]
            for it in l['interventions']:
                # Search only complete intervention names, never free-text title
                # substrings or NCI's broad lists of synonyms for all biosimilars.
                key=norm(it.get('name',''));other={norm(x) for x in it.get('otherNames',[])}
                itmini={k:it[k] for k in ['name','type','armGroupLabels'] if k in it}
                itmini['arm_types']=sorted({armtypes.get(a,'UNKNOWN') for a in it.get('armGroupLabels',[])})
                if key in primary:specific.append(itmini)
                if key in generic:ingredient.append(itmini)
                if other & primary:synonym.append(itmini)
            flags=[]
            if not specific:flags.append('no_exact_product_or_code_in_primary_intervention_name')
            if any(z in r['scope_lane'] for z in ['generic','biosimilar']):flags.append('product_pathway_requires_separate_review')
            if not any('EXPERIMENTAL' in i['arm_types'] for i in specific+ingredient):flags.append('no_matched_experimental_intervention')
            if (l['sponsor'] or{}).get('class')!='INDUSTRY':flags.append('nonindustry_or_unspecified_lead')
            if len(l['conditions'])!=1:flags.append('multiple_condition_scope')
            if re.search(r'healthy|bioequival',l['title'] or'',re.I):flags.append('healthy_or_bioequivalence_title')
            if not l.get('enrollment') or l['enrollment'].get('type')!='ACTUAL' or not l['enrollment'].get('count',0):flags.append('no_actual_positive_enrollment')
            if (l.get('source_last_update') or{}).get('date','9999')>'2026-11-16':flags.append('source_after_cutoff')
            if len(packet['chembl_mapping']['parent_candidates'])!=1:flags.append('multiple_parent_candidates')
            rr={'candidate_pair_id':r['candidate_pair_id'],'vendor_product_id':r['vendor_product_id'],'product':r['names'],'indication':r['vendor_indication'],'split':sample['split'],
                'link':l,'specific_primary_name_matches':specific,'ingredient_primary_matches':ingredient,'secondary_synonym_matches':synonym,'flags':flags,
                'analysis_event_accepted':False,'source_warning':'Programme identity and role not established by a ChEMBL reference alone.'}
            new.append(rr);alllinks.append(rr)
        if new:
            # Fixed deterministic ranking for human-readable packet, not fitted
            # likelihood. Every one of the 51 new-link candidate pairs appears.
            new.sort(key=lambda z:(not bool(z['specific_primary_name_matches']),len(z['flags']),hashlib.sha256(z['link']['nct_id'].encode()).hexdigest()))
            review.append({'candidate_pair_id':r['candidate_pair_id'],'product':r['names'],'indication':r['vendor_indication'],'split':sample['split'],'new_links':len(new),'selected_link':new[0]})
    writelines(D/'triaged_new_links.jsonl.gz',alllinks);dump(D/'manual_review_packet.json',review)
    dump(D/'triage_summary.json',{'new_links':len(alllinks),'candidate_pairs':len(review),'exact_product_or_code_in_primary_intervention_name':sum(bool(r['specific_primary_name_matches']) for r in alllinks),'no_primary_specific_match':sum(not r['specific_primary_name_matches'] for r in alllinks),'flag_counts':dict(collections.Counter(f for r in alllinks for f in r['flags'])),'accepted_programme_events':0})
    for x in review:
        z=x['selected_link'];l=z['link']
        print(x['split'],z['vendor_product_id'],'/'.join(x['product']),x['indication'],l['nct_id'],'new='+str(x['new_links']))
        print(' ',l['title'],'|',l['phases'],'|',l['start'],'|',l['enrollment'],'|',l['sponsor'])
        print('  conditions',l['conditions'],'; specific',z['specific_primary_name_matches'],'; generic',z['ingredient_primary_matches'],'; flags',z['flags'])

if __name__=='__main__':main()
