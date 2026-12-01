# Project 1 — CMP-002 worldwide revenue forecast and valuation

**Question:** What is CMP-002 in SYNGAP1 independently worth, and how do our revenue expectations compare with Street assumptions and expectations implied by the market?

## Workstreams and status

| Workstream | Status / starting point |
|---|---|
| Sell-side context and assumption audit | 15 original reports saved (eight with extracted text); seven LSEG initiations/pivot and valuation reports added November 17; inherited Street data available |
| Reverse DCF | To build: observed EV, development/operating costs, timeline, financing context and sales implied by valuation |
| Independent worldwide revenue forecast | To build: epidemiology, diagnosis, eligibility, uptake, paid exposure, net pricing and country access |
| KPI and PoS comparator research | Primary-source follow-up expands the selected panel to 319 molecule clusters; explicit nested ASO/restoration filters saved. Of 30 vendor-only statuses checked, 21 remain unresolved at the selected-indication level. This is not yet a comprehensive drug–indication panel or all-drugs census. CMP-002 lifetime PoS remains judgmental; other KPI audits pending |
| Post-LOE / terminal-value analysis | Needham arithmetic decomposition recorded; independent durability assumptions still to research |
| Explain the valuation gap | Pending independent model and reverse DCF |

## Start here

- **[Remaining 644 stop records reviewed — 1 December](reports/stop_queue_review_2026-12-01.txt)**: all 516 distinct statements covering the 644 records classified; prior 70 reviews rechecked. New records: 309 broad programme-stop statements, 128 scoped stops, 207 other explanations—not counts of failed drugs. Added 17 scoped histories across 14 molecules using company-hosted filings/releases, FDA and registry evidence. All 199,342 candidate pairs preserved; seven late registry versions held out. [Every review and scoped case](data/stop_queue_review_2026-12-01/), [sources](sources/stop_queue_review_2026-12-01/), [58 checks](data/stop_queue_review_2026-12-01/verification.json). Wording review complete; complete programme histories and expanded PoS denominator remain unfinished. No new rates.

- **[Failed/unresolved expansion and SEC access diagnosis — 1 December](reports/failed_unresolved_expansion_2026-12-01.txt)**: 114,509 priority-status interventional trials acquired; all 199,342 inventory candidates retained. Reviewed 32 new stop passages, separated 20 explicit historical stops from 12 other dispositions, and corrected three scoped histories using primary evidence. Company-hosted SEC HTML retrieval works; direct SEC remains blocked pending an authorized contact-header test. Identity collisions and a Phase I/II non-entry caught. [Data and validation](data/failed_unresolved_expansion_2026-12-01/), [sources](sources/failed_unresolved_expansion_2026-12-01/), [remaining work](data/failed_unresolved_expansion_2026-12-01/milestone_status.json). This is an evidence expansion, not a completed PoS denominator; no new rates.

- **[Public-history reconstruction and full-inventory cleaning — 1 December](reports/public_history_cleaning_progress_2026-12-01.txt)**: 48-product registry pilot, 8,530-trial cache indexed, all 199,342 candidates preserved and screened. Fixed 40-candidate linkage review; 25 reviewed trial/scope links; 23 actual-start observations; all 39 programme-stop passages reviewed into 28 historical stop evidence groups, with non-failures and no-exposure cases separated. SEC API access returned HTTP 403. These are history-building inputs, not a completed PoS denominator. [Data and checks](data/public_history_reconstruction_2026-12-01/), [sources](sources/public_history_reconstruction_2026-12-01/), [handoff](context/evaluate_cleaning_handoff_2026-12-01.txt). No new PoS rates.

- **[Evaluate history-access check and second cleaning pass — 1 December](reports/evaluate_history_access_and_cleaning_2026-12-01.txt)**: nine-product CSV pilot exported (184 rows / 59 pairs). Comments, termination, route/subtype and Orphanet fields help cleaning; dedicated trial/development-risk views require add-on access, and no complete phase-history export was obtained. Grouped 93,310 repeated date observations into 29,377 scoped claims; decomposed 1,594 status flags by company/listing. [Pilot coverage](data/evaluate_history_claims_2026-12-01/pilot_coverage.json), [claim audit](data/evaluate_history_claims_2026-12-01/summary.json), [source and manifest](sources/evaluate_history_pilot_2026-12-01/). No new PoS rates.

- **[Executed inventory-cleaning first pass — 1 December](reports/evaluate_cleaning_first_pass_2026-12-01.txt)**: all 350,769 rows and 199,342 candidates preserved and reconciled; identity/status crosswalks, review queues, 40-record catalogue audit and bounded FDA checks. Caught 114 future-date observations and a wrong-indication approval claim. Full identity, rarity and histories remain unfinished; no new PoS. [Results](data/evaluate_cleaning_2026-12-01/cleaning_summary.json), [milestone status](data/evaluate_cleaning_2026-12-01/milestone_status.json), [handoff](context/evaluate_cleaning_handoff_2026-12-01.txt).

- **[Inventory-cleaning research prompt — 1 December](protocol/evaluate_inventory_cleaning_research_prompt_2026-12-01.txt)**: specification for identity resolution, indication mapping, historical events, status adjudication, both estimator views and validation. [BIO methods findings](reports/bio_cleaning_findings_2026-12-01.txt) separates documented rules from our choices. First local pass executed; historical enrichment and final adjudication pending.

- **[Unrestricted inventory and 24-record linkage check — 19 November](reports/pos_pair_expansion_progress_2026-11-19.txt)**: manual download succeeded. 350,769 source rows become 199,342 candidate vendor-product/indication pairs, including 102,546 with a clinical-stage/market signal. No new PoS: first clinical-entry history is absent, and the sample exposes formulation, indication and status mismatches. [Coverage](data/pos_all_drugs_expansion/coverage_summary.json), [all 24 initial reviews](data/pos_all_drugs_expansion/quality_sample_review.json), [full source manifest](sources/evaluate_expansion_2026-11-19/export_manifest.json). The older 32,187-pair selected-export inventory remains preserved separately.

- **[Retrospective PoS methods review and expansion feasibility](reports/pos_methodology_review_2026-11-18.txt)**: distinguishes phase-transition LOA from finite-horizon approval estimates; published time-to-approval precedent; limitations of the selected panel. [Expanded cohort protocol](protocol/pos_all_drugs_expansion_2026-11-18.txt) adds all drugs → all rare diseases (including oncology) → non-oncology rare → CNS → closer CMP peers. The download and initial linkage check are complete; full eligibility, disease rarity and historical phase adjudication are incomplete.

- **Latest: [45-candidate primary-source follow-up and pair-unit clarification](reports/evaluate_primary_followup_2026-11-18.txt)**. All 15 remaining discovery candidates and 30 vendor-only statuses checked; two additions, with EGT-101 entry-date sensitivity. Selected molecule funnel **319 → 89 → 56 → 18 → 6 → 4**. [Browse the funnel and every member](reports/pos_peer_funnel_2026-11-18.html), [results and sensitivities](data/evaluate_primary_followup/funnel_results.json), [handoff](context/evaluate_primary_followup_handoff_2026-11-18.txt). Current calculations are clinical-entry finite-horizon FDA approval estimates, not preclinical lifetime PoS. A comprehensive molecule–indication expansion remains separate work.

- **[Evaluate-assisted PoS audit — 18 November](reports/evaluate_pos_audit_2026-11-18.txt)**: two source exports; all 40 unresolved and 113 failed records audited, two failed-to-active corrections corroborated, seven new molecule clusters. Nested panel **317 → 88 → 55 → 4**; ten-year estimates **21.6% / 20.3% / 20.9%**, not lifetime PoS. Vendor-only dispositions remain provisional; broader discovery is not a completed census. [Results and sensitivities](data/evaluate_audit/updated_results.json), [current handoff](context/evaluate_pos_handoff_2026-11-18.txt).

- **[Censoring-adjusted nested peer analysis and Needham's 25%](reports/pos_censoring_adjusted_findings_2026-11-17.txt)** — all 310 retained; failed candidates are not censored at discontinuation. Ten-year approval estimates: 21.8% broad, 21.1% genetic CNS, 22.2% genetic CNS medicines. Recent-cohort, date, missingness and descriptive uncertainty scenarios saved in [results](data/pos_censoring_analysis/results.json). These are finite horizons, not lifetime PoS; 25% remains a plausible but uncalibrated CMP-002 assumption.
- **Previous: [all 310 candidates classified](reports/pos_all_310_status_findings_2026-11-16.txt)** — 42 FDA approved, 113 failed (94 supported + 19 probable), 115 active, 40 unresolved. [Full readable ledger](reports/pos_all_310_status_ledger_2026-11-16.txt), [source-linked records](data/pos_molecule_status/cluster_status.json), and [strict sensitivity / era splits](data/pos_molecule_status/summary.json). Original candidate and qualifying indication retained; distinct successors do not rescue failed candidates. Recent entrants remain included. These status counts are not lifetime PoS.
- **[Six unapproved mature genetic-medicine peers: actual development status](reports/pos_six_program_status_audit_2026-11-16.txt).** Distinguishes efficacy failure, replacement by a successor, sponsor exit, and unresolved continuation. ISIS333611 and CLN2/LX1004 classifications are materially improved; approval arithmetic is unchanged.
- **Interpretation update: [denominator and recency audit](reports/pos_denominator_and_recency_audit_2026-11-16.txt).** The 310-to-74 reduction is 209 newer entrants plus 27 uncertain entry-date boundary cases. Fifty-four of the 74 entered in 2010–2014; the ten-year result should not be foregrounded as the contemporary CMP-002 benchmark. [Every asset's disposition](data/pos_completion/ten_year_denominator_audit.json).
- **Previous: [completed panel findings and PoS interpretation](reports/pos_completed_panel_findings_2026-11-16.txt)**, [calculated approval horizons and every denominator](data/pos_completion/approval_horizon_results.json), [reviewed ledger](data/pos_completion/completed_program_ledger.json), and [method](protocol/pos_completed_panel_method_2026-11-16.txt). All 449 assigned histories reviewed. Included asset clusters tighten **310 → 81 → 48 → four closest ASOs**. Ten-year mature samples give 21/74, 5/20 and 3/10 approvals; these are horizon observations, **not CMP-002 lifetime PoS**. [Current handoff](context/pos_completion_handoff_2026-11-16.txt).
- **Historical preliminary inventory:** [expanded adjudication](reports/pos_expanded_adjudication_2026-11-16.txt) and its [source-linked ledger](reports/pos_adjudication_2026-11-16.html) remain frozen. Their 418 retained / 333 unresolved presentation is superseded by the completed review and separate entry, development-status and approval fields.
- **Correction:** the old `novel_target_at_entry` flag did not establish absence of prior human target exposure. Unsupported flags are now unknown; the earlier uniform novel-target characterization is superseded. The earlier 20% central case remains judgmental, with no evidence here that it is statistically preferable to Needham’s 25%.

- **[Public-source pilot and broader discovery results](reports/pos_pilot_and_broad_universe_2026-11-16.txt)**: eight-program linkage pilot; 6,407-trial inventory across 48 rare-disease search terms; FDA local matching; [review queue](data/pos_nested/candidate_review_queue.json). This is not yet an adjudicated program denominator or an empirical PoS estimate.


- **Historical design: [independent nested-cohort rebuild](protocol/pos_nested_cohort_reset_2026-11-16.txt).** The latest completed-panel method above implements finite-horizon calculations; the earlier odds sensitivity remains a scenario tool.


- **[Three-tier PoS synthesis](reports/pos_three_tier_synthesis_2026-11-16.txt)**: frozen [four closest biological/clinical peers](data/pos_synthesis/closest_biological_clinical_peers_2026-11-16.json), broader 16-asset genetic CNS set, published benchmark anchors and explicit odds sensitivities. No fitted posterior or empirically calibrated blend claimed.


- **[PoS audit decision memo](reports/pos_audit_findings_2026-11-16.txt)** and [full evidence report](reports/pos_audit_2026-11-16.html).
- [PoS peer ledger (CSV)](data/pos_audit/program_ledger.csv), [source registry](data/pos_audit/source_registry.json), [scope/limitations](protocol/pos_audit_design_2026-11-16.txt), and [97 internal checks](data/pos_audit/validation.json).
- Current conclusion: Needham's 25% remains a plausible assumption, not an empirically calibrated estimate. This expanded audit does not establish that it is too high or conservative. Earlier 20% central / 10–35% scenarios are retained as historical judgment, not estimated probabilities.


- [KPI, PoS and post-LOE audit research prompt](protocol/cmp002_kpi_audit_research_prompt_2026-11-16.txt).
- [Current handoff and corrections](context/kpi_audit_prompt_handoff_2026-11-16.txt).
- [Original CAMP sell-side reports](sources/user-provided/sellside/) and [searchable extracted text](sources/extracted/).
- [Source manifest with original hashes](sources/source_manifest.json).
- [Inherited Street reference snapshot](data/street_reference_snapshot.json): historical reported inputs, not an independent forecast or fresh market valuation.
- [Project 2 comparator dossiers](../02_first_entry_dmt_forecast_study/data/independent/analogue_matrix.csv) and [full candidate library](../02_first_entry_dmt_forecast_study/data/independent/candidate_universe.json).

## Important interpretation notes

Keep product sales conditional on approval separate from probability-adjusted valuation and company-attributable economics. Needham's detailed model peaks at approximately $2.106bn in 2046, while its peak-multiple table uses $1.843bn in 2043; that mismatch remains unresolved. Its 50/50 collaboration discussion refers to Stoke/Acadia, not CMP-002.

The existing historical comparator library is useful for commercial discovery but is approval-selected. Build new KPI-specific peer groups, particularly an inception-based PoS cohort including failures, discontinuations and unresolved programs. Prefer relevant recent experience and stage-matched pre-human-data evidence without treating immature outcomes as known.

## Where new work belongs

Use this project's `protocol/` for research plans, `data/` for evidence and model inputs, `sources/` for provenance/originals, and `context/` for concise handoffs. Add `models/`, `reports/` and `scripts/` as actual deliverables are created. Do not store the independent forecast under Project 2 or treat a bullish narrative as a required result.

[Back to both projects](../README.md)
