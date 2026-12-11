---
name: enrollment-check
description: Verify subject eligibility against clinical trial inclusion/exclusion criteria through iterative review cycles. Use when the user requests "check inclusion criteria", "verify exclusion criteria", "assess patient eligibility", "screen subject enrollment", or "validate I/E criteria". Best used during subject screening phase, before randomization. This skill runs repeated review cycles until all criteria are conclusively assessed for each subject.
type: workflow
best_for:
  - Pre-randomization eligibility verification
  - Site monitoring of enrollment compliance
  - Retrospective review of enrolled subjects
  - Protocol deviation identification for screening failures
  - Training site staff on I/E criteria application
allowed-tools:
  - edc-parser
  - Read
  - Write
  - RunCommand
  - SearchCodebase
  - CheckCommandStatus
estimated_time: 5-20 minutes per subject
---

# Enrollment Criteria Checker

## The Iron Law

**When in doubt, the subject is NOT eligible.** Every criterion must be verified with source data. "Not documented" equals "not met." Do not use clinical judgment to override explicit protocol criteria — if the protocol says exclude, exclude. Document every criterion assessment with source reference.

## Prerequisites

- Protocol with numbered inclusion/exclusion criteria
- Subject screening data (EDC screening form or source documents)
- Laboratory results for screening labs
- Medical history records
- Prior and concomitant medication records
- Imaging/diagnostic reports (if criteria reference specific tests)

## Tools Used

| Tool | Function | Purpose |
|------|----------|---------|
| `edc-parser` | `parse_edc(file_path)` | Parse EDC data to obtain demographics and screening data |

## The Loop

### CYCLE 1 — Criterion Extraction and Mapping

Extract ALL inclusion and exclusion criteria from protocol:

```
Inclusion Criteria:
I-1: Age ≥ 18 years at screening
I-2: Histologically/cytologically confirmed diagnosis of <disease>
I-3: ECOG performance status 0-1
I-4: Measurable disease per RECIST v1.1
I-5: Adequate organ function (lab values within specified ranges)
...

Exclusion Criteria:
E-1: Prior treatment with <specific therapy>
E-2: Active autoimmune disease requiring immunosuppression
E-3: Known hypersensitivity to study drug or excipients
E-4: Pregnant or breastfeeding women
E-5: Participation in another interventional trial within 30 days
...
```

Map each criterion to:
- Data source (lab form, medical history, imaging report, etc.)
- Verification method (documented value, calculation, clinical assessment)
- Acceptable range/threshold
- Timing requirement (e.g., "within 28 days before screening")

### CYCLE 2 — Inclusion Criteria Assessment

For EACH inclusion criterion, verify:

```
Criterion I-1: Age ≥ 18 years
  Source: Demographics form, Date of Birth field
  Calculation: Screening date (2024-03-15) - DOB (1965-08-22) = 58 years
  Result: ✅ MET (58 ≥ 18)

Criterion I-2: Confirmed diagnosis
  Source: Pathology report dated 2024-02-10
  Finding: "Invasive ductal carcinoma, ER+/PR+, HER2-"
  Result: ✅ MET

Criterion I-3: ECOG 0-1
  Source: ECOG assessment form, screening visit
  Value: ECOG = 1
  Result: ✅ MET
```

### CYCLE 3 — Exclusion Criteria Assessment

For EACH exclusion criterion, verify ABSENCE of disqualifying factor:

```
Criterion E-1: Prior treatment with <therapy>
  Source: Prior anti-cancer therapy form, Medical history
  Finding: No prior <therapy> documented
  Result: ✅ NOT EXCLUDED

Criterion E-2: Active autoimmune disease
  Source: Medical history, Concomitant medications
  Finding: History of rheumatoid arthritis, on methotrexate (immunosuppressant)
  Result: ❌ EXCLUDED - Active autoimmune disease on immunosuppression

Criterion E-3: Known hypersensitivity
  Source: Allergy screen, Medical history
  Finding: No known drug allergies documented
  Result: ✅ NOT EXCLUDED
```

**If ANY exclusion criterion is met: STOP. Subject is not eligible.** Do not continue assessment. Document the disqualifying criterion.

### CYCLE 4 — Borderline and Ambiguous Criteria Review

For criteria with ambiguous or borderline findings:

```
Borderline Criteria Review
==========================
Criterion: <criterion number and description>
Finding: <documented value or observation>
Protocol Requirement: <exact protocol wording>
Ambiguity: <describe the ambiguity>
Options:
  A) Interpret as met (rationale: ...)
  B) Interpret as not met (rationale: ...)
Recommendation: <A or B with justification>
Action Required: ⚠️ Medical monitor review needed
```

**Rules for borderline cases:**
- Lab values within 5% of threshold: flag for medical monitor review
- Missing documentation: criterion NOT met (do not proceed)
- Conflicting data sources: use most recent; flag discrepancy
- Vague protocol language: conservative interpretation favors exclusion

### Verify Assessment

Quality checks:
- [ ] ALL inclusion criteria assessed (no skipping)
- [ ] ALL exclusion criteria assessed (no skipping)
- [ ] Each assessment has source data reference
- [ ] Calculations verified (age, lab ranges, time windows)
- [ ] No assumptions beyond documented data
- [ ] Borderline cases flagged for human review

If any check fails: **Return to CYCLE 2.** Reassess the problematic criteria.

### CYCLE 5 — Generate Eligibility Report

```
ENROLLMENT ELIGIBILITY REPORT
=============================
Subject ID: <ID>
Screening Date: <date>
Assessment Date: <date>
Protocol: <protocol number and version>

INCLUSION CRITERIA:
I-1: ✅ MET - [source reference]
I-2: ✅ MET - [source reference]
I-3: ❌ NOT MET - [reason and source reference]
...

EXCLUSION CRITERIA:
E-1: ✅ NOT EXCLUDED - [source reference]
E-2: ❌ EXCLUDED - Active autoimmune disease requiring immunosuppression
     Source: Medical history form, Concomitant medications (methotrexate)
...

OVERALL ELIGIBILITY: ❌ NOT ELIGIBLE
Disqualifying Criteria: I-3, E-2

RECOMMENDATION: Do not randomize. Document screening failure.

Assessed By: <skill name + version>
Reviewed By: [human reviewer signature required]
```

Save to: `output/<study_id>/eligibility/<SubjectID>_eligibility.md`

### Repeat

Return to CYCLE 1 when:
- New subject screening data arrives
- Protocol amendment changes I/E criteria
- Additional source documents become available
- Medical monitor requests re-assessment

Exit the loop when:
- [ ] All criteria conclusively assessed
- [ ] Borderline cases resolved by medical monitor
- [ ] Final eligibility determination documented
- [ ] Human reviewer has signed off

## Common Rationalizations

| Excuse | Reality |
|--------|---------|
| "This criterion is probably met, I just can't find the document" | "Probably" is not good enough. No documentation = not met. |
| "The lab value is close to the threshold, it should be fine" | Close does not count. The protocol defines exact thresholds. |
| "The investigator says the patient is eligible" | Investigator opinion doesn't override objective protocol criteria. |
| "This exclusion criterion is outdated, the amendment changed it" | Use the protocol version active at screening date. Verify amendment date. |
| "I'll assume no prior treatment since it's not mentioned" | Absence of evidence is not evidence of absence. Need explicit documentation. |
| "The patient clearly benefits from this trial" | Clinical benefit is irrelevant to eligibility. Follow the protocol. |

## Completion Checklist

- [ ] All inclusion criteria individually assessed and documented
- [ ] All exclusion criteria individually assessed and documented
- [ ] Source data reference provided for every criterion
- [ ] Calculations (age, lab values, time windows) verified
- [ ] Borderline cases identified and flagged
- [ ] Protocol version used matches screening date
- [ ] No criteria skipped due to missing data
- [ ] Overall eligibility determination clearly stated
- [ ] Disqualifying criteria explicitly identified (if ineligible)
- [ ] Human reviewer has validated the assessment
- [ ] Report filed in subject screening record
