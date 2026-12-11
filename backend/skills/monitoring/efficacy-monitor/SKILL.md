---
name: efficacy-monitor
description: Monitor clinical trial efficacy endpoints through iterative analysis cycles. Use when the user requests "monitor treatment efficacy", "check primary endpoint", "analyze efficacy data", "track clinical response", or "evaluate treatment effect". Best used after EDC data parsing, as part of ongoing trial monitoring. This skill runs repeated analysis cycles until efficacy signals are stable or trial endpoints are reached.
type: workflow
best_for:
  - Tracking primary and secondary efficacy endpoints
  - Interim efficacy analysis for DSMB reports
  - Identifying efficacy trends across treatment arms
  - Continuous efficacy monitoring during trial conduct
allowed-tools:
  - edc-parser
  - Read
  - Write

  - RunCommand
  - SearchCodebase
  - CheckCommandStatus
estimated_time: 10-30 minutes per analysis cycle
---

# Efficacy Monitor

## The Iron Law

**Never interpret efficacy data without statistical rigor.** Every efficacy claim must be backed by appropriate statistical tests, confidence intervals, and pre-specified analysis methods from the protocol. Do not cherry-pick timepoints or endpoints. Report ALL pre-specified endpoints regardless of significance.

## Prerequisites

- Parsed EDC efficacy data (from edc-parser skill)
- Protocol with pre-specified endpoints and analysis methods
- Statistical analysis plan (SAP) if available
- Baseline characteristics for covariate adjustment

## Tools Used

| Tool | Function | Purpose |
|------|----------|---------|
| `edc-parser` | `parse_edc(file_path)` | Parse EDC data to obtain efficacy_endpoints.csv |

## The Loop

### CYCLE 1 — Load and Validate Efficacy Data

Load efficacy endpoint data using the `edc-parser` tool:
```bash
# Run edc-parser to parse EDC export file
python tools/edc-parser/edc_parser_adapter.py <path_to_edc_file> --output-dir output/<study_id>/
```

The tool will produce `efficacy_endpoints.csv` in the output directory. Load this file for analysis.

Validate:
- [ ] All randomized subjects included (ITT population)
- [ ] Baseline values recorded for change-from-baseline endpoints
- [ ] Visit windows match protocol schedule
- [ ] No post-baseline data before treatment start
- [ ] Treatment arm assignment verified against randomization list

If validation fails: **Stop. Do not proceed.** Log issues and request data clarification.

### CYCLE 2 — Calculate Primary Endpoint

For each treatment arm:
1. Calculate point estimate (mean, proportion, HR, etc.)
2. Compute 95% confidence interval
3. Perform pre-specified statistical test (t-test, ANOVA, log-rank, etc.)
4. Calculate p-value (two-sided unless protocol specifies one-sided)

Use the efficacy data from `efficacy_endpoints.csv` (produced by edc-parser) to calculate:
- Treatment arm change from baseline vs control arm change from baseline
- Effect size with 95% confidence interval
- Appropriate statistical test per SAP

Output format:
```
Primary Endpoint: <endpoint_name>
Treatment Arm (n=<N>): Mean = <value>, SD = <value>
Control Arm (n=<N>): Mean = <value>, SD = <value>
Difference: <effect_size> (95% CI: <lower> to <upper>)
P-value: <p_value>
Statistical Test: <test_name>
```

### CYCLE 3 — Calculate Secondary Endpoints

Repeat Cycle 2 methodology for ALL pre-specified secondary endpoints:
- Do not skip non-significant endpoints
- Apply multiplicity adjustment if specified in SAP
- Note which endpoints are exploratory vs. confirmatory

### CYCLE 4 — Subgroup and Sensitivity Analyses

Run pre-specified subgroup analyses:
- Age groups, sex, disease severity, prior treatment
- Per-protocol population (exclude major protocol violators)
- Missing data sensitivity (LOCF, MI, mixed model)

**WARNING**: Subgroup findings are hypothesis-generating unless pre-specified with interaction tests.

### CYCLE 5 — Trend Analysis (Longitudinal)

For trials with multiple timepoints, analyze efficacy trajectories over time using the longitudinal data from `efficacy_endpoints.csv`. Apply appropriate longitudinal methods (e.g., MMRM) as specified in the SAP. Plot trajectories by treatment arm with confidence bands.

### Verify Analysis

Cross-check results:
- [ ] Sample sizes match across analyses
- [ ] Confidence intervals are consistent with p-values
- [ ] Direction of effect is clinically plausible
- [ ] No data leakage between arms
- [ ] Missing data handled per SAP

If discrepancies found: **Go back to CYCLE 1.** Re-examine data.

### CYCLE 6 — Generate Efficacy Report

Structure:
1. Executive summary (treatment effect, significance)
2. Primary endpoint analysis (detailed)
3. Secondary endpoint results (table format)
4. Subgroup analyses
5. Sensitivity analyses
6. Safety-efficacy balance note
7. Limitations and caveats
8. Recommendations for DSMB/sponsor review

Save to: `output/<study_id>/efficacy_report_<cycle_date>.md`

### Repeat

Return to CYCLE 1 when:
- New EDC data arrives (scheduled data refresh)
- DSMB requests updated analysis
- Protocol amendment changes endpoints
- Safety signals require efficacy re-evaluation

Exit the loop when:
- [ ] All pre-specified analyses completed
- [ ] DSMB/sponsor review completed
- [ ] Database lock achieved
- [ ] CSR efficacy section finalized

## Common Rationalizations

| Excuse | Reality |
|--------|---------|
| "I'll just look at the primary endpoint" | Protocol requires ALL endpoints. Skipping is scientific misconduct. |
| "The p-value is 0.06, close enough to claim efficacy" | 0.06 is NOT significant. Report the finding as non-significant. |
| "I'll exclude these outliers to improve results" | Exclusions must follow pre-specified criteria, not data-driven decisions. |
| "Let me check multiple subgroups until I find significance" | This is p-hacking. Only pre-specified subgroups with interaction tests are valid. |
| "I'll use one-sided test to get better p-value" | Use the test specified in the protocol/SAP. Do not change methodology post-hoc. |
| "The missing data is minimal, I'll ignore it" | Even 5% missing data can bias results. Apply SAP-specified handling method. |

## Completion Checklist

- [ ] ITT population defined and justified
- [ ] Primary endpoint analyzed per SAP
- [ ] All secondary endpoints analyzed
- [ ] Multiplicity adjustment applied if required
- [ ] Subgroup analyses limited to pre-specified groups
- [ ] Sensitivity analyses completed
- [ ] Missing data handling documented
- [ ] Results reproducible (code + data versioned)
- [ ] Clinical significance discussed alongside statistical significance
- [ ] Limitations acknowledged
- [ ] No post-hoc analyses presented as confirmatory
- [ ] Human reviewer has validated the report
