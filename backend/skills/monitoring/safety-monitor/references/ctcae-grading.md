# CTCAE v5.0 Grading System for Adverse Events

## Overview

The Common Terminology Criteria for Adverse Events (CTCAE) v5.0 provides a standardized grading system for adverse events in clinical trials. Grades range from 1 (mild) to 5 (death).

## General Grading Scale

| Grade | Severity | Description | Clinical Intervention |
|-------|----------|-------------|----------------------|
| 1 | Mild | Asymptomatic or mild symptoms; clinical or diagnostic observations only | Observation; intervention not indicated |
| 2 | Moderate | Minimal, local or noninvasive intervention indicated; limiting age-appropriate instrumental ADL | Intervention indicated |
| 3 | Severe or medically significant | Severe symptoms; limiting self-care ADL; hospitalization or prolongation of hospitalization indicated; disabling | Hospitalization or prolongation of hospitalization indicated; limiting self-care ADL |
| 4 | Life-threatening | Life-threatening consequences; urgent intervention indicated | Urgent intervention indicated |
| 5 | Death | Death related to AE | - |

## Key Laboratory Test Grading

### Hepatotoxicity

| Test | Grade 1 | Grade 2 | Grade 3 | Grade 4 |
|------|---------|---------|---------|---------|
| ALT increased | >ULN - 3.0xULN | >3.0 - 5.0xULN | >5.0 - 20.0xULN | >20.0xULN |
| AST increased | >ULN - 3.0xULN | >3.0 - 5.0xULN | >5.0 - 20.0xULN | >20.0xULN |
| Alkaline phosphatase increased | >ULN - 2.5xULN | >2.5 - 5.0xULN | >5.0 - 20.0xULN | >20.0xULN |
| Blood bilirubin increased | >ULN - 1.5xULN | >1.5 - 3.0xULN | >3.0 - 10.0xULN | >10.0xULN |

### Hy's Law Criteria

Hy's Law identifies potential severe drug-induced liver injury:
1. ALT or AST > 3x ULN
2. Total bilirubin > 2x ULN
3. ALP < 2x ULN (no other cause of hyperbilirubinemia)

**Any case meeting Hy's Law criteria requires immediate escalation.**

### Hematology

| Test | Grade 1 | Grade 2 | Grade 3 | Grade 4 |
|------|---------|---------|---------|---------|
| Neutrophil count decreased | <LLN - 1500/mm3 | <1500 - 1000/mm3 | <1000 - 500/mm3 | <500/mm3 |
| Platelet count decreased | <LLN - 75,000/mm3 | <75,000 - 50,000/mm3 | <50,000 - 25,000/mm3 | <25,000/mm3 |
| Hemoglobin decreased | <LLN - 10.0 g/dL | <10.0 - 8.0 g/dL | <8.0 g/dL | Life-threatening |

### Renal and Electrolytes

| Test | Grade 1 | Grade 2 | Grade 3 | Grade 4 |
|------|---------|---------|---------|---------|
| Creatinine increased | >ULN - 1.5xULN | >1.5 - 3.0xULN | >3.0xULN or >4x baseline | Dialysis indicated |
| Potassium decreased | <LLN - 3.0 mmol/L | <3.0 - 2.5 mmol/L | <2.5 mmol/L | Life-threatening |
| Sodium decreased | <LLN - 130 mmol/L | <130 - 120 mmol/L | <120 mmol/L | Life-threatening |

## Safety Signal Thresholds

For safety monitoring, flag the following:
- **Any Grade 3+ AE** occurring in >5% of treatment arm
- **Any SOC** where treatment arm AE rate exceeds control by >10%
- **Any PT** with ≥3 cases in treatment arm and 0 in control
- **Hy's Law cases:** Any occurrence triggers immediate escalation
- **Grade 4 events:** All require individual review and escalation

## Reporting Requirements

All AEs must be coded using MedDRA:
- **SOC (System Organ Class):** High-level grouping
- **PT (Preferred Term):** Specific adverse event name
- **Severity grade:** Per CTCAE v5.0
- **Causality:** Unrelated / Possible / Probable / Definitely related
- **Seriousness:** Meets SAE criteria (death, life-threatening, hospitalization, disability, congenital anomaly, medically significant)

## References

- CTCAE v5.0: Common Terminology Criteria for Adverse Events (NCI, 2017)
- MedDRA: Medical Dictionary for Regulatory Activities
- ICH E2A: Clinical Safety Data Management
