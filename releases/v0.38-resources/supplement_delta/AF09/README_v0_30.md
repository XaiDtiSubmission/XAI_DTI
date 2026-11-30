# Pack 01 TRPV1 single-group comparison

The archived Pack 01 results cover 1,000 Kd and 4,000 Ki groups. Exclusion of the adjudicated TRPV1 group leaves 999 Kd and 4,000 Ki groups.

- `trpv1_endpoint_balanced_display_v0_30.csv` contains the 14 five-fit endpoint-balanced risk and contrast values in Table S9a, rounded to eight decimal places. Changes are calculated before rounding.
- `trpv1_replay_checks_v0_30.json` gives the aggregate verification checks and counts of negative endpoint-balanced fit contrasts.

To reproduce the comparison, use the published [frozen Pack 01 release](https://github.com/XaiDtiSubmission/XAI_DTI/releases/tag/v0.23-r01.1) and [upstream label replay](https://github.com/XaiDtiSubmission/XAI_DTI/releases/tag/v0.23-r01.2). The bundle reconstructs 116 labels, combines them with 4,884 supplied labels, and checks the 224 archived fields with the frozen scores and original calibrators. The verified group identity and original position are listed in `trpv1_contribution_v0_29.json` in Additional file 12. It is one of the 4,884 supplied groups.

Use the ordered Kd and Ki blocks from the archived replay. Pass the same Kd mask to the absolute-error arrays for the two heads and the two frozen calibrators for each fit, leaving Ki unchanged. Average within endpoints, give the two endpoint means equal weight, and average the resulting four risks over the five fits per pipeline. Form each contrast as the comparison function risk minus the refitted-head risk. Sections S9.2 and S9.3 define the aggregation and the numerical check. Project and upstream data keep their release-specific terms.
