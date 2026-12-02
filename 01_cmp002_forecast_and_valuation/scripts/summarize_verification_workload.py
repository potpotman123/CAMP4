"""Count current coverage gaps locally; do not infer manual-review burden."""
import collections
import hashlib
import json
from reconstruct_public_history_pilot import P, readlines, dump

E = P / 'data/evaluate_enrichment_2026-12-02'
D = P / 'data/event_verification_2026-12-02'


def main():
    masks = {r['candidate_pair_id']: r['product_signal_enriched_mask']
             for r in readlines(E / 'candidate_funnel_membership.jsonl.gz')}
    # NCT citations are extra candidate leads, not validated clinical histories.
    cited = {r['candidate_pair_id'] for r in readlines(E / 'comment_trial_links.jsonl.gz')
             if r['present_in_registry_cache']}
    partitions = collections.Counter()
    coverage = collections.Counter()
    flags = collections.Counter()
    proposal_pool = collections.Counter()
    products = collections.defaultdict(set)
    indications = set()
    layers = [collections.Counter() for _ in range(9)]
    n = 0
    for r in readlines(E / 'enriched_full_inventory.jsonl.gz'):
        n += 1
        cp = r['candidate_pair_id']
        m = masks[cp]
        bucket = 'clinical_screen_pass' if m[0] is True else 'clinical_eligibility_unclear' if m[0] is None else 'diagnostic_or_generic_review_lane'
        partitions[bucket] += 1
        products[bucket].add(r['vendor_product_id'])
        indications.add(r['vendor_indication'])
        if m[0] is True:
            # Exclusive categories for the current broad candidate screen.
            if r['registry_strict_phase_anchor_count']:
                c = 'strict_phase_evidence_candidate'
            elif r['registry_indication_link_count']:
                c = 'drug_indication_trial_link_without_strict_phase_anchor'
            elif cp in cited:
                c = 'additional_cached_explicit_NCT_lead_only'
            elif r['registry_product_trial_count']:
                c = 'drug_trial_match_but_indication_not_linked'
            else:
                c = 'no_exact_drug_trial_match'
            coverage[c] += 1
            flags['broad_indication_label'] += bool(r['broad_indication'])
            flags['ingredient_family_size_greater_than_one'] += r['identity_family_size'] > 1
            flags['has_comment_text'] += bool(r['evaluate_enrichment']['comment_ids'])
            flags['assumed_abandonment_wording'] += 'assumed_abandonment' in r['evaluate_enrichment']['comment_screen_tags']
        for i,v in enumerate(m):
            if v is True:
                layers[i]['screen_pass'] += 1
                layers[i]['has_prior_indication_link'] += r['registry_indication_link_count'] > 0
                layers[i]['has_strict_phase_evidence_candidate'] += r['registry_strict_phase_anchor_count'] > 0
            elif v is None:
                layers[i]['membership_unclear'] += 1
                layers[i]['membership_unclear_among_clinical_screen_passes'] += m[0] is True
        if r['vendor_indication'] and (r['vendor_clinical_signal'] or r['registry_indication_link_count']) and r['scope_lane'] not in ['diagnostic_review','generic_path_review']:
            s = ' '.join(r['raw_ww_statuses']).lower()
            g = 'approval_claim' if 'marketed' in s or 'approved' in s else 'clinical_stop_claim' if 'abandon' in s and 'phase' in s else 'clinical_claim_without_indication_trial_link' if not r['registry_indication_link_count'] else 'other_clinical_claim_with_trial_link'
            proposal_pool[g] += 1
    assert n == len(masks) == 199342
    assert sum(partitions.values()) == n
    assert sum(coverage.values()) == partitions['clinical_screen_pass'] == 100928
    totals = {
        'inventory_candidates': n,
        'unit': 'vendor product-indication candidates; not unique adjudicated clinical programmes',
        'clinical_eligibility_partition': dict(partitions),
        'distinct_vendor_products_by_partition_not_additive': {k:len(v) for k,v in products.items()},
        'clinical_screen_exclusive_evidence_coverage': dict(coverage),
        'clinical_screen_overlapping_flags_do_not_sum': dict(flags),
        'proposal_sampling_frame_strata': dict(proposal_pool),
        'nested_layers': [dict(layer=i,**r) for i,r in enumerate(layers)],
        'original_vendor_indication_labels_including_blank': len(indications),
        'manual_review_residual_estimated': False,
        'interpretation': 'Evidence gaps are not one-for-one manual tasks. Links and phase anchors remain candidates. Existing small adjudication overlays do not establish completed cohort ascertainment. Shared identity/indication rules and cached source extraction can resolve multiple rows together.',
        'pilot_limitation': 'The proposed 200 comprise 40 targeted CNS records and 160 selected across broad strata with one product per selection. They are a diagnostic audit sample, not a simple random pair sample. Do not extrapolate a raw unresolved fraction to all 199342; a workload estimate needs documented inclusion probabilities, strata weights and handling of shared products.',
        'sources': {name: {'path':str((E/name).relative_to(P)), 'sha256':hashlib.sha256((E/name).read_bytes()).hexdigest()} for name in ['enriched_full_inventory.jsonl.gz','candidate_funnel_membership.jsonl.gz','comment_trial_links.jsonl.gz']},
        'new_external_requests': 0,
    }
    dump(D / 'verification_workload_counts.json', totals)
    print(json.dumps({k:v for k,v in totals.items() if k not in ['sources','nested_layers']},indent=2))


if __name__ == '__main__':
    main()
