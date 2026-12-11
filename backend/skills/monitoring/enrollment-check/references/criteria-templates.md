# Inclusion/Exclusion Criteria Templates

## Overview

This reference provides standard templates and guidance for designing, extracting, and evaluating inclusion/exclusion (I/E) criteria for clinical trials.

## I/E Criteria Structure

Each criterion must have:
1. **Criterion ID:** Numbered identifier (e.g., I-1, E-3)
2. **Description:** Clear, measurable statement
3. **Data Source:** Where the criterion is verified (EDC form, lab result, etc.)
4. **Verification Method:** How compliance is determined
5. **Acceptable Range/Threshold:** Numeric bounds if applicable
6. **Timing Requirement:** When the criterion must be met (e.g., within 28 days of screening)

## Common Inclusion Criteria Templates

### Demographics

| ID | Criterion | Data Source | Verification |
|----|-----------|-------------|--------------|
| I-1 | Age ≥ 18 years at screening | Demographics form, DOB | Screening date - DOB ≥ 18 years |
| I-2 | Written informed consent | ICF form, signature date | Signature date ≤ screening date |
| I-3 | ECOG performance status 0-1 | ECOG assessment form | Documented ECOG score 0 or 1 |
| I-4 | Life expectancy ≥ 3 months | Investigator assessment | Documented on eligibility form |

### Disease Confirmation

| ID | Criterion | Data Source | Verification |
|----|-----------|-------------|--------------|
| I-5 | Histologically/cytologically confirmed diagnosis | Pathology report | Pathology report with diagnosis date |
| I-6 | Measurable disease per RECIST v1.1 | Imaging report | Lesion measurement ≥ 10mm (CT/MRI) |
| I-7 | Disease stage [specify] per [classification system] | Staging assessment | Documented stage on staging form |

### Laboratory Requirements

| ID | Criterion | Lab Test | Acceptable Range |
|----|-----------|----------|-----------------|
| I-8 | Adequate bone marrow function | ANC | ≥ 1,500/mm3 |
| I-9 | Adequate bone marrow function | Platelets | ≥ 100,000/mm3 |
| I-10 | Adequate bone marrow function | Hemoglobin | ≥ 9.0 g/dL |
| I-11 | Adequate hepatic function | Total bilirubin | ≤ 1.5x ULN |
| I-12 | Adequate hepatic function | AST/ALT | ≤ 2.5x ULN (≤ 5x ULN if liver mets) |
| I-13 | Adequate renal function | Creatinine clearance | ≥ 50 mL/min (Cockcroft-Gault) |

## Common Exclusion Criteria Templates

### Prior/Anti-Cancer Therapy

| ID | Criterion | Data Source | Verification |
|----|-----------|-------------|--------------|
| E-1 | Prior treatment with [specific therapy] | Prior therapy form | No documentation of specified therapy |
| E-2 | Chemotherapy within 4 weeks of screening | Prior therapy form | Last dose date ≥ 28 days before screening |
| E-3 | Radiation therapy within 2 weeks of screening | Prior therapy form | Last fraction date ≥ 14 days before screening |
| E-4 | Major surgery within 4 weeks of screening | Medical history | Surgery date ≥ 28 days before screening |

### Medical History

| ID | Criterion | Data Source | Verification |
|----|-----------|-------------|--------------|
| E-5 | Active autoimmune disease requiring immunosuppression | Medical history, concomitant medications | No immunosuppressive drugs documented |
| E-6 | History of organ transplant | Medical history | No transplant documented |
| E-7 | Uncontrolled hypertension | Medical history, vitals | BP ≤ 150/100 mmHg at screening |
| E-8 | Active infection requiring systemic treatment | Medical history | No active infection documented |
| E-9 | Known HIV, HBV, or HCV infection | Screening labs | Negative serology at screening |

### Reproductive Status

| ID | Criterion | Data Source | Verification |
|----|-----------|-------------|--------------|
| E-10 | Pregnancy or breastfeeding | Pregnancy test, medical history | Negative urine/serum hCG at screening |
| E-11 | Unwilling to use effective contraception | Contraception form | Contraception method documented |

## Evaluation Rules

### Borderline Cases

| Scenario | Rule |
|----------|------|
| Lab value within 5% of threshold | Flag for medical monitor review |
| Missing documentation | Criterion NOT met (do not proceed) |
| Conflicting data sources | Use most recent; flag discrepancy |
| Vague protocol language | Conservative interpretation favors exclusion |
| Protocol amendment pending | Use protocol version active at screening date |

### Timing Windows

| Criterion Type | Standard Window | Notes |
|----------------|-----------------|-------|
| Screening labs | Within 28 days before Day 1 | May be shortened per protocol |
| Imaging for response | Within 14 days of scheduled visit | Depends on visit frequency |
| Prior therapy washout | Varies by agent half-life | Typically 4-5 half-lives |
| Informed consent | Before any screening procedure | Absolute requirement |

## Assessment Output Format

```
Criterion I-N: [description]
  Source: [form/field name]
  Value: [documented value]
  Calculation: [if applicable]
  Result: MET / NOT MET
  Notes: [any relevant context]
```

## References

- ICH E6(R3): Good Clinical Practice
- ICH E8(R1): General Considerations for Clinical Trials
- SPIRIT 2013: Standard Protocol Items for Interventional Trials
