"""Inventory history gaps without converting source absence to programme failure."""
from pathlib import Path
import gzip,json,collections,hashlib
P=Path(__file__).resolve().parents[1];S=P/'data/cached_timeline_recovery_2026-12-02';D=P/'data/history_access_test_2026-12-08'
def rows(n):
 with gzip.open(S/n,'rt') as f:
  for line in f:yield json.loads(line)
outs=collections.defaultdict(set)
for r in rows('working_phase_outcomes.jsonl.gz'):outs[r['working_programme_id']].add(r['outcome'])
counts=collections.Counter();buckets=collections.defaultdict(collections.Counter);total=0;clinical=0
with gzip.open(D/'programme_history_gap_ledger.jsonl.gz','wt') as f:
 for r in rows('programme_timelines.jsonl.gz'):
  total+=1;clinical+=bool(r['clinical_screen']);o=sorted(outs[r['working_programme_id']]);g=[]
  if not r['observation_ids'] and not r['combined_phase_observation_ids']:g.append('no_cached_phase_observation')
  if r['combined_phase_observation_ids']:g.append('combined_stage_path_requires_explicit_handling')
  if not o:g.append('no_working_phase_outcome')
  if 'presumed_stop' in o:g.append('inactivity_assumption_requires_surveillance_or_stop_evidence')
  if r['identity_hold'] or r['scope_hold']:g.append('identity_or_indication_scope_hold')
  if not r['canonical_programme_eligibility_complete']:g.append('canonical_cohort_eligibility_unfinished')
  row={k:r[k] for k in ['working_programme_id','candidate_pair_ids','vendor_product_ids','names','indications','clinical_screen','peer_mask','status_bucket']}
  row.update(gaps=g,existing_working_outcome_types=o,phase_observation_count=len(r['observation_ids']),combined_phase_observation_count=len(r['combined_phase_observation_ids']),required_export='observed phase/event history with indication, event date/precision, source and last-observed date',warning='Screening gaps, not adjudicated outcomes or PoS denominator. Even no flagged phase gap does not certify complete history.')
  f.write(json.dumps(row,sort_keys=True)+'\n')
  if r['clinical_screen']:
   counts.update(g);buckets[r['status_bucket']].update(g)
summary={'working_groups':total,'clinical_screen_groups':clinical,'clinical_gap_counts_overlapping':dict(counts),'clinical_gaps_by_provisional_status':{k:dict(v) for k,v in buckets.items()},'source_sha256':hashlib.sha256((S/'programme_timelines.jsonl.gz').read_bytes()).hexdigest(),'new_outcomes':0,'new_population_pos':None}
(D/'programme_history_gap_summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2))
