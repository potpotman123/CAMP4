"""Prepare a concrete approval request only; no external research is executed."""
import collections,hashlib,json
from reconstruct_public_history_pilot import P,readlines,dump

D=P/'data/event_verification_2026-12-02'

def rank(r):return hashlib.sha256(('next-batch-v1|'+r['candidate_pair_id']).encode()).hexdigest()

def group(r):
    s=' '.join(r['raw_ww_statuses']).lower()
    if 'marketed' in s or 'approved' in s:return 'approval_claim'
    if 'abandon' in s and 'phase' in s:return 'clinical_stop_claim'
    if not r['registry_indication_link_count']:return 'clinical_claim_without_indication_trial_link'
    return 'other_clinical_claim_with_trial_link'

def main():
    rs=[r for r in readlines(P/'data/evaluate_enrichment_2026-12-02/enriched_full_inventory.jsonl.gz')
        if r['vendor_indication'] and (r['vendor_clinical_signal'] or r['registry_indication_link_count'])
        and r['scope_lane'] not in ['diagnostic_review','generic_path_review']]
    selected=[];seen=set()
    targets=[r for r in rs if (r['cns'] is True or r['vendor_indication']=='Other neurological indications')
        and (r['gene_rna'] or r['evaluate_enrichment']['product_signals']['vendor_ASO_subtype'])]
    for r in sorted(targets,key=rank):
        if r['vendor_product_id'] in seen:continue
        selected.append(('targeted_CNS_gene_RNA',r));seen.add(r['vendor_product_id'])
        if len(selected)==40:break
    bins=collections.defaultdict(list)
    for r in rs:bins[group(r)].append(r)
    for label,rows in sorted(bins.items()):
        count=0
        for r in sorted(rows,key=rank):
            if r['vendor_product_id'] in seen:continue
            selected.append((label,r));seen.add(r['vendor_product_id']);count+=1
            if count==40:break
        assert count==40
    assert len(selected)==200
    fields=['candidate_pair_id','vendor_product_id','names','vendor_indication','raw_ww_statuses',
        'registry_indication_link_count','registry_strict_phase_anchor_count','observed_entry_window','scope_lane']
    manifest={'status':'prepared_only_awaiting_user_approval_for_intensive_work',
        'purpose':'Test revised matching/event rules and reconstruct available scoped events across outcome claims and close CNS comparators.',
        'records':[{**{k:r[k] for k in fields},'selection_group':g,'existing_comment_ids':r['evaluate_enrichment']['comment_ids']} for g,r in selected],
        'selection_counts':dict(collections.Counter(g for g,r in selected)),
        'design':'160 hash-selected broad records (40 per disjoint claim/linkage stratum) plus 40 targeted CNS gene/RNA records; one product per selection. These are audit samples, not a PoS denominator. Targeted stratum is not population representative.',
        'proposed_limits':{'programme_candidates':200,'new_external_text_source_retrievals_max':120,
            'paid_services':False,'OCR':False,'parallel_agents':False,'model_fitting':False},
        'stopping_rule':'Stop at 200 reviewed candidates or 120 new external source retrievals, whichever first limits progress. Cache and reuse issuer documents; report unresolved rather than expanding silently.',
        'cost':'Local computation is small. Main uncertain cost is source retrieval, reading and manual adjudication; no precise time/token estimate claimed.',
        'alternative':'A 50-record batch would cost less but cover fewer failure and missing-link mechanisms. It would not establish population-wide accuracy either.',
        'external_research_executed':False}
    dump(D/'proposed_next_batch_200.json',manifest)
    print(json.dumps(manifest['selection_counts'],indent=2))

if __name__=='__main__':main()
