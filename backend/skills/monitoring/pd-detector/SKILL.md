---
name: pd-detector
description: Detect protocol deviations from clinical trial conduct data. Use when the user requests "detect protocol deviations", "check protocol compliance", "identify ICH GCP violations", "monitor trial conduct quality", or "flag protocol violations". Best used after EDC data parsing, during ongoing monitoring or before database lock. Processes all subject data systematically to identify deviations from protocol-specified procedures.
type: workflow
best_for:
  - Systematic protocol deviation identification
  - Site quality monitoring and compliance assessment
  - Pre-database lock deviation reconciliation
  - Regulatory inspection preparation
  - CAPA (Corrective and Preventive Action) trigger identification
allowed-tools:
  - edc-parser
  - Read
  - Write
  - RunCommand
  - SearchCodebase
estimated_time: 10-30 minutes per site or study
---

# Protocol Deviation Detector

## Core Principle

**Every deviation must be documented, categorized, and assessed for impact.** Do not ignore "minor" deviations — patterns of minor deviations can indicate systemic site issues. Distinguish between protocol deviations and protocol violations (intentional or significant deviations) for regulatory reporting purposes.

## Prerequisites

- Parsed EDC data for all subjects (edc-parser output)
- Protocol with visit schedule, assessment requirements, and procedures
- I/E criteria list
- Protocol-specified lab tests, imaging, and assessments per visit
- Randomization and treatment assignment records
- Site monitoring visit reports (if available)

## Tools Used

| Tool | Function | Purpose |
|------|----------|---------|
| `edc-parser` | `parse_edc(file_path)` | Parse EDC data to obtain visits, labs, AEs, and treatment data |

## Steps

### Step 1: Define Deviation Detection Rules

Parse the EDC file using the `edc-parser` tool:
```bash
python tools/edc-parser/edc_parser_adapter.py <path_to_edc_file> --output-dir output/<study_id>/ --study-id <study_id>
```

Extract protocol requirements and map to detectable rules using the parsed data from `visits.csv`, `lab_results.csv`, `adverse_events.csv`, and `demographics.csv`:

```
Visit Schedule Rules:
- Each visit must occur within [X, Y] days of randomization/previous visit
- Required assessments per visit: [list from protocol schedule]
- Mandatory washout periods: [duration] between prior treatments and screening

Treatment Rules:
- Dosing schedule: [frequency, dose, route]
- Dose modification rules: [criteria and procedures]
- Treatment discontinuation criteria: [list]

Assessment Rules:
- Lab tests required at each visit: [list]
- Imaging schedule: [timepoints]
- ECG/vital signs timing: [relative to dosing]
```

Create detection rules:
```python
deviation_rules = {
    'missed_visit': 'visit_date is null and visit is mandatory',
    'outside_window': 'visit_date not in [protocol_window_start, protocol_window_end]',
    'missing_assessment': 'required_lab_result is null at visit where required',
    'out_of_order': 'visit_n occurred before visit_n-1',
    'wrong_dose': 'administered_dose != protocol_specified_dose',
    'outside_window_lab': 'lab_date not within visit_window',
    'ineligible_enrolled': 'subject enrolled despite not meeting I/E criteria',
}
```

### Step 2: Screen Visit Schedule Deviations

Check each subject's visit compliance:

```python
for subject in subjects:
    for visit in protocol_visits:
        expected_window = calculate_window(visit, subject.randomization_date)
        actual_date = subject.get_visit_date(visit)
        
        if actual_date is None:
            deviations.append({
                'type': 'missed_visit',
                'subject': subject.id,
                'visit': visit.name,
                'severity': assess_severity(visit)
            })
        elif actual_date not in expected_window:
            deviations.append({
                'type': 'outside_window',
                'subject': subject.id,
                'visit': visit.name,
                'days_from_window': calculate_deviation(actual_date, expected_window),
                'severity': 'major' if > 7 days else 'minor'
            })
```

### Step 3: Screen Assessment Deviations

Check required assessments at each visit:

```
Missing Assessments:
  - Subject <ID>, <Visit>: <assessment> not performed
  - Subject <ID>, <Visit>: <lab_test> collected outside protocol window
  - Subject <ID>, <Visit>: <imaging> not performed within [X] days of visit

Incorrect Assessments:
  - Subject <ID>, <Visit>: <test> performed but wrong methodology used
  - Subject <ID>, <Visit>: Assessment performed before dosing (should be after)
  - Subject <ID>, <Visit>: Wrong scale/instrument used for assessment
```

### Step 4: Screen Treatment Deviations

Check treatment compliance:

```
Dosing Deviations:
  - Subject <ID>: Dose <value> mg administered (protocol requires <value> mg)
  - Subject <ID>: Dose missed on <date> (no make-up dose per protocol)
  - Subject <ID>: Dose administered outside required timing window

Treatment Modification Deviations:
  - Subject <ID>: Dose reduced without meeting protocol criteria
  - Subject <ID>: Treatment re-challenged after permanent discontinuation criteria met
  - Subject <ID>: Concomitant prohibited medication used

Treatment Duration Deviations:
  - Subject <ID>: Treatment continued beyond maximum protocol duration
  - Subject <ID>: Early termination without required follow-up visit
```

### Step 5: Screen Eligibility Deviations

Cross-reference with enrollment-check results:
```
Enrollment Deviations:
  - Subject <ID>: Enrolled despite not meeting inclusion criterion I-<n>
  - Subject <ID>: Enrolled despite meeting exclusion criterion E-<n>
  - Subject <ID>: Informed consent obtained after screening procedures began
  - Subject <ID>: Randomized before eligibility confirmation complete
```

### Step 6: Categorize and Assess Impact

Categorize each deviation:

```
Category          | Definition                                    | Example
------------------|----------------------------------------------|---------------------------
Major             | Affects subject safety or data integrity       | Wrong dose, ineligible enrolled
Minor             | Administrative/scheduling deviation            | Visit 2 days outside window
Critical          | Significant risk to subject or trial validity  | No informed consent, data fraud
Systematic        | Recurring pattern across subjects/sites        | Same missed assessment at one site
```

Assess impact:
- **Subject safety**: Does the deviation put the subject at risk?
- **Data integrity**: Does the deviation compromise the validity of endpoint data?
- **Regulatory**: Does the deviation constitute a GCP violation requiring reporting?
- **Systemic**: Is this an isolated incident or a site-level pattern?

### Step 7: Generate Deviation Report

```
PROTOCOL DEVIATION REPORT
=========================
Study: <study_id>
Report Date: <date>
Data Cutoff: <date>

SUMMARY:
Total Deviations: <count>
By Severity:
  Critical: <count>
  Major: <count>
  Minor: <count>
By Category:
  Visit Schedule: <count>
  Missing Assessments: <count>
  Treatment: <count>
  Eligibility: <count>
  Other: <count>
By Site:
  Site <ID>: <count> deviations (<rate>% of subjects)
  Site <ID>: <count> deviations (<rate>% of subjects)

DETAILED LISTING:
[Tabular listing of all deviations with subject, visit, type, category, impact]

SYSTEMIC FINDINGS:
[Finding: Site X has 80% of visit window deviations → site training needed]
[Finding: 5 subjects missing lab at Visit 3 → CRF design issue]

RECOMMENDATIONS:
- Sites with >X% deviation rate: targeted monitoring visit
- Systemic issues: protocol amendment or CRF update
- Subject safety deviations: immediate CAPA

Report Generated By: <skill name + version>
```

Save to: `output/<study_id>/deviations/pd_report_<date>.md`
Save listing to: `output/<study_id>/deviations/pd_listing.csv`

## Fallback

If protocol requirements are unclear:
1. Use the most recent approved protocol version
2. Flag ambiguous requirements as "requires protocol team clarification"
3. Do not assume requirements not explicitly stated in the protocol

## Troubleshooting

| Issue | Solution |
|-------|----------|
| Protocol version mismatch | Use protocol version active during trial conduct; note amendment dates |
| Cannot determine visit window | Check protocol schedule of assessments; if unclear, flag for clarification |
| Deviation count extremely high | Check if detection rules are too strict; verify against protocol text |
| Deviation count zero | Detection rules may be incorrect; manually audit 5 subjects to verify |
| Site comparison unfair | Adjust for site enrollment size; use deviation rate per subject |
| Duplicate deviations | Check if same underlying issue counted multiple times; deduplicate |
