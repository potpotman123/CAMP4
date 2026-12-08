"""Freeze a diagnostic vendor-history sample; does not estimate population PoS."""
import collections, gzip, hashlib, json
from pathlib import Path
P=Path(__file__).resolve().parents[1]
S=P/'data/cached_timeline_recovery_2026-12-02'
D=P/'data/history_access_test_2026-12-08'
D.mkdir(exist_ok=True)
def read(name):
    with gzip.open(S/name,'rt') as f:
        for line in f: yield json.loads(line)
rows=[r for r in read('programme_timelines.jsonl.gz') if r['clinical_screen']]
rank=lambda r:hashlib.sha256(('history-test-2026-12-08|'+r['working_programme_id']).encode()).hexdigest()
selected=[]
for status in ['approval_claim','stop_claim','active_or_other_claim']:
    pool=[r for r in rows if r['status_bucket']==status]
    chosen=sorted([r for r in pool if r['peer_mask'][-1] is True],key=rank)
    # Five evidence-poor controls per bucket; remaining places include the four
    # closest peers and deterministic hash-selected records with evidence.
    sparse=[r for r in pool if not r['observation_ids'] and not r['combined_phase_observation_ids']]
    chosen+=sorted(sparse,key=rank)[:5]
    ids={r['working_programme_id'] for r in chosen}
    rest=[r for r in pool if r['working_programme_id'] not in ids and (r['observation_ids'] or r['combined_phase_observation_ids'])]
    chosen+=sorted(rest,key=rank)[:10-len(chosen)]
    assert len(chosen)==10
    selected+=chosen
ids={r['working_programme_id'] for r in selected}
assert len(ids)==30
packets={r['working_programme_id']:{'programme':r,'cached_phase_observations':[],'cached_outcomes':[], 'new_history_test_status':'pending_authentication','new_vendor_history':None} for r in selected}
for filename,field in [('phase_observations.jsonl.gz','cached_phase_observations'),('combined_phase_observations.jsonl.gz','cached_phase_observations'),('working_phase_outcomes.jsonl.gz','cached_outcomes')]:
    for r in read(filename):
        if r['working_programme_id'] in ids: packets[r['working_programme_id']][field].append(r)
meta={'date':'2026-12-08','purpose':'Diagnostic access and incremental-history test, not a PoS cohort or representative recall estimate','selection':'10 per provisional vendor claim bucket; five without cached phase observations in each bucket; force four closest peers, then deterministic SHA256 ordering. No outcome adjudication from bucket labels.','warning':'Claim buckets are screening labels, not verified approval/failure/active dispositions; conflicting sponsor listings can misclassify them. Cached evidence is a comparator, not independent ground truth.','source_directory':str(S.relative_to(P)), 'test_executed':False,'blocker':'Fresh Evaluate request redirected to password login; user asked to sign in.','sample_n':30,'source_sha256':hashlib.sha256((S/'programme_timelines.jsonl.gz').read_bytes()).hexdigest()}
(D/'sample_and_comparison_packets.json').write_text(json.dumps({'metadata':meta,'records':list(packets.values())},indent=2)+'\n')
lines=['Historical event access test — 8 December 2026','', 'Status: sample prepared; vendor comparison NOT executed (authentication required).', 'Independent all-drug nested-funnel analysis remains the objective. Published rates are cross-checks.', '',meta['selection'],meta['warning'],'','Sample:']
for r in selected:
    lines.append(' | '.join([r['status_bucket'], '; '.join(r['names']), '; '.join(r['indications']), 'cached phase evidence' if r['observation_ids'] or r['combined_phase_observation_ids'] else 'no cached phase evidence']))
lines+=['','Test each export for: stable programme/indication identity; earlier advances; reported stops versus inactivity assumptions; actual versus forecast dates; precision; last activity/restarts; regulatory failures and resubmissions; source citations.','An export must add usable history for sparse/stop-claim records as well as familiar successes. Unknown results stay pending, not zero.','Retain pre-2016 history as context, primary 2016-2025 events separately from 2026-partial, and the existing November 16 outcome cutoff.','No new PoS, paid access, outreach, bulk acquisition or agents.']
(P/'reports/history_access_test_2026-12-08.txt').write_text('\n'.join(lines)+'\n')
print('\n'.join(lines))
