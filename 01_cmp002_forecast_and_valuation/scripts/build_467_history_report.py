from pathlib import Path
import json,html
P=Path(__file__).resolve().parents[1];D=P/'data/programme_histories_467_2026-12-01';R=P/'reports';s=json.loads((D/'consolidation_summary.json').read_text());f=json.loads((D/'selected_panel_rerun.json').read_text());cards=json.loads((D/'programme_history_cards.json').read_text());o=json.loads((D/'selected_panel_rerun_observations.json').read_text());by={x['cluster']:x for x in o}
lines=['467-record history consolidation and qualified PoS funnel rerun','1 December 2026 | Frozen outcome cutoff: 16 November 2026','',
'What is complete, and what is not',
'All 467 input stop records now have a manually scoped focal drug and indication history assignment. They consolidate to 375 history containers across 316 focal names, removing 92 repeated records within the same scope. These are not 375 validated independent drug–indication samples. The expanded all-drugs/all-rare denominator and a BIO-style phase-transition calculation remain unfinished.',
'',
'The selected 319-molecule panel has been rerun with CNS replacing the inherited-genetic-CNS filter. No stop-enriched records were appended to that denominator. All six historical layers reproduce exactly before changing the CNS/modality masks. The new estimates below are conditional finite-horizon reference statistics, not an independently calibrated preclinical lifetime PoS for CMP-002.',
'',
'Consolidation and evidence coverage',
'• 235 single named-indication histories; 87 mixed/basket scopes; 13 overlapping parents; 19 formulation/combination/non-originator scopes; 21 unresolved identities or therapeutic intents. The categories are workload dispositions, not exclusions from the master inventory.',
'• 27 all-status registry batches, 28 fully paginated responses, 6,568 distinct query-hit trials. Including earlier original stop versions yields 6,599 unique indexed trials; 6,459 have a cached version on or before the cutoff. Post-cutoff versions remain visible but cannot supply frozen outcome evidence.',
'• 307 histories have a dated, positive-enrollment candidate. Only 264 satisfy an explicit actual-start label as well. The difference is largely older records with missing start-type metadata. Discarding those would create documentation-era bias. None of these minima automatically establish the first dose or the first indication-specific patient.',
'• 38 histories have zero enrollment or explicit no-dosing language in their own located stop records and no positive-enrollment candidate recovered in that scope. They require exposure adjudication; this does not prove nobody ever received the molecule elsewhere.',
'• All 19 later-start alert groups reviewed; two additional controls preserve the known ABO101 transfer and reject an apparent bipolar-depression/MDD restart. Another 18 groups with ongoing labels in previously started studies were reviewed. These two alert sets overlap and must not be summed into a number of restarts.',
'• All 199,342 inventory candidate pairs and 350,769 original source rows preserved. Focal-drug alias matching links 2,200 pairs for discovery. Comparator/background medicines from the same trial no longer acquire the focal drug’s stop history. Two exact scoped activity updates were accepted: esreboxetine–fibromyalgia and filgotinib–ankylosing spondylitis. No clinical-entry or phase-ready promotions were made automatically.',
'',
'What the restart checks actually changed',
'Esreboxetine: the issuer confirms AXS14 is esreboxetine and FORWARD Phase III dosing by January15,2026. This is a same-molecule fibromyalgia restart. Do not start a fresh molecule clock, and do not apply the restart to postherpetic neuralgia.',
'https://www.axsome.com/news/axsome-therapeutics-initiates-forward-phase-3-trial-of-axs-1-12646',
'',
'Dalcetrapib: DalCor’s dated disclosure and DAL302 trial support continued development in genotype-enriched post-ACS patients after the old Roche history. This does not establish approval or revive every lipid/COVID indication in the vendor catalogue.',
'https://dalcorpharma.com/press-releases/dalcor-pharmaceuticals-announces-dal-gene-2-confirmatory-trial-and-closing-of-series-d-financing-round/',
'',
'ABO101: retain the previously corrected active status for Sangrail/SNG101, the original Abeona MPSIIIB asset. Arbor’s same-code PH1 drug is different. A 2022 Abeona stop cannot overwrite a later documented same-molecule transfer.',
'Filgotinib: NCT05785611 includes a radiographic axSpA/ankylosing-spondylitis arm and actual enrollment under the later sponsor. Activity is registry-supported, not an approval assertion.',
'Sym004/futuximab+modotuximab: a later Servier trial confirms restart/continuation, but that trial subsequently terminated. Later start is not synonymous with currently active.',
'False-positive controls: JHL1101 in rituximab synonym lists does not prove that biosimilar was used; academic generic-drug research does not necessarily revive the original commercial formulation; a safety follow-up or benefit-access rollover does not establish a renewed registration programme; a newly listed but not-yet-recruiting trial does not establish dosing.',
'Camlipixant: GSK’s July17,2026 release stops refractory-chronic-cough development while IBS development continues. The vendor Cough/Common cold label is broader than RCC, so this scoped evidence is retained without asserting an outcome for all cough or the ER formulation.',
'https://www.gsk.com/en-gb/media/press-releases/gsk-provides-an-update-on-calm-1-and-calm-2-phase-iii-trials/',
'',
'Clinical-entry checks',
'First enrollment, first dose, first disease-specific exposure, phase entry and restart are separate events. AVR-RD02 has a May2019 registry study start but its first Gaucher type1 dose was announced in July2020. HMI103 enrollment began June2022; first dosing was announced in January2023, while prior 31-week follow-up points to late2022. The announcement year must not be substituted mechanically for the dosing year. The nine matched selected-panel histories retain their earlier adjudicated entry intervals; contradictory/less precise newer records are logged, not used to silently change the time origin.',
'JCAR015 has a cancelled zero-enrollment protocol but another trial with actual enrollment, so it did enter humans. SHP648 reports two enrolled participants but explicitly no drug dosing. VYHTT01’s zero-enrollment withdrawal is not rescued by a distinct next-generation vector. WVE004’s ALS/FTD basket cannot generate two independently dated samples without cohort-level exposure evidence. Voxelotor’s IPF stop cannot alter the selected SCD approval outcome.',
'',
'Qualified selected-panel rerun',
'Layer | N | Approved / failed / active / unknown | Observed approved/N | Ten-year estimate | Nonapproved and still observed at 10 years']
rows=[]
for k,v in f['funnel'].items():
 a=v['all_2010_2024'];h=next(x for x in a['horizons'] if x['years']==10);counts='/'.join(str(a['status_counts'].get(s,0)) for s in ['approved','failed','active','unknown']);est='not supported' if h['estimate'] is None else f'{100*h["estimate"]:.1f}%';raw=f'{100*a["observed_approved_fraction"]:.1f}%';line=f'{v["label"]} | {a["n"]} | {counts} | {raw} | {est} | {h["unapproved_observed_through_h"]}';lines.append(line);rows.append([v['label'],str(a['n']),counts,raw,est,str(h['unapproved_observed_through_h'])])
lines.extend(['',
'CNS adds 16 non-inherited ALS programmes plus one NCL and one Niemann-Pick C1 programme: 89 becomes107. BIIB105 and QRL201 were outside the prior genetic-CNS ASO classification list. Their ASO/intrathecal attributes are now explicitly checked, producing20 rather than18. QRL201 restores STMN2 protein, so the broad restoration tier becomes7; adult ALS remains outside the four closest developmental peers. All20 ASOs in this selected CNS set are intrathecal, so the additional route filter does not reduce N. This is not evidence that every CNS ASO is intrathecal.',
'',
'The20 CNS/IT ASOs: '+', '.join(f['funnel']['S5_CNS_IT_ASO']['all_2010_2024']['members'])+'.',
'The seven restoration peers: '+', '.join(f['funnel']['S6_restoration']['all_2010_2024']['members'])+'.',
'The four closest peers: '+', '.join(f['funnel']['S7_closest']['all_2010_2024']['members'])+'.',
'',
'Interpretation for Needham’s25%',
'The broad CNS figure falls from20.1% for genetic CNS to16.9% for CNS without the genetic restriction. This illustrates sensitivity to peer definitions; it does not show that removing the genetic requirement causally changes success. The ASO result is30.1%, versus three approvals/20=15% observed to date. Administrative censoring, not extra approvals, creates the difference. Only two nonapproved observations reach ten years in that layer. An equal-weight blend of these nested layers would count much of the same evidence repeatedly.',
'For entrants from2015 onward, ten-year estimates are20.7% selected rare,13.3% CNS,10.3% CNS genetic medicine and27.3% CNS/IT ASO; the ASO tail has just one observation. No2020-onward layer supports a ten-year horizon. These recent-cohort views are saved to show uncertainty, not to claim a robust downward trend.',
'The mature-entry-only comparator gives27/100=27.0% for the selected rare panel and7/32=21.9% for CNS by year10. For CNS/IT ASO it is2/4=50%, an uninformative tiny cohort. Every entrant old enough to reach ten years is counted, including early failures; no selection on surviving to year10. The four closest peers have no mature ten-year entrants.',
'None of these figures validates25% for an undosed CMP002 programme. They concern already-clinical, purposively selected candidates with heterogeneous entry proxies. The stricter developmental restoration group remains immature. This release also cannot test whether Alzheimer explains the broader neurology penalty: the selected panel has no Alzheimer cohort.',
'',
'Outstanding work and model-entry decision',
'Current disposition remains unresolved after historical stop evidence for362of375 containers. This does NOT mean362records lack information: their identity/scope, source statements, trial links and dated-study candidates are now organized. It means a historical sponsor stop, current trial label, or earliest retrieved trial is insufficient to assert final global programme status and first exposure. Thirteen containers have inherited or newly supported scoped dispositions. No claim is made that all375were fully adjudicated.',
'The auditable histories, two scoped inventory corrections, entry-date conflicts and CNS/modality corrections can enter the research database now. The 467-record batch cannot enter the probability denominator by itself: it was selected for stop language. Balanced active/completed/approved discovery, canonical molecule–indication resolution, first-entry ascertainment and regulator-confirmed indication outcomes remain necessary before the all-drugs/all-rare rates or BIO-style transition LOA can be computed. Phase I/II labels and study completion dates have not been fabricated into transitions.',
'An additional web search for every unresolved history would be expensive and often yield weaker proxies. This pass therefore stops at the documented evidence boundary, preserves the remaining flags and completes the independent selected-panel rerun. The next high-value expansion is balanced denominator coverage plus dated stage-event adjudication, not appending more failed trials to this selected sample.',
'',
'Files and reproducibility',
'data/programme_histories_467_2026-12-01/programme_history_cards.json:375 scoped history records, review notes and source links.',
'trial_to_history_map.json and manual_identity_scope_*.txt:every one of467input records and human mapping provenance.',
'history_event_ledger.jsonl.gz:study-enrollment observations and historical stop statements; no automatic terminal failures or transitions.',
'restart_adjudications.json / continuation_adjudications.json:all restart and current-label conflict reviews.',
'primary_disclosure_adjudications.json / selected_peer_clock_audit.json:primary evidence and matched-peer clock decisions.',
'full_inventory_history_overlay.jsonl.gz / accepted_inventory_updates.json:all199342pairs and the two scoped corrections. Earlier releases remain unchanged.',
'selected_panel_rerun.json / selected_panel_rerun_observations.json:every new funnel member, all horizons, entry-date scenarios, recent-entry cohorts and mature-entry comparisons.',
'sources/programme_histories_467_2026-12-01/:raw registry responses, exact request metadata, company-source retrieval results and explicitly labeled web-only readings. Seven of12direct disclosure requests succeeded; five were blocked. No OCR, paid access, new directSEC request or parallel agents.',
'Offline build: consolidate_467_histories.py prepare; consolidate_467_histories.py fetch (uses complete cache); index_467_registry_histories.py; finalize_467_histories.py; rerun_selected_cns_funnel_2026_12_01.py. Human review inputs and supplemental aliases are versioned. No old builder or frozen output is overwritten.',
'Validation: complete input conservation, exact legacy-curve reproduction, nested new filters, frozen cutoff, no-dose/type3Gaucher/JCAR015 controls, known restart preservation, source hashes and two-only status updates. Passing checks verify transformation consistency, not population representativeness.'])
(R/'programme_histories_467_and_pos_rerun_2026-12-01.txt').write_text('\n'.join(lines)+'\n')
e=html.escape
head='''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Programme histories and PoS funnel — Project 1</title><style>body{font:16px/1.55 system-ui,sans-serif;margin:36px auto;padding:0 24px;max-width:1120px;color:#162536}h1{line-height:1.2}h2{margin-top:2em}table{border-collapse:collapse;width:100%;font-size:14px}td,th{border-bottom:1px solid #d4dce3;text-align:left;padding:10px;vertical-align:top}th{background:#eaf1f7}details{border:1px solid #d4dce3;border-radius:6px;margin:8px 0;padding:12px}summary{cursor:pointer;font-weight:650}.note{background:#fff1cf;padding:16px;border-left:4px solid #b97900}.small{font-size:13px;color:#52616f}a{color:#125a99}li{margin:5px 0}.scroll{overflow-x:auto}</style><body>'''
parts=[head,'<h1>467 records → 375 scoped histories</h1><p>Project 1 · 1 December 2026 · Outcome cutoff: 16 November 2026</p>',
'<p class="note"><b>The full all-drugs PoS is not ready.</b> The histories below are a stop-enriched evidence set, not an approval-probability denominator. The rerun uses the separate selected 319-molecule panel. Clinical entry and final programme disposition remain unresolved for many new histories.</p>',
'<p><a href="programme_histories_467_and_pos_rerun_2026-12-01.txt">Read findings, limitations and method</a> · <a href="../data/programme_histories_467_2026-12-01/consolidation_summary.json">Conservation and coverage counts</a></p>',
'<h2>Selected-panel rerun</h2><p>Finite-horizon approval after clinical entry; neither lifetime nor preclinical PoS. ASO and intrathecal-ASO rows contain the same20candidates.</p><div class="scroll"><table><thead><tr>'+''.join('<th>'+e(x)+'</th>' for x in ['Nested layer','N','Approved / failed / active / unknown','Approved/N today','Ten-year estimate','At ten-year tail'])+'</tr></thead><tbody>']
for r in rows:parts.append('<tr>'+''.join('<td>'+e(x)+'</td>' for x in r)+'</tr>')
parts.append('</tbody></table></div><p class="small">A 30.1% ASO estimate is not 30.1% observed approvals. It adjusts for follow-up duration, rests on only3approvals, and has2nonapproved observations at10years. No independent blended probability is warranted.</p>')
parts.append('<h2>Every member of each layer</h2>')
for k,v in f['funnel'].items():
 members=v['all_2010_2024']['members'];parts.append('<details><summary>'+e(v['label'])+' — '+str(len(members))+'</summary><ul>')
 for name in members:
  r=by[name];parts.append('<li>'+e(' / '.join(r['assets']))+' — '+e('; '.join(r['selected_indications']))+' — '+e(r['status'])+'</li>')
 parts.append('</ul></details>')
parts.append('<h2>All 375 history containers</h2><p>Use your browser’s Find command to locate a drug. Expand a record for scope, clock and restart cautions. A study-start candidate is not an accepted first-dose date. Parent and basket records cannot be counted alongside their children as independent samples.</p>')
for c in cards:
 first=c['earliest_located_study_start'];date='No eligible dated-enrollment candidate' if not first else ' – '.join(first['date_interval']);parts.append('<details id="'+e(c['history_id'])+'"><summary>'+str(c['review_index'])+'. '+e(c['focal_name'])+' — '+e(c['therapeutic_scope'])+'</summary>')
 parts.append('<p><b>Scope:</b> '+e(c['scope_disposition'])+'<br><b>Current disposition:</b> '+e(c['current_disposition'])+'<br><b>Earliest located enrollment candidate:</b> '+e(date)+'</p><p>'+e(c['review_note'])+'</p>')
 if c['restart_review']:parts.append('<p><b>Restart review:</b> '+e(c['restart_review']['rationale'])+'</p>')
 if c['existing_study_continuation_review']:parts.append('<p><b>Continuing trial review:</b> '+e(c['existing_study_continuation_review']['review'])+'</p>')
 parts.append('<p>Original stop records: '+', '.join('<a href="https://clinicaltrials.gov/study/'+n+'">'+n+'</a>' for n in c['stop_nct_ids'])+'</p>')
 if first:parts.append('<p><a href="'+e(first['url'])+'">Earliest located enrollment source</a></p>')
 parts.append('<p class="small">'+e('; '.join(c['readiness_barriers']))+'</p></details>')
parts.append('<p><a href="../data/programme_histories_467_2026-12-01/programme_history_cards.json">Download source-linked history records</a> · <a href="../data/programme_histories_467_2026-12-01/selected_panel_rerun.json">All numerical results and sensitivities</a></p></body></html>')
(R/'programme_histories_and_pos_funnel_2026-12-01.html').write_text(''.join(parts))
print('wrote report and browsable evidence ledger')
