---
name: patient-profile
description: Build comprehensive patient profiles from clinical trial data. Use when the user requests "create patient profile", "generate subject summary", "view patient timeline", "build subject narrative", or "compile patient data overview". Best used after EDC data parsing, before individual patient reviews or medical monitoring activities. Produces a complete longitudinal view of each subject's trial journey.
type: workflow
best_for:
  - Creating individual subject narratives for clinical study reports
  - Medical monitoring of individual patient progress
  - Investigator site review of enrolled subjects
  - Patient-level data exploration for safety investigations
  - Regulatory inspection preparation (subject binder)
allowed-tools:
  - edc-parser
  - Read
  - Write
  - RunCommand
  - SearchCodebase
estimated_time: 3-10 minutes per patient profile
---

# Patient Profile Builder

## Core Principle

**Every patient tells a story — make it complete and accurate.** A patient profile must present all available data in chronological order, with no gaps, no cherry-picking, and clear distinction between planned and actual events. The profile must be readable by clinicians who may not be familiar with the study database structure.

## Prerequisites

- Parsed EDC data from all domains (edc-parser output)
- Protocol schedule of assessments (visit windows, required tests)
- Subject ID(s) to profile
- Medical terminology references (MedDRA, WHO-DD)

## Tools Used

| Tool | Function | Purpose |
|------|----------|---------|
| `edc-parser` | `parse_edc(file_path)` | Parse EDC data to obtain all subject domains (demographics, visits, labs, AEs, efficacy) |

## Steps

### Step 1: Gather Subject Demographics

Parse the EDC file using the `edc-parser` tool:
```bash
python tools/edc-parser/edc_parser_adapter.py <path_to_edc_file> --output-dir output/<study_id>/ --study-id <study_id>
```

The tool produces: `demographics.csv`, `visits.csv`, `lab_results.csv`, `adverse_events.csv`, `efficacy_endpoints.csv`.

Collect baseline information from `demographics.csv`:
```
Subject ID: <ID>
Site: <site_number> - <site_name>
Country: <country>
Age: <age> at screening
Sex: <sex>
Race: <race>
Ethnicity: <ethnicity>
Informed Consent Date: <date>
Randomization Date: <date>
Treatment Arm: <arm> (if randomized)
Stratification Factors: <factors>
```

### Step 2: Build Visit Timeline

Construct chronological visit history:

```
Visit Timeline
==============
Date           | Visit              | Status      | Window Compliance
---------------|--------------------|-------------|-------------------
2024-01-15     | Screening          | Completed   | On schedule
2024-01-22     | Baseline/Day 1     | Completed   | On schedule
2024-02-05     | Week 2 (Visit 2)   | Completed   | +1 day (acceptable)
2024-02-19     | Week 4 (Visit 3)   | Missed      | -3 days (outside window)
2024-03-04     | Week 6 (Visit 4)   | Completed   | On schedule
...            | ...                | ...         | ...
```

Flag:
- Missed visits
- Visits outside protocol window
- Unscheduled visits
- Early termination visit (if applicable)

### Step 3: Compile Treatment Exposure

```
Treatment Exposure
==================
Study Drug: <drug_name>
First Dose Date: <date>
Last Dose Date: <date>
Total Days on Treatment: <days>
Dose Modifications:
  - <date>: Dose reduced from X to Y (reason: <reason>)
  - <date>: Dose interrupted from <start> to <end> (reason: <reason>)
  - <date>: Treatment discontinued (reason: <reason>)
Compliance: <percentage>% of planned doses administered
```

### Step 4: Aggregate Efficacy Assessments

Timeline of efficacy measurements:
```
Date       | Visit    | Endpoint           | Value    | Unit    | Change from Baseline
-----------|----------|--------------------|----------|---------|----------------------
2024-01-22 | Baseline | Primary Score      | 45.2     | points  | -
2024-02-05 | Week 2   | Primary Score      | 38.1     | points  | -7.1 (-15.7%)
2024-03-04 | Week 6   | Primary Score      | 31.5     | points  | -13.7 (-30.3%)
```

Include all primary and secondary endpoint assessments. Note missing assessments.

### Step 5: Compile Safety History

**Adverse Events:**
```
Start Date | End Date   | PT Term           | SOC          | Grade | Relationship | Outcome | Action Taken
-----------|------------|-------------------|--------------|-------|-------------|---------|-------------
2024-01-25 | 2024-02-01 | Headache          | Nervous sys  | 1     | Possible    | Resolved| None
2024-02-10 | Ongoing    | Elevated ALT      | Hepatobiliary| 3     | Probable    | Resolving| Dose reduced
```

**Laboratory Values of Interest** (trending):
```
Test          | Baseline | Visit 2  | Visit 3  | Visit 4  | Unit | Reference Range
--------------|----------|----------|----------|----------|------|----------------
ALT           | 25       | 30       | 85       | 42       | U/L  | 7-56
AST           | 22       | 28       | 65       | 38       | U/L  | 10-40
Creatinine    | 0.9      | 0.9      | 1.0      | 0.95     | mg/dL| 0.7-1.3
```

**Vital Signs & ECG** (clinically significant changes only)

### Step 6: Document Protocol Deviations

```
Date       | Deviation Description                          | Category        | Impact
-----------|------------------------------------------------|-----------------|--------
2024-02-19 | Visit 3 performed outside protocol window      | Schedule        | Minor
2024-02-20 | Concomitant medication not recorded on same day| Documentation   | Minor
```

### Step 7: Generate Patient Profile Report

Combine all sections into a single narrative document:

```
PATIENT PROFILE: <SubjectID>
============================
Generated: <timestamp>
Study: <study_id>
Data Cutoff: <date>

1. Demographics and Baseline Characteristics
2. Study Participation Timeline
3. Treatment Exposure and Compliance
4. Efficacy Assessments
5. Safety History (AEs, Labs, Vital Signs)
6. Concomitant Medications
7. Protocol Deviations
8. Disposition and Completion Status

Data Sources: <list of EDC forms/domains used>
Profile Generated By: <skill name + version>
```

Save to: `output/<study_id>/profiles/<SubjectID>_profile.md`

## Fallback

If data is incomplete for a subject:
1. Clearly mark missing sections as `[DATA NOT AVAILABLE]`
2. List which data domains are missing
3. Note whether the subject withdrew before certain assessments
4. Do not fabricate or extrapolate missing data

## Troubleshooting

| Issue | Solution |
|-------|----------|
| Subject not found in database | Verify SubjectID format; check if subject was screened but not enrolled |
| Conflicting dates across forms | Use earliest date as "event date"; flag discrepancy for data manager |
| Treatment arm unknown | Check randomization log; may be pre-randomization data |
| Lab units inconsistent | Convert to standard units; document conversion factor used |
| AE narrative missing | Note "narrative not available"; flag for medical writer |
| Large number of AEs (>50) | Summarize by SOC; provide detailed table as appendix |
| Subject on multiple studies | Verify this is the correct study; check cross-study participation |
