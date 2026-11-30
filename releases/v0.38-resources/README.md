# XAI_DTI v0.38 reproducibility resources

Study resource release `v0.38-resources`, 30 November 2026. This release tracks the saved scientific materials and R2 figures used in v0.38. It extends the pinned frozen-model and saved-prediction releases below. [Release and downloads](https://github.com/XaiDtiSubmission/XAI_DTI/releases/tag/v0.38-resources)

## Downloads and verification

| Asset | Contents |
| --- | --- |
| `XAI_DTI_v0.38_saved_data.zip` | 12 public data attachments AF02–AF12 and AF18, 96 archive members, and a per-member manifest. |
| `XAI_DTI_v0.38_figures.zip` | 59 accepted R2 figure plates in both vector PDF and PNG, plus AF13–AF17 (55 supplementary plates in five volumes). The figure index records panel IDs, alt text, checksums and book locations. |
| `SHA256SUMS` | Download checksums for both ZIPs. |

Keep the download names and run `shasum -a 256 -c SHA256SUMS` in the download directory. On systems with GNU coreutils, use `sha256sum -c SHA256SUMS`. [Release manifest](release_manifest.json) · [Data attachment manifest](data_manifest.json) · [Figure index](figure_index.json)

The v0.38 data bundle keeps the reviewed public bytes of unchanged members. AF07 updates four figure locators; AF09 adds the [TRPV1 sensitivity files](supplement_delta/AF09/); AF12 adds [methods, sensitivity and provenance summaries](supplement_delta/AF12/); AF18 adds [historical R03 verification metadata](supplement_delta/AF18/). Historical locators in saved metadata identify original evidence.

### Frozen assets and external replay

- [v0.23-r01.1](https://github.com/XaiDtiSubmission/XAI_DTI/releases/tag/v0.23-r01.1) provides the 20 formal h0/h1 weight objects, 10 matched caches, 40 FIT-only calibration slots, historical code and saved results. [Archived claim map](https://github.com/XaiDtiSubmission/XAI_DTI/blob/v0.23-r01.1/claims/CLAIM_ASSET_MAP.md)
- [v0.23-r01.2](https://github.com/XaiDtiSubmission/XAI_DTI/releases/tag/v0.23-r01.2) provides the Pack 01 upstream label locators and verifier for 116 groups. Together with the earlier release, saved-prediction replay covers the 5,000-group cohort. The public assets provide 4,884 exact frozen input pairs and labels, and the 116-group upstream path reconstructs labels under the source terms. Those 116 groups' exact frozen inputs remain outside the public replay scope.

## Evidence scope

- **R02.** The original and retained support results use their specified archived references and the same frozen models and calibrators. The retained comparison applies the 726 source-record exclusions to evaluation and observed support. See AF18 for the saved results.
- **R03.** The later registered checks bind the successful batch to WP1 v1.4 and document the reconstruction of 900 selected groups and 991 archived conversions. Two observed duplicate evidence-unit cases were verified within the retained support. The [AF18 receipt](supplement_delta/AF18/r03_historical_execution_and_validation_v0_25.json) and the [AF12 sensitivity summary](supplement_delta/AF12/r03_multirepresentation_review_v0_30.json) define the applicable populations.
- **Pack 01 and TRPV1.** Pack 01 evaluates external prediction. Its full-cohort gain reversal and the one-group TRPV1 exclusion are separate saved comparisons. The later 176-group isolation mapping concerns a separate study. [Pack 01 provenance summary](supplement_delta/AF12/pack01_provenance_audit_v0_26.json) · [TRPV1 saved checks](supplement_delta/AF09/trpv1_replay_checks_v0_30.json)
- **Figures.** The published plates are the accepted R2 artwork from the saved data. The figure bundle records source checksums and the documented use of Codex across plotting code, redraws and verification in the figure refinement workflow. [Archived plotting source and dependencies](plotting/README.md)

The role previously named MODEL_GATE was exposed during development. Compound–target pair separation and entity separation remain distinct. Prediction risk, response approximation and ranking use their original functions, supports and aggregation units. Repackaging and checksum verification were performed on saved outputs.

Project-authored code is MIT. Project-owned models, caches, figures and derived evidence are CC BY 4.0. Third-party sources retain their original terms and attribution. [Rights](../../RIGHTS.md) · [Data sources and licences](../../DATA_SOURCES.md)
