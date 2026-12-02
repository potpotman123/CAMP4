"""Reconcile the full master, quantify the original funnel's coverage and gates."""
import collections,gzip,hashlib,html,json
from pathlib import Path
from reconstruct_public_history_pilot import P,BASE,readlines,writelines,dump
from clean_full_inventory import D

def both(*v):
    return False if any(x is False for x in v) else None if any(x is None for x in v) else True
def either(*v):
    return True if any(x is True for x in v) else False if all(x is False for x in v) else None
def invert(x):return None if x is None else not x

def tiers(r,rare):
    # This is a SCREEN of all source candidates, not a PoS-ready clinical cohort.
    clinical=False if r['scope_lane'] in {'diagnostic_review','generic_path_review'} else True if r['vendor_clinical_signal'] or r['registry_strict_phase_anchor_count'] else None
    xs=[clinical]
    for f in [rare,invert(r['oncology']),r['cns'],r['gene_rna'],r['aso'],r['intrathecal'],r['protein_restoration'],r['closest_ndd_mechanism']]:xs.append(both(xs[-1],f))
    return xs

LABELS=['All therapeutic clinical-programme candidates','All rare-disease candidates, including oncology','Non-oncology rare disease','Above + CNS','Above + gene/RNA medicine','Above + ASO','Above + intrathecal','Above + protein restoration','Above + closest neurodevelopmental mechanism']

def main():
    rs=list(readlines(D/'full_inventory_history_master.jsonl.gz'));original=list(readlines(BASE/'candidate_programmes.jsonl.gz'))
    orig={x['candidate_pair_id']:x for x in original}
    checks=[]
    def ck(name,value):
        checks.append(dict(check=name,passed=bool(value)));assert value,name
    ck('every original candidate exactly once',len(rs)==len(orig)==199342 and len({r['candidate_pair_id'] for r in rs})==len(rs))
    ck('all original source memberships unchanged',all(r['source_rows']==orig[r['candidate_pair_id']]['source_rows'] for r in rs))
    ck('350769 raw source rows retained',sum(len(r['source_rows']) for r in rs)==350769)
    ck('all accepted prior current statuses retained',all(r['accepted_current_status']==p.get('adjudicated_current_status') for r,p in zip(rs,readlines(P/'data/programme_histories_467_2026-12-01/full_inventory_history_overlay.jsonl.gz'))))
    configs={
       'US_point_prevalence':lambda r:r['rare_us'],
       'US_or_Europe_point_prevalence':lambda r:either(r['rare_us'],r['rare_eu']),
       'Orphanet_reference_screen':lambda r:r['orphanet_reference']}
    funnels={};members={};mat=[]
    for name,rare in configs.items():
        masks=[tiers(r,rare(r)) for r in rs];table=[]
        for i,label in enumerate(LABELS):
            passed=[r for r,m in zip(rs,masks) if m[i] is True]
            unknown=sum(m[i] is None for m in masks);failed=sum(m[i] is False for m in masks)
            ck(name+' partition '+str(i),len(passed)+unknown+failed==len(rs))
            if i:ck(name+' nested '+str(i),all(m[i] is not True or m[i-1] is True for m in masks))
            table.append(dict(layer=i,label=label,screen_pass=len(passed),screen_unknown=unknown,screen_fail=failed,
                ingredient_disease_families=len({r['candidate_ingredient_disease_family'] for r in passed}),
                with_any_registry_product_match=sum(r['registry_product_trial_count']>0 for r in passed),
                with_exact_indication_links=sum(r['registry_indication_link_count']>0 for r in passed),
                with_strict_phase_anchor=sum(r['registry_strict_phase_anchor_count']>0 for r in passed),
                first_strict_observation_2010_2024=sum(r['observed_entry_window']=='2010_2024_observed' for r in passed),
                validated_pos=None,examples=[dict(names=r['names'],indication=r['vendor_indication'],candidate_pair_id=r['candidate_pair_id']) for r in sorted(passed,key=lambda r:hashlib.sha256(r['candidate_pair_id'].encode()).hexdigest())[:5]]))
            members[name+'|'+str(i)]=[r['candidate_pair_id'] for r in passed]
        funnels[name]=table
        for r,m in zip(rs,masks):mat.append(dict(candidate_pair_id=r['candidate_pair_id'],definition=name,membership=m))
    writelines(D/'funnel_membership_all_candidates.jsonl.gz',mat)
    dump(D/'funnel_member_ids.json',members)
    branches=[]
    for label,pred in [('All CNS, regardless of rarity',lambda r:r['cns'] is True),('Alzheimer disease',lambda r:r['vendor_indication']=="Alzheimer's disease"),('Other CNS',lambda r:r['cns'] is True and r['vendor_indication']!="Alzheimer's disease")]:
        selected=[r for r in rs if tiers(r,None)[0] is True and pred(r)]
        branches.append(dict(label=label,candidates=len(selected),with_exact_indication_links=sum(r['registry_indication_link_count']>0 for r in selected),with_strict_phase_anchor=sum(r['registry_strict_phase_anchor_count']>0 for r in selected),validated_pos=None))
    coverage=collections.Counter();outcome_claims=collections.Counter();strata=collections.defaultdict(collections.Counter)
    for r in rs:
        bucket='strict_phase_anchor' if r['registry_strict_phase_anchor_count'] else 'indication_links_without_strict_anchor' if r['registry_indication_link_count'] else 'product_only' if r['registry_product_trial_count'] else 'no_exact_registry_link'
        coverage[bucket]+=1
        status='vendor_approval_date' if r['vendor_indication_approval_dates'] else 'vendor_abandoned' if any('Abandoned' in s for s in r['raw_ww_statuses']) else 'vendor_clinical_other' if r['vendor_clinical_signal'] else 'no_vendor_clinical_signal'
        strata[status][bucket]+=1
        outcome_claims['accepted_current_status']+=r['accepted_current_status'] is not None
        outcome_claims['vendor_indication_approval_date']+=bool(r['vendor_indication_approval_dates'])
        outcome_claims['product_level_FDA_match']+=r['regulatory_product_match_count']>0
        outcome_claims['strict_anchor_after_prior_FDA_product_approval']+=r['first_anchor_after_product_approval']
        outcome_claims['strict_anchor_after_prior_vendor_indication_approval']+=r['first_anchor_after_vendor_indication_approval']
    # Export action queues over the entire inventory, not only stopped trials.
    queues=collections.defaultdict(list)
    for r in rs:
        cp=r['candidate_pair_id']
        if r['identity_family_size']>1:queues['ingredient_family_originator_formulation_review'].append(cp)
        if r['broad_indication']:queues['specific_indication_required'].append(cp)
        if r['rare_us'] is None:queues['US_rarity_not_resolved'].append(cp)
        if r['registry_product_trial_count'] and not r['registry_indication_link_count']:queues['molecule_found_indication_not_linked'].append(cp)
        if r['registry_strict_phase_anchor_count']:queues['phase_episode_outcome_adjudication'].append(cp)
        if r['vendor_clinical_signal'] and not r['registry_product_trial_count']:queues['clinical_claim_no_exact_registry_alias'].append(cp)
    dump(D/'full_inventory_action_queues.json',dict(queues))
    result=dict(unit='unadjudicated vendor-product/indication candidates; not programme denominator n',
        inventories=199342,funnels=funnels,independent_cns_branches=branches,exclusive_registry_coverage=dict(coverage),
        coverage_by_vendor_status={k:dict(v) for k,v in strata.items()},outcome_evidence_counts=dict(outcome_claims),
        queue_sizes={k:len(v) for k,v in queues.items()},
        no_new_pos_reason='Indication-specific programme failure and FDA approval events, registration intent and final identity/entry eligibility remain incomplete. Neither a completed/terminated trial nor a current vendor phase supplies the missing transition denominator.')
    dump(D/'full_funnel_results.json',result)
    links=json.loads((D/'registry_linkage_summary.json').read_text());clean=json.loads((D/'cleaning_summary.json').read_text())
    fda=json.loads((D/'fda_action_linkage_summary.json').read_text())
    result['FDA_action_linkage']=fda
    dump(D/'full_funnel_results.json',result)
    lines=['Full 199,342-candidate inventory: cleaning, all-status registry coverage and original funnel','1 December 2026 | Project 1 | FDA outcome cutoff 16 November 2026','',
      'WHAT THIS INVENTORY-WIDE PASS COMPLETED',
      f"All {len(rs):,} candidates and 350,769 raw rows preserved; all 116,650 product entities and 853 disease labels processed.",
      f"All {links['registry_counts']['trials']:,} interventional registry trials acquired without development-status sampling.",
      'Exact alias/disease linkage evaluated across the entire inventory. Orphanet references and the frozen Drugs@FDA product index applied globally.',
      f"{clean['mechanical_duplicate_family_members']:,} excess ingredient/disease family members flagged; not blindly deleted or merged.",
      f"{links['ordered_advancement_candidates']:,} distinct ordered Phase I-to-II / II-to-III registry advancement candidates assembled, with both trial identifiers and dates.",
      f"{fda['counts']['pairs_with_matching_NDA_BLA_action_date']:,} vendor indication-approval claims matched to an FDA application/action date; {fda['counts']['pairs_with_matching_action_and_label_link']:,} also have a linked label. These remain indication-validation candidates.",
      '', 'WHAT IS NOT FINISHED',
      'This is a cleaned and evidence-linked inventory, not 199,342 adjudicated drug-indication development histories.',
      'No new all-drug/rare/CNS PoS is reported. The old 319-molecule estimates are not the expanded result.',
      result['no_new_pos_reason'],'', 'EXCLUSIVE COVERAGE OF EVERY CANDIDATE']
    lines += [f'{k}: {v:,}' for k,v in coverage.items()]
    lines += ['', 'ORIGINAL NESTED FUNNEL: ORPHANET REFERENCE SCREEN',
        'These are screen counts, not independent clinical-programme sample sizes. Unknown means not excluded.',
        'Layer | pass | unknown | exact disease/trial links | strict phase anchors | first observed 2010-2024']
    for r in funnels['Orphanet_reference_screen']:
        lines.append(f"{r['label']} | {r['screen_pass']:,} | {r['screen_unknown']:,} | {r['with_exact_indication_links']:,} | {r['with_strict_phase_anchor']:,} | {r['first_strict_observation_2010_2024']:,}")
    lines += ['', 'RARITY DEFINITION SENSITIVITY',
        'The data file also contains stricter US and US/Europe point-prevalence screens. These have large unknown pools, particularly when rare disease evidence is incidence rather than prevalence. Orphanet membership alone is not proof of US prevalence under 200,000.',
        '', 'BOTTLENECK',
        'The files and computation are tractable. The bottleneck is evidence connecting the correct molecule, disease, clinical phase and programme outcome.',
        'First-dose reconstruction is needed for time-to-approval, not universally for phase-transition analysis. However, a phase-transition estimate still requires both advancements and programme-level failures, in a defined period. Counting only easily linked/resolved histories would select on documentation.',
        'FDA product approval may concern another disease; an experimental intervention can be an already marketed medicine; a terminated trial may coexist with continuing development; healthy-volunteer Phase I cannot be assigned indiscriminately to every indication.',
        '', 'NEXT HIGHEST-VALUE STEP',
        'Use the full inventory action queues and the ordered phase anchors for programme-level outcome adjudication, balanced across approvals, abandoned claims and other clinical claims. Seek a historical event export or equivalent curated source; a current-status export alone cannot recreate BIO.',
        'Do not return to another failure-only subset or append those records to the selected 319. Broader discovery is now available for every inventory candidate.',
        '', 'FILES',
        'data/full_inventory_2026-12-01/full_inventory_history_master.jsonl.gz — every original candidate and its current evidence coverage',
        'data/full_inventory_2026-12-01/phase_advancement_candidates.jsonl.gz — paired dated registry anchors',
        'data/full_inventory_2026-12-01/full_funnel_results.json — all nested screens, unknowns and independent CNS/Alzheimer branches',
        'data/full_inventory_2026-12-01/full_inventory_action_queues.json — explicit remaining work across the full inventory',
        'protocol/full_inventory_reconstruction_2026-12-01.txt — definitions, sources and acceptance rules',
        '', 'SOURCES',
        'ClinicalTrials.gov API: https://clinicaltrials.gov/data-api/api',
        'Orphanet/INSERM CC BY 4.0: https://sciences.orphadata.com/alignments/ and https://sciences.orphadata.com/epidemiology/',
        'Frozen full Evaluate source and 16 November 2026 Drugs@FDA snapshot; file references preserved in the data.']
    (P/'reports/full_inventory_cleaning_and_funnel_2026-12-01.txt').write_text('\n'.join(lines)+'\n')
    # Small readable report; full raw membership stays in linked data files.
    h=['<!doctype html><html><head><meta charset="utf-8"><title>Full inventory and PoS funnel</title><style>body{font:16px system-ui;max-width:1200px;margin:35px auto;padding:0 20px;color:#183046}table{border-collapse:collapse;width:100%;margin:25px 0}td,th{padding:10px;border-bottom:1px solid #ccd5df;text-align:left}th{background:#eef3f7}small{color:#4a6070}details{margin:20px 0}pre{white-space:pre-wrap}a{color:#12669b}</style></head><body><h1>Full inventory: evidence coverage and original funnel</h1><p><b>199,342 candidates preserved. No new broad PoS yet.</b> Trial linkage, catalogue filtering and programme-outcome adjudication are different stages.</p>']
    h.append('<p>'+html.escape(f"{links['registry_counts']['trials']:,} all-status registry trials indexed; {links['ordered_advancement_candidates']:,} distinct ordered phase-advancement candidates.")+'</p>')
    for key,rows in funnels.items():
        h.append('<h2>'+html.escape(key.replace('_',' '))+'</h2><table><tr><th>Nested filter</th><th>Pass</th><th>Unknown</th><th>Disease/trial links</th><th>Strict anchors</th></tr>')
        for r in rows:h.append('<tr><td>'+html.escape(r['label'])+'</td>'+''.join(f'<td>{r[k]:,}</td>' for k in ['screen_pass','screen_unknown','with_exact_indication_links','with_strict_phase_anchor'])+'</tr>')
        h.append('</table><small>Pass counts are candidate screens, not adjudicated n or approval probabilities. Unknowns remain in the full inventory.</small>')
    h.append('<h2>All CNS branch</h2><pre>'+html.escape(json.dumps(branches,indent=2))+'</pre><h2>Coverage by vendor status</h2><pre>'+html.escape(json.dumps(result['coverage_by_vendor_status'],indent=2))+'</pre>')
    h.append('<p><a href="full_inventory_cleaning_and_funnel_2026-12-01.txt">Explanation and bottlenecks</a> · <a href="../data/full_inventory_2026-12-01/full_funnel_results.json">Full results and examples</a> · <a href="../data/full_inventory_2026-12-01/full_inventory_action_queues.json">Remaining work</a></p></body></html>')
    (P/'reports/full_inventory_cleaning_and_funnel_2026-12-01.html').write_text(''.join(h))
    dump(D/'verification.json',dict(passed=True,checks=checks,classification_and_linkage_are_candidates=True,new_pos_estimates=0))
    print(json.dumps(dict(coverage=dict(coverage),funnel=[(x['label'],x['screen_pass'],x['with_strict_phase_anchor']) for x in funnels['Orphanet_reference_screen']],branches=branches,queues=result['queue_sizes']),indent=2))

if __name__=='__main__':main()
