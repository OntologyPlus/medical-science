---
name: statistical-analysis
description: Perform statistical analysis of clinical trial data through iterative validation and refinement cycles. Use when the user requests "run statistical analysis", "analyze clinical trial data", "perform hypothesis testing", "calculate sample size", "analyze survival data", or "build statistical model". Best used after EDC data parsing and TFL generation. This skill runs repeated analysis cycles until statistical results are validated and reproducible.
type: workflow
best_for:
  - Confirmatory analysis of primary and secondary endpoints
  - Exploratory and subgroup analyses
  - Sample size calculation and power analysis
  - Survival analysis (Kaplan-Meier, Cox regression)
  - Mixed model analysis for repeated measures
  - Interim analysis and group sequential designs
allowed-tools:
  - edc-parser
  - tfl-parser
  - Read
  - Write
  - RunCommand
  - SearchCodebase
  - CheckCommandStatus
estimated_time: 30 minutes - 2 hours per analysis cycle
---

# Statistical Analysis

## The Iron Law

**Never change the analysis method after seeing the data.** All analyses must follow the pre-specified Statistical Analysis Plan (SAP). Post-hoc method changes constitute data dredging and invalidate confirmatory conclusions. If the SAP-specified method is not feasible, document the issue and seek statistical review — do not unilaterally switch methods.

## Prerequisites

- Parsed clinical trial data (from edc-parser skill)
- Statistical Analysis Plan (SAP) with pre-specified methods
- Protocol objectives and endpoints
- Randomization list and stratification factors
- Define.xml for variable definitions
- Software environment (R with clinical trials packages, or SAS)

## Tools Used

| Tool | Function | Purpose |
|------|----------|---------|
| `edc-parser` | `parse_edc(file_path)` | Parse EDC data to obtain efficacy, AE, and lab datasets |
| `tfl-parser` | `parse_tfl(tfl_files)` | Parse TFL files to verify analysis outputs match TFL data |

## The Loop

### CYCLE 1 — Data Preparation and Population Definition

Parse EDC data using the `edc-parser` tool:
```bash
python tools/edc-parser/edc_parser_adapter.py <path_to_edc_file> --output-dir output/<study_id>/ --study-id <study_id>
```

The tool produces: `efficacy_endpoints.csv`, `adverse_events.csv`, `lab_results.csv`, `demographics.csv`, `visits.csv`.

Define analysis populations per SAP using the parsed data:

Document population exclusions:
```
Population Selection Log
========================
Randomized subjects: <N>
Excluded from ITT: <n> (reason: <reasons>)
ITT population: <N>
Excluded from FAS: <n> (reason: <reasons>)
FAS population: <N>
Excluded from PP: <n> (reason: <reasons>)
PP population: <N>
```

Verify population definitions match SAP exactly.

### CYCLE 2 — Descriptive Statistics

Generate descriptive statistics for all populations using the datasets produced by `edc-parser`. Calculate:
- Continuous variables: n, mean, SD, median, min, max, Q1, Q3
- Categorical variables: n, percentage

Output tables:
- Demographics and baseline characteristics (by treatment arm)
- Disease characteristics at baseline
- Prior treatment history
- Baseline disease severity

Verify: Baseline balance between arms (descriptive only — no p-values for baseline comparisons per ICH E9).

### CYCLE 3 — Primary Endpoint Analysis

Execute SAP-specified primary endpoint analysis using the `efficacy_endpoints.csv` data from `edc-parser`:

**For continuous endpoints:**
- Fit ANCOVA model: post-baseline value ~ treatment + baseline + stratification factors
- Extract LS means, confidence intervals, and p-values

**For binary endpoints:**
- Apply logistic regression or Cochran-Mantel-Haenszel test with stratification

**For time-to-event endpoints:**
- Generate Kaplan-Meier curves and perform log-rank test
- Fit Cox proportional hazards model for hazard ratio estimation

Document results:
```
Primary Endpoint Analysis
=========================
Endpoint: <name>
Analysis Population: <FAS/PP/ITT>
Statistical Method: <ANCOVA/CMH/Log-rank/etc.>
Treatment Arm: <estimate> (95% CI: <lower> to <upper>)
Control Arm: <estimate> (95% CI: <lower> to <upper>)
Treatment Difference: <difference> (95% CI: <lower> to <upper>)
P-value: <p_value>
Statistical Significance: <Yes/No at alpha=0.05>
```

### CYCLE 4 — Secondary Endpoint Analysis

Repeat CYCLE 3 methodology for ALL pre-specified secondary endpoints:
- Apply multiplicity adjustment if specified in SAP (gatekeeping, Hochberg, etc.)
- Report adjusted and unadjusted p-values
- Note which endpoints are statistically significant after adjustment

```
Secondary Endpoint Results
==========================
Endpoint          | Estimate (95% CI)      | Unadj p | Adj p  | Significant
------------------|------------------------|---------|--------|------------
Secondary 1       | X.X (X.X to X.X)       | 0.023   | 0.046  | Yes
Secondary 2       | X.X (X.X to X.X)       | 0.087   | 0.087  | No
Secondary 3       | X.X (X.X to X.X)       | 0.001   | 0.003  | Yes
```

### Verify Analysis

Quality checks:
- [ ] Analysis populations defined per SAP
- [ ] Statistical methods match SAP specifications
- [ ] Missing data handled per SAP (LOCF, MI, MMRM, etc.)
- [ ] Multiplicity adjustment applied if required
- [ ] Stratification factors included in analysis
- [ ] Results reproducible (seed set, code versioned)
- [ ] Assumptions checked (normality, proportional hazards, etc.)
- [ ] No post-hoc method changes

If any check fails: **Return to CYCLE 1.** Correct the issue and re-run.

### CYCLE 5 — Subgroup and Sensitivity Analyses

**Subgroup analyses** (pre-specified only):
- For each pre-specified subgroup, run the primary analysis on the subgroup data
- Calculate interaction p-value (treatment × subgroup)

**Sensitivity analyses:**
- Per-protocol population analysis
- Different missing data assumptions (best case, worst case)
- Different model specifications
- Outlier sensitivity (with/without outliers per pre-specified criteria)

### CYCLE 6 — Diagnostic Checks

Validate statistical assumptions:

```python
# ANCOVA assumptions
# Residual normality
from scipy import stats
_, shapiro_p = stats.shapiro(model.resid)

# Homogeneity of variance
_, levene_p = stats.levene(group1_residuals, group2_residuals)

# Proportional hazards assumption (Cox model)
from lifelines import CoxPHFitter
cph.check_assumptions()
```

Document assumption violations and their impact on conclusions.

### CYCLE 7 — Generate Statistical Report

Structure:
1. Analysis populations and rationale
2. Descriptive statistics
3. Primary endpoint analysis (detailed)
4. Secondary endpoint analysis
5. Subgroup analyses
6. Sensitivity analyses
7. Diagnostic checks and assumption validation
8. Software and version information
9. Reproducibility statement

Save to: `output/<study_id>/statistical_analysis_report.md`
Save code to: `output/<study_id>/analysis_scripts/`

### Repeat

Return to CYCLE 1 when:
- SAP is amended
- New data arrives (interim analysis)
- DSMB requests additional analyses
- Statistical reviewer identifies issues
- Regulatory agency requests re-analysis

Exit the loop when:
- [ ] All SAP-specified analyses completed
- [ ] All diagnostic checks passed
- [ ] Results validated by independent statistician
- [ ] Analysis scripts are reproducible
- [ ] Human statistician has signed off

## Common Rationalizations

| Excuse | Reality |
|--------|---------|
| "The SAP method doesn't work for this data" | Document the issue and consult a statistician. Don't change methods unilaterally. |
| "I'll try different methods and report the best one" | This is p-hacking. Use the pre-specified method regardless of the result. |
| "The p-value is borderline, let me adjust the model" | Borderline results are valid results. Report them honestly. |
| "This subgroup looks interesting, let me test it" | Post-hoc subgroup analyses are exploratory. Label them as such. |
| "The assumption violation is minor, I'll ignore it" | Document all assumption violations and their potential impact. |
| "I don't need to set a seed for reproducibility" | Always set random seeds. Reproducibility is mandatory for regulatory submissions. |

## Completion Checklist

- [ ] Analysis populations defined and justified per SAP
- [ ] All primary endpoint analyses completed per SAP
- [ ] All secondary endpoint analyses completed per SAP
- [ ] Multiplicity adjustment applied if required
- [ ] All pre-specified subgroup analyses completed
- [ ] Sensitivity analyses completed
- [ ] Statistical assumptions checked and documented
- [ ] Missing data handled per SAP
- [ ] Software and version documented
- [ ] Analysis scripts are reproducible
- [ ] Results match TFL outputs (cross-verification)
- [ ] Independent statistician has reviewed
- [ ] Human statistician has signed off
