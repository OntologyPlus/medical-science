# Statistical Analysis Plan (SAP) Template

## Overview

This reference provides a template for writing a Statistical Analysis Plan (SAP) that aligns with ICH E9 guidelines. The SAP should be finalized before database lock and before viewing any unblinded data.

## SAP Structure

### 1. Introduction
- Study title and protocol number
- Study objectives
- Brief study design description
- SAP version and date
- Authors and reviewers

### 2. Study Objectives and Endpoints

#### 2.1 Primary Objective
- Clear statement of primary objective
- Primary endpoint definition
- Measurement method and timepoint

#### 2.2 Secondary Objectives
- List of all secondary objectives
- Corresponding secondary endpoints
- Measurement methods and timepoints

#### 2.3 Exploratory Objectives
- List of exploratory objectives
- Clearly labeled as exploratory

### 3. Analysis Populations

| Population | Definition | Primary Use |
|-----------|-----------|-------------|
| Intent-to-Treat (ITT) | All randomized subjects | Primary analysis (if applicable) |
| Full Analysis Set (FAS) | ITT excluding [specific exclusions] | Primary efficacy analysis |
| Per-Protocol (PP) | FAS excluding major protocol violators | Sensitivity analysis |
| Safety Population | All subjects who received ≥1 dose | Safety analysis |

#### 3.1 Population Exclusion Criteria
- List specific criteria for excluding subjects from each population
- Justify each exclusion criterion
- Provide subject flow diagram

### 4. Statistical Methods

#### 4.1 Primary Endpoint Analysis

| Element | Description |
|---------|-------------|
| Endpoint | [specific endpoint name] |
| Analysis Population | [FAS/PP/ITT] |
| Statistical Model | [ANCOVA/CMH/Log-rank/etc.] |
| Model Terms | [treatment, baseline, stratification factors] |
| Estimation Method | [LS means, proportions, hazard ratio] |
| Confidence Interval | [95% CI method] |
| Hypothesis Test | [two-sided alpha=0.05] |
| Missing Data Handling | [MMRM/MI/LOCF] |

#### 4.2 Secondary Endpoint Analysis
- Same level of detail as primary endpoint for each secondary endpoint
- Multiplicity adjustment strategy

#### 4.3 Multiplicity Strategy
- Describe gatekeeping procedure or adjustment method
- Testing hierarchy
- Alpha allocation

### 5. Sample Size Justification
- Assumptions (effect size, variability, dropout rate)
- Formula used
- Software used
- Final sample size
- Power calculation

### 6. Subgroup Analyses
- List ALL pre-specified subgroups
- Interaction test method
- Interpretation guidance (exploratory)

| Subgroup Variable | Levels | Interaction Test |
|------------------|--------|-----------------|
| Age | <65, ≥65 | Treatment × Age interaction |
| Sex | Male, Female | Treatment × Sex interaction |
| Region | [list regions] | Treatment × Region interaction |
| Disease severity | Mild, Moderate, Severe | Treatment × Severity interaction |

### 7. Sensitivity Analyses

| Analysis | Purpose | Method |
|----------|---------|--------|
| PP population analysis | Assess robustness to protocol violations | Same as primary on PP population |
| Missing data sensitivity | Assess impact of missing data assumptions | [Pattern-mixture model/Tipping point] |
| Covariate adjustment | Assess impact of covariate selection | [Alternative model specification] |

### 8. Safety Analysis
- Safety population definition
- AE summary methods (by SOC, PT, severity, relationship)
- Lab analysis methods (shift tables, Hy's Law)
- Vital signs analysis methods

### 9. Interim Analysis (if applicable)
- Timing of interim analysis
- Stopping rules
- Alpha spending function
- DSMB charter reference

### 10. Software
- Statistical software and version
- SAS macros or R packages used
- Random seed settings for reproducibility

### 11. Change History
| Version | Date | Change Description | Author |
|---------|------|-------------------|--------|

## Key Statistical Methods Reference

### ANCOVA for Continuous Endpoints
```
Model: Y = μ + treatment + baseline + stratification + ε
Estimand: Treatment effect (difference in LS means)
CI: Based on model-based standard errors
Test: Two-sided t-test at alpha=0.05
```

### CMH Test for Binary Endpoints
```
Stratified analysis by randomization strata
Estimand: Treatment difference in proportions (or odds ratio)
CI: Mantel-Haenszel confidence interval
Test: CMH chi-square test
```

### Log-Rank Test for Time-to-Event Endpoints
```
Stratified log-rank test by randomization strata
Estimand: Hazard ratio (from Cox model)
CI: Based on Cox model standard errors
Test: Stratified log-rank test
KM curves: Kaplan-Meier estimates with Greenwood SE
Median: Kaplan-Meier estimate of median survival time
```

### MMRM for Longitudinal Endpoints
```
Model: Y = μ + treatment × visit + baseline × visit + stratification + visit + ε
Covariance: Unstructured or AR(1)
Missing data: MAR assumption
Estimand: Treatment effect at each visit
```

## References

- ICH E9: Statistical Principles for Clinical Trials
- ICH E9(R1): Estimands and Sensitivity Analysis
- FDA Guidance: Statistical Considerations for Clinical Trials
- EMA Guideline on Adjustment for Baseline Covariates
