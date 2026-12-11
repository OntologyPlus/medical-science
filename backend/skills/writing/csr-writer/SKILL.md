---
name: csr-writer
description: Write Clinical Study Reports (CSR) following ICH E3 guidelines. Use when the user requests "write clinical study report", "draft CSR", "generate ICH E3 report", "create study report", or "write efficacy and safety narrative". Best used after database lock and TFL generation, before regulatory submission. This skill follows a multi-phase process with checkpoints at each critical milestone.
type: workflow
best_for:
  - Writing complete ICH E3-compliant CSRs
  - Drafting CSR sections for Phase I-IV trials
  - Integrating TFL outputs into narrative CSR format
  - Preparing regulatory submission-ready CSRs
  - CSR amendment writing for post-lock data updates
allowed-tools:
  - tfl-parser
  - rag-search
  - Read
  - Write
  - RunCommand
  - SearchCodebase
  - CheckCommandStatus
estimated_time: 4-8 hours for first draft
---

# Clinical Study Report Writer

## Key Concepts

**CSR is the definitive record of a clinical trial.** It must tell a complete, accurate, and compelling story of what happened in the trial, supported by data in the TFLs. Every claim in the narrative must be backed by a specific table, figure, or listing.

### Anti-Patterns to Avoid
- **Data without narrative**: Dumping TFL data without interpretation
- **Narrative without data**: Making claims not supported by TFL outputs
- **Cherry-picking**: Highlighting positive findings while burying negative ones
- **Over-interpretation**: Drawing conclusions beyond what the data supports
- **Regulatory incompleteness**: Missing sections required by ICH E3

## Tools Used

| Tool | Function | Purpose |
|------|----------|---------|
| `tfl-parser` | `parse_tfl(tfl_files)` | Parse TFL Excel files to obtain structured table/figure/listing data |
| `rag-search` | `rag_search(query, notebook_id)` | Search for ICH E3 guidelines, CSR templates, and reference documents |

## Phase 1: CSR Foundation and Data Integration

### Activities
1. Gather inputs:
   - Final protocol (with all amendments)
   - Statistical analysis plan (SAP)
   - TFL outputs (parsed from tfl-parser tool):
     ```bash
     python tools/tfl-parser/tfl_parser_adapter.py <tfl_file1> <tfl_file2> --output-dir output/<study_id>/ --study-id <study_id>
     ```
   - Randomization list
   - Investigator brochure (current version)
   - Patient narratives (if required)

2. Create CSR structure per ICH E3:
```
1. Synopsis
2. Table of Contents
3. List of Abbreviations and Definitions
4. Ethics
5. Investigator and Administrative Structure
6. Introduction
7. Study Objectives
8. Investigational Plan
9. Study Patients
10. Efficacy Evaluation
11. Safety Evaluation
12. Discussion and Overall Conclusions
13. Conclusions
14. Tables, Figures, and Listings (References)
15. Reference Literature
16. Appendices
```

3. Map TFLs to CSR sections:
```
CSR Section 9 → Table 14.1 (Disposition)
               Table 14.2.1.1 (Demographics)
CSR Section 10 → Table 14.2.2.1 (Primary Efficacy)
                Table 14.2.2.2 (Secondary Efficacy)
                Figure 14.2.2.1 (KM Curve)
CSR Section 11 → Table 14.3.1.1 (AE Summary)
                Table 14.3.2.1 (Lab Abnormalities)
                Listing 16.2.7.1 (Deaths)
```

### Outputs
- CSR outline with TFL mapping
- Data availability assessment
- Missing data/TFL gap report

### Decision Point 1: Data Readiness
- All required TFLs available? YES → Phase 2 | NO → +1-2 weeks for TFL completion
- Database lock confirmed? YES → Phase 2 | NO → STOP (cannot write CSR on unlocked data)
- SAP finalized and followed? YES → Phase 2 | NO → +3-5 days for SAP alignment

## Phase 2: Study Conduct and Patient Disposition

### Activities
Write Sections 4-9:

**Section 4: Ethics**
- IRB/IEC approvals (names, dates, reference numbers)
- Informed consent process
- GCP compliance statement
- Regulatory authority approvals

**Section 5: Investigator Structure**
- Investigator list (names, institutions, locations)
- Study period (first subject in to last subject out)
- Study centers and countries

**Section 6: Introduction**
- Background and rationale (reference protocol)
- Investigational product description
- Preclinical/clinical context (reference IB)

**Section 7: Study Objectives**
- Primary, secondary, exploratory objectives (copy from protocol)
- Any objective changes from original protocol (with rationale)

**Section 8: Investigational Plan**
- Study design summary
- Subject selection (I/E criteria)
- Treatment plan
- Efficacy and safety assessments
- Statistical methods (reference SAP)
- Protocol amendments (summary of changes and rationale)

**Section 9: Study Patients**
- Disposition of subjects (enrolled, randomized, treated, completed, discontinued)
- Reasons for discontinuation/withdrawal
- Demographics and baseline characteristics
- Protocol deviations summary
- Analysis populations defined and justified

Each paragraph must reference specific TFLs:
```
A total of 245 subjects were randomized (Table 14.1). Of these, 122 received 
treatment A and 123 received treatment B. Overall, 89.4% of subjects completed 
the study, with similar completion rates between treatment arms (91.0% vs. 87.8%, 
Table 14.1). The most common reason for discontinuation was adverse events 
(n=12, 4.9%; Table 14.1).

Demographics were well balanced between treatment arms (Table 14.2.1.1). The 
mean age was 58.3 years (SD 10.2), 54.7% were female, and 72.2% were White.
```

### Outputs
- Draft sections 4-9
- Updated TFL cross-reference index
- Open questions for medical review

### Decision Point 2: Conduct Section Review
- Disposition narrative matches TFL data exactly? YES → Phase 3 | NO → +1-2 days for reconciliation
- Protocol deviations appropriately described? YES → Phase 3 | NO → +1-2 days for review
- Baseline comparability addressed? YES → Phase 3 | NO → +1 day for statistical input

## Phase 3: Efficacy and Safety Results

### Activities
Write Sections 10-11:

**Section 10: Efficacy Evaluation**
- Primary endpoint results:
  - Point estimates, CIs, p-values
  - Clinical interpretation (without overstatement)
  - Subgroup analyses (pre-specified only)
  - Sensitivity analyses
  
- Secondary endpoint results:
  - All pre-specified endpoints reported
  - Multiplicity adjustment acknowledged
  - Statistical and clinical significance discussed

- Exploratory analyses:
  - Clearly labeled as exploratory
  - Hypothesis-generating, not confirmatory

**Section 11: Safety Evaluation**
- Safety population definition
- Treatment exposure summary
- Adverse events:
  - Overall AE and SAE rates
  - Most common AEs (by SOC and PT)
  - Grade 3/4 AEs
  - SAE narratives (or reference to appendix)
  - Deaths (detailed narratives)
  - AESI analysis
  
- Laboratory safety:
  - Clinically significant abnormalities
  - Hy's Law cases (if any)
  - Shift tables summary
  
- Vital signs, ECG, physical findings (as applicable)
- Reference safety monitor outputs for comprehensive safety analysis

Writing principles:
- Report ALL results, positive and negative
- Use neutral, factual language
- Support every numerical claim with TFL reference
- Do not perform new analyses (use only SAP-specified analyses)
- Distinguish between statistical and clinical significance

### Outputs
- Draft sections 10-11
- TFL cross-reference verification
- Safety-efficacy balance assessment

### Decision Point 3: Results Review
- All pre-specified endpoints reported? YES → Phase 4 | NO → +1-2 days for gap identification
- Safety results complete and accurate? YES → Phase 4 | NO → +2-3 days for safety review
- No post-hoc analyses presented as confirmatory? YES → Phase 4 | NO → +1-2 days for correction

## Phase 4: Conclusions and Regulatory Sections

### Activities
Write Sections 12-16:

**Section 12: Discussion and Overall Conclusions**
- Summary of key efficacy findings
- Summary of key safety findings
- Benefit-risk assessment
- Limitations of the study
- Consistency with existing literature
- Implications for clinical practice

**Section 13: Conclusions**
- Brief, factual conclusions aligned with objectives
- No claims beyond what the data supports

**Section 14-16: Supporting Materials**
- TFL reference list
- Literature references
- Appendices:
  - Study centers list
  - Protocol amendments
  - Sample CRF
  - Patient narratives
  - Randomization code break documentation

### Outputs
- Draft sections 12-16
- Complete CSR draft
- Cross-reference verification report

### Decision Point 4: Discussion Review
- Benefit-risk assessment is balanced? YES → Phase 5 | NO → +2-3 days for medical review
- Limitations honestly addressed? YES → Phase 5 | NO → +1-2 days for revision
- Conclusions are data-supported? YES → Phase 5 | NO → +1-2 days for correction

## Phase 5: Quality Review and Finalization

### Activities
1. Cross-reference audit:
   - Every numerical claim verified against source TFL
   - All table/figure/listing references correct
   - No data discrepancies between sections

2. ICH E3 compliance check:
   - All required sections present
   - Required elements within each section complete
   - Appendices meet requirements

3. Consistency review:
   - Terminology consistent throughout
   - Numbers consistent across sections
   - No contradictions between sections

4. Final formatting:
   - Document structure per sponsor template
   - Numbering, headers, footers correct
   - Hyperlinks and bookmarks functional
   - Version control and approval signatures

### Outputs
- Final CSR document
- Quality review checklist (all items checked)
- TFL cross-reference audit report
- Approval routing document

### Decision Point 5: Final Approval
- All reviewers have signed off? YES → Complete | NO → +5-10 days for review cycle
- Regulatory submission version approved? YES → Complete | NO → +2-4 weeks for regulatory review
- CSR ready for submission? YES → Complete | NO → +1-2 weeks for final edits

## Common Pitfalls

| Pitfall | Prevention |
|---------|-----------|
| Data discrepancy between sections | Single source of truth (TFLs); audit all cross-references |
| Over-interpretation of results | Stick to facts; label interpretation as such |
| Missing pre-specified endpoints | Use SAP endpoint list as checklist |
| Post-hoc analyses without labeling | Flag any non-SAP analysis as exploratory/post-hoc |
| Inadequate safety reporting | Use safety monitor skill outputs as input |
| Protocol amendments not documented | Maintain amendment log with rationale for each change |
| Patient narratives incomplete | Cross-reference with patient profiles from patient-profile skill |

## References

- ICH E3: Structure and Content of Clinical Study Reports
- ICH E6(R3): Good Clinical Practice
- ICH E9: Statistical Principles for Clinical Trials
- EMA Guideline on CSR Format
- FDA Guidance for Industry: E3 Compliance
