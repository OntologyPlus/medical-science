---
name: safety-monitor
description: Monitor clinical trial safety signals through iterative analysis and escalation cycles. Use when the user requests "monitor safety data", "check adverse events", "detect safety signals", "analyze SAEs", "track lab abnormalities", or "generate safety report". Best used after EDC data parsing, running continuously throughout trial conduct. This skill runs repeated monitoring cycles until trial completion or safety database lock.
type: workflow
best_for:
  - Continuous adverse event (AE) monitoring
  - Serious adverse event (SAE) tracking and reporting
  - Laboratory safety signal detection
  - Deaths and AESI (Adverse Events of Special Interest) monitoring
  - Data Safety Monitoring Board (DSMB) preparation
allowed-tools:
  - edc-parser
  - Read
  - Write
  - RunCommand
  - SearchCodebase
  - CheckCommandStatus
estimated_time: 15-45 minutes per monitoring cycle
---

# Safety Monitor

## The Iron Law

**Patient safety overrides all other considerations.** Never delay safety signal escalation. Every death, SAE, or AESI must be reviewed within 24 hours of data availability. Do not aggregate, minimize, or contextualize away safety signals — present them clearly and let the medical team decide.

## Prerequisites

- Parsed EDC safety data (AE, lab, vital signs, ECG from edc-parser)
- Protocol safety definitions (SAE criteria, AESI list, lab abnormality thresholds)
- Reference lab ranges by test and demographics
- Current investigator brochure for expected adverse reactions
- DSMB charter (if applicable)

## Tools Used

| Tool | Function | Purpose |
|------|----------|---------|
| `edc-parser` | `parse_edc(file_path)` | Parse EDC data to obtain adverse_events.csv and lab_results.csv |

## The Loop

### CYCLE 1 — Safety Data Ingestion and Validation

Load safety datasets using the `edc-parser` tool:
```bash
# Run edc-parser to parse EDC export file
python tools/edc-parser/edc_parser_adapter.py <path_to_edc_file> --output-dir output/<study_id>/
```

The tool will produce `adverse_events.csv` and `lab_results.csv` in the output directory. Load these files for analysis.

Validate completeness:
- [ ] All subjects have AE records (including "no AEs reported")
- [ ] SAE flag consistent across AE and SAE-specific forms
- [ ] Lab results include all scheduled timepoints
- [ ] Death records match between AE, vital status, and EDC death form
- [ ] AESI identification matches protocol definition

**CRITICAL**: If death or SAE found without corresponding narrative: **Escalate immediately.** Do not wait for next cycle.

### CYCLE 2 — Adverse Event Analysis

Calculate AE summary statistics by treatment arm using the `adverse_events.csv` file produced by `edc-parser`. Organize by:
- System Organ Class (SOC) → Preferred Term (PT) (MedDRA coding)
- Severity grade (CTCAE v5.0 or protocol-specific)
- Relationship to study drug (unrelated/possibly/probably/definitely)
- Outcome (resolved/resolving/not resolved/fatal)
- Action taken with study drug (none/dose reduced/interrupted/discontinued)

Flag thresholds:
- Any SOC where treatment arm AE rate > control arm by >10%
- Any PT with ≥3 cases in treatment arm and 0 in control
- Grade 3+ AEs occurring in >5% of treatment arm

### CYCLE 3 — SAE and Death Review

**For each SAE:**
1. Verify SAE criteria met (death, life-threatening, hospitalization, disability, congenital anomaly, other medically significant)
2. Check narrative completeness (event description, timeline, outcome, causality assessment)
3. Review treatment assignment (blinded or unblinded review per protocol)
4. Assess expectedness against investigator brochure
5. Check reporting timeline compliance (24hr/7day/15day regulatory requirements)

**For each death:**
1. Verify cause of death documented
2. Check if death was due to disease progression vs. treatment-related
3. Review all preceding AEs and lab values
4. Determine if autopsy was performed/available
5. Flag for DSMB review if potentially treatment-related

Output:
```
SAE Summary
===========
Total SAEs: <count>
By Treatment Arm: <breakdown>
Deaths: <count> (Treatment: <n>, Control: <n>)
Fatalities possibly treatment-related: <count> [ESCALATE if > 0]
SAEs leading to discontinuation: <count>
AESI events: <count>
```

### CYCLE 4 — Laboratory Safety Analysis

Identify clinically significant lab abnormalities using the `lab_results.csv` file produced by `edc-parser`. Calculate shift from baseline, flag using CTCAE grading or protocol thresholds, and count subjects with Grade 3+ abnormalities.

Key analyses:
- Hy's Law cases (ALT/AST >3xULN AND bilirubin >2xULN AND ALP <2xULN)
- Shift tables (normal→mild→moderate→severe by visit)
- Treatment-emergent abnormalities (new post-baseline)
- Rebound effects after treatment discontinuation
- Trending values for concerning trajectories

### Verify Safety Status

Cross-check findings:
- [ ] AE counts consistent between summary and line listings
- [ ] All deaths reviewed with causality assessment
- [ ] Hy's Law screen completed (zero cases expected, any case = ESCALATE)
- [ ] Lab abnormality thresholds applied correctly
- [ ] No data gaps (missing visits, unscheduled labs)
- [ ] Blinding maintained in analysis (unless unblinded review specified)

If any check fails: **Return to CYCLE 1.** Do not issue report with inconsistent data.

### CYCLE 5 — Safety Signal Detection

Apply signal detection methods:
1. **Frequentist approach**: Proportional reporting ratios, chi-square tests
2. **Bayesian approach**: Bayesian Confidence Propagation Neural Network (BCPNN) metrics
3. **Trend analysis**: Cumulative incidence curves over time
4. **Clustering**: Group similar events for pattern detection

Flag new signals:
- AEs with disproportionate reporting in treatment arm
- Lab trends suggesting organ toxicity
- Time-to-event patterns (early vs. late onset)
- Dose-response relationships (if multi-dose trial)

### CYCLE 6 — Generate Safety Report

Structure:
1. Safety population definition
2. AE overview table (by SOC, PT, severity, relationship)
3. SAE narrative summary (deaths highlighted)
4. Laboratory safety findings
5. Vital signs and ECG findings
6. Safety signal assessment
7. Updated benefit-risk consideration
8. Recommendations for DSMB/sponsor
9. Action items (IB updates, protocol amendments, regulatory reporting)

Save to: `output/<study_id>/safety_report_<cycle_date>.md`

Flag any findings requiring immediate action with **[ACTION REQUIRED]** prefix.

### Repeat

Return to CYCLE 1 when:
- New safety data available (weekly or event-driven)
- New SAE/death reported
- DSMB requests updated analysis
- Regulatory agency requests safety data
- Protocol amendment changes safety monitoring requirements

Exit the loop when:
- [ ] Database lock for safety analysis achieved
- [ ] Final CSR safety section completed
- [ ] All safety follow-up visits completed
- [ ] Regulatory safety reports submitted

## Common Rationalizations

| Excuse | Reality |
|--------|---------|
| "This SAE is clearly unrelated, I won't escalate" | YOU don't decide. Present the facts; let the medical team assess causality. |
| "The lab abnormality is only Grade 2, probably not important" | Grade 2 can progress. Flag it for trending. Multiple Grade 2s in same organ system may indicate a signal. |
| "I'll wait until the next scheduled cycle to report this" | Deaths and potentially treatment-related SAEs need 24-hour escalation. Do not wait. |
| "The control arm has similar AEs, so it's not drug-related" | Comparative analysis is valid, but each SAE must be individually assessed regardless of control arm rates. |
| "I'll exclude AEs from disease progression" | Disease progression AEs still count if they meet SAE criteria. Apply protocol definitions consistently. |
| "The sample size is too small to detect safety signals" | Safety monitoring is surveillance, not hypothesis testing. Flag anything concerning regardless of statistical significance. |

## Completion Checklist

- [ ] All subjects included in safety population
- [ ] AE summary by SOC/PT/severity/relationship complete
- [ ] All SAEs reviewed with narrative assessment
- [ ] All deaths reviewed with causality determination
- [ ] Hy's Law screen completed
- [ ] Laboratory shift tables generated
- [ ] Safety signals assessed and documented
- [ ] DSMB report ready (if applicable)
- [ ] Regulatory reporting timelines verified
- [ ] Blinding maintained throughout analysis
- [ ] Data cutoff date clearly stated
- [ ] Immediate action items flagged and communicated
- [ ] Human medical reviewer has validated all findings
