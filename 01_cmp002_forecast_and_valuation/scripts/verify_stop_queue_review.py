"""Check source conservation, cutoff controls, scope and known counterexamples."""
import gzip
import hashlib
import json
from collections import Counter
from itertools import zip_longest

from compile_stop_queue_review import D, S, OLD, P, CUTOFF
from reconstruct_public_history_pilot import readlines, dump


def main():
    checks = []
    def check(name, condition):
        checks.append({'check': name, 'passed': bool(condition)})
        assert condition, name

    queue = json.loads((OLD/'programme_stop_review_queue.json').read_text())
    rows = json.loads((D/'reviewed_trial_passages.json').read_text())
    byid = {r['nct_id']: r for r in rows}
    summary = json.loads((D/'summary.json').read_text())
    new = [r for r in rows if r['review_origin'] == 'this_release']
    check('714 unique original trial records retained', len(rows) == len(byid) == 714 and set(byid) == {r['nct_id'] for r in queue})
    check('644 newly reviewed; 70 prior reviews checked', len(new) == 644 and len(rows)-len(new) == 70)
    check('516 wording groups are not counted as molecule outcomes', len({r['group_id'] for r in new}) == 516 and all(not r['current_molecule_status_inferred'] for r in rows))
    check('309 broad stop / 128 scoped stop / 207 other records', sum(r['classification']=='programme_stop' for r in new)==309 and sum(r['classification']=='scoped_stop' for r in new)==128 and sum(r['classification'] not in ['programme_stop','scoped_stop'] for r in new)==207)
    check('No exact stop dates invented from registry posting', all(r['historical_stop_date'] is None for r in rows))
    check('Seven new late-version records held out', len([r for r in new if not r['source_version_pre_cutoff']]) == 7)
    check('Future versions do not have a historical known-by date', all(r['historical_stop_known_by'] is None for r in rows if not r['source_version_pre_cutoff']))
    check('Camlipixant Nov20 record held out', not byid['NCT07650084']['source_version_pre_cutoff'])
    check('No trial wording creates automatic indication links', all(not r['accepted_indication_links_from_this_passage_review'] for r in rows))
    check('120 unlinked trials retained rather than dropped', sum(not r['product_candidates'] for r in new)==120)

    old = readlines(OLD/'adjudicated_full_inventory_queue.jsonl.gz')
    current = readlines(D/'adjudicated_full_inventory_queue.jsonl.gz')
    raw_rows, pairs = set(), set()
    old_status_n = 0
    exact_n = narrow_n = scope_n = 0
    for before, after in zip_longest(old, current):
        assert before is not None and after is not None, 'Inventory lengths differ'
        assert all(after[k] == v for k,v in before.items()), before['candidate_pair_id']
        assert before['candidate_pair_id'] not in pairs
        pairs.add(before['candidate_pair_id'])
        for source_row in before['source_rows']:
            assert source_row not in raw_rows
            raw_rows.add(source_row)
        old_status_n += before['adjudicated_current_status'] is not None
        exact_n += bool(after['new_scoped_history_evidence_ids'])
        narrow_n += bool(after['narrower_or_ambiguous_scope_evidence_ids'])
        scope_n += bool(after['new_scope_review_ids'])
        assert not after['phase_view_ready'] and not after['entry_view_ready']
    check('Every previous field and status preserved across all 199342 pairs', len(pairs)==199342)
    check('All 350769 unique original rows conserved', len(raw_rows)==350769)
    check('Only previous three adjudicated status entries persist', old_status_n==3)
    check('Evidence links distinguish exact vs narrower scopes', (exact_n,narrow_n,scope_n)==(10,7,7))

    cards = json.loads((D/'scoped_history_evidence.json').read_text())
    cd = {c['evidence_id']:c for c in cards}
    check('17 scoped histories for 14 molecules, no duplicate molecule-indication rows', len(cards)==len(cd)==17 and len({(c['vendor_product_id'],c['therapeutic_indication']) for c in cards})==17 and len({c['vendor_product_id'] for c in cards})==14)
    for c in cards:
        check(c['evidence_id']+' source-linked and pre-cutoff', bool(c['sources']) and all(s['available_by']<=CUTOFF for s in c['sources']))
        for link in c['vendor_pair_links']:
            assert link['candidate_pair_id'] in pairs
            assert link['candidate_pair_id'].split('-')[1] == c['vendor_product_id']
        assert not c['phase_transition_ready'] and not c['entry_estimator_ready']
    check('No approval applied to broad soft-tissue-sarcoma bucket', cd['SR_NIROGACESTAT_DESMOID']['event_type']=='FDA_approval' and all(x['relationship']=='narrower_than_vendor_bucket' for x in cd['SR_NIROGACESTAT_DESMOID']['vendor_pair_links']))
    check('Infigratinib achondroplasia remains an NDA event, not approval or oncology failure', cd['SR_INFIGRATINIB_ACH']['event_type']=='NDA_acceptance_announced')
    check('Birtamimab and NEOD001 are one scoped history', sum(c['vendor_product_id']=='1445' for c in cards)==1)
    check('ABCC6-specific exposure remains unresolved', cd['SR_INZ701_ABCC6']['clinical_entry_evidence']=='indication_specific_exposure_not_established_in_this_slice')
    check('Positive enrollment does not prove danuglipron dosing', byid['NCT06910839']['enrollment']['count']>0 and 'focal_danuglipron_not_administered_despite_positive_trial_enrollment' in byid['NCT06910839']['additional_manual_guardrails'])
    check('Balovaptan zero-enrollment supporting trial not used as entry', byid['NCT03912350']['actual_zero_enrollment'] and cd['SR_BALOVAPTAN_ASD']['clinical_entry_evidence']=='not_established_by_this_zero_enrollment_trial')
    check('Explicit non-entry in combined Phase I/II captured', all('phase_II_explicitly_never_started' in r['additional_manual_guardrails'] for r in rows if r['group_id']=='G449') and any(r['group_id']=='G449' for r in rows))
    check('Biosimilar redundant study closures are not programme failures', all(r['classification']=='study_only' for r in rows if r['group_id'] in ['G472','G480']))
    check('Named stopped agent differs from interventions protected', any(r['group_id']=='G052' and 'named_stopped_agent_differs_from_trial_interventions' in r['additional_manual_guardrails'] for r in rows))
    scopes=json.loads((D/'pair_scope_reviews.json').read_text())
    check('Hepatic PK study not assigned to liver-disease treatment', any(s['candidate_pair_id']=='EV-5780-eee61550c67a' and s['registry_nct_ids']==['NCT04136444'] for s in scopes))

    docs=json.loads((D/'primary_document_evidence.json').read_text())
    check('11 archived primary documents plus two web-only readings', sum(d['raw_document_archived'] for d in docs)==11 and sum(not d['raw_document_archived'] for d in docs)==2)
    for doc in docs:
        if doc['raw_document_archived']:
            raw=gzip.decompress((P/doc['raw_file']).read_bytes())
            check(doc['id']+' raw document hash and anchors verified', hashlib.sha256(raw).hexdigest()==doc['raw_sha256'] and all(l['text_lines_1_based'] for l in doc['locators']))
    acq=json.loads((S/'manifest.json').read_text())
    check('14 planned documents: 11 acquired, two blocked, one host-circuit skip', Counter(r['status'] for r in acq)==Counter({'retrieved':11,'http_error':2,'skipped_blocked_host':1}))
    check('No direct SEC requests in this acquisition plan', all('www.sec.gov' not in r['url'] and 'data.sec.gov' not in r['url'] for r in acq))
    check('Blocked downloads never accepted as archived evidence', not any(d.get('raw_file','').endswith(('bridgebio_infigratinib_20261006.body.gz','genmab_acasunlimab_20251229.body.gz')) for d in docs))
    check('No new PoS or fabricated phase transitions', summary['new_pos_estimate'] is None and summary['new_phase_transition_observations']==0 and summary['full_dataset_cleaning_complete'] is False)
    dump(D/'verification.json',{'checks':checks,'passed':len(checks),'failed':0,'source_row_conservation':len(raw_rows),'candidate_pair_conservation':len(pairs),'limitations':'Arithmetic/source-integrity and specific counterexample checks; not independent scientific validation or a second human review of all classifications.'})
    print(f'{len(checks)} checks passed; {len(pairs):,} pairs and {len(raw_rows):,} original rows preserved.')


if __name__=='__main__': main()
