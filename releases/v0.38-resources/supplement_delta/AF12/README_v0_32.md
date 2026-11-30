# Methods and dictionaries for the v0.32 submission candidate

Use this guide with Additional file 1, the supplementary methods and results. The existing members document the frozen input representation, protocol and data provenance. The `tables` field in `data_dictionary.json` brings together the 21 dictionaries supplied with Data S1–S6 in Additional files 2–7.

## S13.7 · Reference weights after the additional exclusion

The additional mask removes 12 groups from the support retained after the 726-record exclusion. For complete \(O_{\mathrm{SRC}}\), each source with surviving links has two reference distributions rebuilt from its retained FIT donor rows. The row-uniform weight is \(1/n\) for each of the \(n\) rows. The protein-input-uniform scheme gives each of the \(K\) retained donor protein-input sequence groups a total weight of \(1/K\), shared equally across its \(n_g\) rows for row weight \(1/(K n_g)\). For anchored deletion, sources with changed links use the applicable weights to rebuild \(\bar q_I\) before computing \(\lvert y-(h_1-\bar q_I)\rvert\). Sources with unchanged links reuse the stored values. Sources without surviving links are excluded. The restricted path reference weights surviving original links equally within each source, with no replacement links.

## Table S25 · Selected path denominators

The original and follow-up path denominators are under `sensitivity_support.path_original` and `sensitivity_support.path_recheck` in [r03_multirepresentation_review_v0_30.json](r03_multirepresentation_review_v0_30.json). Within each panel's `Kd` or `Ki` key, `baseline_sources` and `baseline_links_or_slots` give the R02 support. The `sensitivity_sources` and `sensitivity_links_or_slots` fields give the counts after the additional 12-group exclusion. These counts apply to full-drug displacement for the GINE predictor \(h_1\) and update \(q\) across the five fixed fits. Each endpoint weights its nonempty sources equally. Each source weights its surviving original links equally. The pooled results give equal weight to the two endpoints and to the five fits.

## Table S26 · Anchored contrasts that changed sign

[r03_anchored_sign_changes_display_v0_32.csv](r03_anchored_sign_changes_display_v0_32.csv) lists all eight sign changes in Table S26 in table order. The first five fields identify the pipeline, fit, endpoint layer, reference and original contrast key. The final three fields give the R02 retained value, the value after the extra exclusion and their difference in pAffinity. Each difference is calculated before rounding. The enumeration covers the 360 saved contrast comparisons across pipelines, references, the individual-fit and five-fit layers, and the Kd, Ki and equal-weight Kd/Ki layers. The \(J30_{\mathrm{aff}}\) and \(J30_{\mathrm{1d}}\) entries are shown under both references because those risks use common sources. Additional file 18 (Data S8) describes the R02 analysis and its retained-support baseline. This file covers the additional 12-group comparison.

## S9.1 · Pack 01 provenance and later quarantine

The `targeted_source_adjudication` entry in [pack01_provenance_audit_v0_26.json](pack01_provenance_audit_v0_26.json) and the statements in [README_v0_27.md](README_v0_27.md) record the historical stage when a TRPV1 exclusion estimate was unavailable. [trpv1_contribution_v0_29.json](trpv1_contribution_v0_29.json) adds verification of the group's contribution. Supplementary Section S9.3 and Additional file 9 give the completed comparison between the archived 5,000-group cohort (1,000 Kd and 4,000 Ki) and the single-group-excluded 4,999-group cohort (999 Kd and 4,000 Ki).

The later five-pack retraining study quarantined 176 Pack 01 label groups (32 Kd and 144 Ki) in 165 quarantined components containing Pack 01 members. Each group was recorded in at least one cross-role hard-key match in that study before quarantine.

| Recorded hard dependency key types for the Pack 01 label group | Kd | Ki | Total |
| --- | ---: | ---: | ---: |
| Conservative 2D input pair only | 11 | 133 | 144 |
| Full stereochemical input pair, conservative 2D input pair and parent InChIKey/target pair | 21 | 11 | 32 |
| All quarantined Pack 01 groups | 32 | 144 | 176 |

The counts use unique Pack 01 group identities recorded as `QUARANTINE`, unique component identifiers and the direct members of the `BEFORE_QUARANTINE` cross-role matches. The full and 2D input pairs use the actual protein sequence hash. The parent pair uses the target accession. The TRPV1 group belonged to a singleton training component in the later study. Individual exposure and the applicability of the later dependency matches to the earlier frozen-prediction evaluation remain unverified.

The public [frozen prediction release](https://github.com/XaiDtiSubmission/XAI_DTI/releases/tag/v0.23-r01.1) and [label replay bundle](https://github.com/XaiDtiSubmission/XAI_DTI/releases/tag/v0.23-r01.2) support verification of 224 archived numerical fields for the 5,000-group baseline, using 116 reconstructed and 4,884 supplied labels. The exact frozen molecular and protein inputs for the 116 replayed groups are outside the label replay's scope. Additional file 9 describes the single-group mask and the risk aggregation, and provides the Table S9a values and replay checks.
