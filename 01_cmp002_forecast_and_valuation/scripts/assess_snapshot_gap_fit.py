"""Local-only triage of snapshot addressability; not measured historical recovery."""
from pathlib import Path
import gzip,json,collections
P=Path(__file__).resolve().parents[1];D=P/'data/snapshot_feasibility_2026-12-08';D.mkdir(exist_ok=True)
def read(p):
 with gzip.open(P/'data'/p,'rt') as f:
  for l in f:yield json.loads(l)
groups={r['working_programme_id']:r for r in read('history_access_test_2026-12-08/programme_history_gap_ledger.jsonl.gz') if r['clinical_screen']}
cp={c:k for k,r in groups.items() for c in r['candidate_pair_ids']};fam=collections.defaultdict(set);product=set();linked=set()
for r in read('evaluate_enrichment_2026-12-02/enriched_full_inventory.jsonl.gz'):
 k=cp.get(r['candidate_pair_id'])
 if k is None:continue
 fam[r['candidate_ingredient_disease_family']].add(k)
 if r['registry_product_trial_count']:product.add(k)
 if r['registry_indication_link_count']:linked.add(k)
flags=collections.defaultdict(set);after=set();after_trials=set();targets=[]
for r in read('full_inventory_2026-12-01/registry_family_disease_events.jsonl.gz'):
 ks=fam.get(r['family']+'|'+r['indication_id'],set())
 if not ks:continue
 fs=[]
 if not r['source_version_pre_cutoff']:
  fs.append('post_cutoff_record_version');after.update(ks);after_trials.add(r['nct_id'])
 if r['start'].get('type')!='ACTUAL':fs.append('start_not_labelled_actual')
 if not r['unique_family_match']:fs.append('ambiguous_drug_alias')
 if not r['experimental'] or r['comparator_only']:fs.append('experimental_role_not_established')
 if not r['single_disease_scope']:fs.append('multiple_or_ambiguous_conditions')
 if r['healthy_volunteer_title']:fs.append('healthy_volunteer_indication_intent')
 if r['overall_status'] in ['WITHDRAWN','NOT_YET_RECRUITING'] or r['enrollment'].get('count',0)<=0:fs.append('no_positive_entry_signal')
 for x in fs:flags[x].update(ks)
 if not r['source_version_pre_cutoff'] and r['unique_family_match'] and r['experimental'] and not r['comparator_only'] and r['single_disease_scope']:
  for k in sorted(ks):targets.append({'working_programme_id':k,'nct_id':r['nct_id'],'names':groups[k]['names'],'indications':groups[k]['indications'],'candidate_reason':'prior as-of version could remove cutoff exclusion, subject to other entry/scope checks','current_phase':r['phases'],'source_file':r['source_file'],'source_pointer':r['source_pointer'],'flags':fs})
missing={k for k,r in groups.items() if 'no_cached_phase_observation' in r['gaps']}
summary={'clinical_groups':len(groups),'no_cached_phase_groups':len(missing),'missing_phase_partition':{'no_product_trial_hit':len(missing-product),'product_hit_but_no_indication_link':len((missing&product)-linked),'has_candidate_indication_link':len(missing&linked)},'clinical_groups_with_product_hits':len(product),'clinical_groups_with_indication_links':len(linked),'post_cutoff_version_candidate_groups':len(after),'post_cutoff_version_candidate_trials':len(after_trials),'missing_phase_groups_with_post_cutoff_version':len(missing&after),'flags_overlapping_on_candidate_trial_links':{f:{'clinical_groups':len(ks),'missing_phase_groups':len(ks&missing)} for f,ks in flags.items()},'warning':'Candidate links and triage flags are not adjudicated identity or causal explanations. Historical files not downloaded; incremental recovery unmeasured. A group may have multiple trials, so a flag can coexist with usable evidence.'}
assert sum(summary['missing_phase_partition'].values())==len(missing)
(D/'local_addressability.json').write_text(json.dumps(summary,indent=2)+'\n')
# Distinct programme-trial pairs, deterministic bounded candidate list for later pilot.
uniq={(r['working_programme_id'],r['nct_id']):r for r in targets}
(D/'cutoff_repair_candidate_trials.json').write_text(json.dumps(list(uniq.values()),indent=2)+'\n')
print(json.dumps(summary,indent=2));print('cutoff repair candidate pairs',len(uniq))
