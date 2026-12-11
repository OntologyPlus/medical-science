# ICH E9 Guideline: Statistical Principles for Clinical Trials

## Overview

ICH E9 provides guidance on the statistical principles for designing, conducting, analyzing, and reporting clinical trials. This document summarizes the key principles relevant to efficacy monitoring.

## Key Principles for Efficacy Analysis

### 1. Analysis Populations

**Intent-to-Treat (ITT):** All randomized subjects should be included in the primary analysis, analyzed according to their randomized treatment group regardless of the treatment actually received.

**Full Analysis Set (FAS):** The ITT population with minimal exclusions (e.g., subjects who never received the study drug and have no post-baseline data).

**Per-Protocol (PP):** Subset of FAS excluding subjects with major protocol violations that could affect efficacy outcomes.

### 2. Primary Endpoint Analysis

The primary endpoint analysis must be:
- Pre-specified in the protocol and SAP
- Based on the ITT or FAS population
- Using the statistical method specified in the SAP
- Reported with point estimate, confidence interval, and p-value

### 3. Multiplicity Issues

When multiple endpoints or analyses are performed, the overall type I error rate must be controlled:
- **Gatekeeping procedures:** Hierarchical testing where testing proceeds only if the previous test is significant
- **Bonferroni correction:** Adjust alpha by dividing by the number of tests
- **Hochberg procedure:** Step-up procedure that is more powerful than Bonferroni

### 4. Missing Data

Missing data handling must be:
- Pre-specified in the SAP
- Based on plausible assumptions
- Addressed through sensitivity analyses

Common methods:
- **LOCF (Last Observation Carried Forward):** Conservative but potentially biased
- **Multiple Imputation (MI):** Creates multiple complete datasets
- **Mixed Model for Repeated Measures (MMRM):** Uses all available data under MAR assumption

### 5. Subgroup Analyses

Subgroup analyses should be:
- Pre-specified in the protocol
- Limited in number
- Based on baseline characteristics
- Interpreted with caution (interaction tests are required)

Post-hoc subgroup findings are hypothesis-generating only.

### 6. Interim Analysis

If interim analyses are planned:
- Group sequential designs must pre-specify stopping rules
- Alpha spending functions control overall type I error
- DSMB charter must define procedures

## Reporting Requirements

Every efficacy analysis report must include:
1. Analysis population definitions with justification
2. Number of subjects analyzed per population
3. Statistical method with rationale
4. Point estimate with 95% CI
5. P-value (two-sided unless justified otherwise)
6. Sensitivity analyses results
7. Subgroup analyses (pre-specified only)
8. Missing data handling method and impact assessment

## References

- ICH E9: Statistical Principles for Clinical Trials (1998)
- ICH E9(R1): Addendum on Estimands and Sensitivity Analysis (2019)
- ICH E10: Choice of Control Group and Related Issues
