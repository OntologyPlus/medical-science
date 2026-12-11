# Patient Profile Generation Guidelines

## Overview

This reference provides guidelines for creating comprehensive patient profiles that present all available clinical trial data in a complete, chronological narrative for each subject.

## Core Principles

1. **Completeness:** Include ALL available data for the subject across all domains
2. **Chronological Order:** Present events in the order they occurred
3. **Source Attribution:** Reference the source data for every data point
4. **No Cherry-Picking:** Include both positive and negative findings
5. **Clinical Readability:** Format for review by clinicians who may not know the database structure

## Required Sections

### 1. Demographics and Baseline
- Subject ID
- Site ID and name
- Country
- Age at screening
- Sex
- Race and ethnicity
- Informed consent date
- Randomization date
- Treatment arm assignment
- Stratification factors

### 2. Medical History
- Prior medical conditions
- Prior anti-cancer therapies (if applicable)
- Baseline disease characteristics
- ECOG/Karnofsky performance status

### 3. Study Participation Timeline
- Date-stamped list of all visits
- Planned vs actual visit dates
- Window compliance assessment
- Missed visits flag
- Unscheduled visits note

### 4. Treatment Exposure
- First dose date
- Last dose date
- Total days on treatment
- Number of cycles completed
- Dose modifications (reductions, interruptions, discontinuations)
- Compliance percentage
- Reason for treatment discontinuation

### 5. Efficacy Assessments
- Timeline of all efficacy measurements
- Change from baseline calculations
- Response assessments (CR/PR/SD/PD per RECIST if applicable)
- Missing efficacy assessments flag

### 6. Safety History
- All adverse events (chronological)
- Laboratory values trending (key safety labs)
- Vital signs changes
- ECG findings (if applicable)
- Concomitant medications

### 7. Protocol Deviations
- All deviations associated with this subject
- Category and severity
- Impact assessment

### 8. Disposition
- Completion status
- Date of last contact
- Reason for withdrawal (if applicable)
- Follow-up data availability

## Data Sources

All data should be sourced from EDC parser output:
- `demographics.csv` — subject baseline characteristics
- `visits.csv` — visit schedule and compliance
- `lab_results.csv` — laboratory measurements
- `adverse_events.csv` — AE records
- `efficacy_endpoints.csv` — efficacy assessments

## Formatting Standards

- Use tables for data presentation where appropriate
- Use chronological timelines for event sequences
- Highlight clinically significant findings
- Flag missing data with `[NOT AVAILABLE]`
- Include data cutoff date on every profile

## References

- ICH E3: Structure and Content of Clinical Study Reports
- ICH E6(R3): Good Clinical Practice
- CDISC SDTM: Subject Data Tabulation Model
