---
name: protocol-writer
description: Write clinical trial protocols following ICH E6(R3), ICH E8, and regulatory guidelines. Use when the user requests "write clinical protocol", "draft study protocol", "create trial protocol", "generate protocol document", or "write protocol amendment". Best used after study design decisions are finalized and before site initiation. This skill follows a multi-phase process with checkpoints at each critical milestone.
type: workflow
best_for:
  - Writing new clinical trial protocols from study design specifications
  - Drafting protocol amendments for ongoing trials
  - Adapting global protocols for regional requirements
  - Creating investigator brochure-consistent protocols
  - Protocol synopsis to full protocol expansion
allowed-tools:
  - rag-search
  - Read
  - Write
  - RunCommand
  - SearchCodebase
  - CheckCommandStatus
estimated_time: 2-4 hours for first draft
---

# Clinical Trial Protocol Writer

## Key Concepts

**Protocol is the master document** — it governs every aspect of trial conduct. Every section must be internally consistent, operationally feasible, and compliant with ICH E6(R3) and applicable regulations.

### Anti-Patterns to Avoid
- **Inconsistency**: Different sections describe different procedures or criteria
- **Operational infeasibility**: Requirements that sites cannot practically execute
- **Regulatory gaps**: Missing elements required by ICH, FDA, EMA, or local regulations
- **Over-specification**: Requiring unnecessary procedures that burden sites
- **Under-specification**: Vague criteria that allow unacceptable variability

## Phase 1: Study Design Framework

## Tools Used

| Tool | Function | Purpose |
|------|----------|---------|
| `rag-search` | `rag_search(query, notebook_id)` | Search for regulatory guidance documents, templates, and reference materials |

### Activities
1. Review study design inputs:
   - Therapeutic area and indication
   - Study phase (I/II/III/IV)
   - Study design type (parallel, crossover, factorial, adaptive)
   - Primary and secondary objectives
   - Target population
   - Treatment arms and dosing regimen

2. Define protocol structure per ICH E6 requirements:
   - Protocol title page (EudraCT number, protocol number, version, date)
   - Synopsis (structured summary)
   - Table of contents
   - Body sections (detailed below)

3. Create protocol skeleton with all required sections:
```
1. Title Page
2. Protocol Synopsis
3. Table of Contents
4. Introduction (background, rationale)
5. Study Objectives and Endpoints
6. Study Design
7. Selection and Withdrawal of Subjects
8. Treatment of Subjects
9. Assessment of Efficacy
10. Assessment of Safety
11. Statistics
12. Direct Access to Source Data/Documents
13. Quality Control and Quality Assurance
14. Ethics
15. Data Handling and Recordkeeping
16. Financial and Insurance Aspects
17. Publication Policy
18. Supplements
19. References
20. Protocol Amendment History
```

### Outputs
- Protocol outline with section headers and placeholder content
- Synopsis draft (structured format)
- List of missing inputs requiring sponsor clarification

### Decision Point 1: Study Design Confirmation
- Sponsor has confirmed study design? YES → Phase 2 | NO → +1-2 days for clarification
- All objectives and endpoints defined? YES → Phase 2 | NO → +1 day for alignment
- Target population clearly specified? YES → Phase 2 | NO → +1 day for definition

## Phase 2: Clinical Content Development

### Activities
Write the core scientific sections:

**Section 4: Introduction**
- Disease background and epidemiology
- Current treatment landscape and unmet need
- Investigational product mechanism of action
- Rationale for dose selection
- Benefit-risk assessment

**Section 5: Objectives and Endpoints**
```
Primary Objective: [clear, measurable statement]
  Primary Endpoint: [specific measurement, timepoint, analysis method]

Secondary Objectives: [list]
  Secondary Endpoints: [aligned with objectives]

Exploratory Objectives: [list]
  Exploratory Endpoints: [aligned with objectives]
```

**Section 6: Study Design**
- Detailed study design description
- Study phases/periods with schematic diagram
- Randomization scheme and stratification factors
- Blinding/masking procedures
- Control group justification

**Section 7: Selection and Withdrawal**
- Inclusion criteria (numbered, measurable, unambiguous)
- Exclusion criteria (numbered, measurable, unambiguous)
- Withdrawal criteria (subject-initiated and investigator-initiated)
- Replacement rules (if applicable)

### Outputs
- Draft sections 4-7
- Updated synopsis
- Open questions log

### Decision Point 2: Scientific Content Review
- Medical reviewer has approved objectives/endpoints? YES → Phase 3 | NO → +2-3 days for revision
- I/E criteria are measurable and unambiguous? YES → Phase 3 | NO → +1-2 days for refinement
- Study design is operationally feasible? YES → Phase 3 | NO → +2-3 days for redesign consultation

## Phase 3: Operational Procedures

### Activities
Write the operational sections:

**Section 8: Treatment of Subjects**
- Treatment assignment procedures
- Dosing regimen (dose, route, frequency, duration)
- Dose modification rules (criteria, procedures)
- Treatment interruption and discontinuation rules
- Concomitant therapy rules (permitted, prohibited, restricted)
- Treatment compliance assessment
- Investigational product accountability

**Section 9: Assessment of Efficacy**
- Efficacy assessment schedule (visit-by-visit)
- Assessment methods and instruments
- Timing of assessments relative to dosing
- Central laboratory/reading procedures (if applicable)
- Response criteria (RECIST, etc.)

**Section 10: Assessment of Safety**
- Safety assessment schedule
- AE/SAE definitions and reporting procedures
- Laboratory safety monitoring
- Stopping rules and DSMB procedures
- Pregnancy reporting
- Follow-up requirements for safety

### Outputs
- Draft sections 8-10
- Schedule of assessments table
- AE/SAE reporting flowchart

### Decision Point 3: Operational Feasibility Review
- Site operations team has reviewed schedule of assessments? YES → Phase 4 | NO → +2-3 days for review
- Dose modification rules are clinically actionable? YES → Phase 4 | NO → +1-2 days for clinical input
- AE reporting procedures meet regulatory requirements? YES → Phase 4 | NO → +1 day for regulatory review

## Phase 4: Statistical and Regulatory Sections

### Activities
Write the technical sections:

**Section 11: Statistics**
- Statistical hypotheses
- Sample size calculation (assumptions, formula, software)
- Randomization details (block size, stratification)
- Analysis populations (ITT, PP, Safety, etc.)
- Statistical analysis plan overview:
  - Primary endpoint analysis method
  - Secondary endpoint analysis methods
  - Subgroup analyses
  - Interim analysis (if applicable)
  - Missing data handling
- Data monitoring committee charter reference

**Sections 12-17: Administrative**
- Quality control and assurance procedures
- Ethics committee and regulatory approval requirements
- Informed consent procedures
- Data handling and confidentiality
- Source data definition
- Publication policy

**Section 18: Supplements**
- Schedule of assessments (complete table)
- Performance status scales (ECOG, Karnofsky)
- Response criteria definitions
- Laboratory normal ranges
- Concomitant medication coding dictionaries
- AE grading scales (CTCAE)

### Outputs
- Draft sections 11-18
- Complete schedule of assessments table
- Statistical analysis plan summary

### Decision Point 4: Statistical Review
- Statistician has reviewed sample size and analysis methods? YES → Phase 5 | NO → +2-3 days for statistical review
- Analysis populations are clearly defined? YES → Phase 5 | NO → +1 day for clarification
- Missing data handling is appropriate? YES → Phase 5 | NO → +1-2 days for statistical consultation

## Phase 5: Quality Review and Finalization

### Activities
1. Internal consistency review:
   - Cross-reference all section numbers and cross-references
   - Verify I/E criteria match throughout
   - Confirm assessment schedule matches procedures described
   - Check that objectives match endpoints match analysis methods
   - Verify statistical methods match endpoints

2. Regulatory compliance review:
   - All ICH E6 required elements present
   - Regional requirements addressed (FDA 21 CFR, EU CTR, etc.)
   - Ethics requirements satisfied
   - Informed consent template consistent

3. Readability and operational review:
   - Language is clear and unambiguous
   - Procedures are operationally feasible
   - Site burden is reasonable
   - Formatting is consistent

4. Finalize document:
   - Version number and date
   - Approval signatures
   - Protocol amendment history (if amendment)
   - Document control page

### Outputs
- Final protocol draft
- Protocol synopsis (final)
- Quality review checklist
- Approval routing document

### Decision Point 5: Final Approval
- All reviewers have signed off? YES → Complete | NO → +3-5 days for review cycle
- Regulatory submission version approved? YES → Complete | NO → +1-2 weeks for regulatory review
- Sites can operationalize this protocol? YES → Complete | NO → +1-2 weeks for feasibility assessment

## Common Pitfalls

| Pitfall | Prevention |
|---------|-----------|
| Inconsistent I/E criteria between synopsis and body | Use single source of truth; auto-generate synopsis from body |
| Assessment schedule doesn't match procedures | Build schedule table first, then write procedures to match |
| Statistical methods don't match endpoints | Align objectives → endpoints → analysis methods in single table |
| Dose modification rules too vague | Provide specific criteria with measurable thresholds |
| Overly complex design | Simplify where possible; justify complexity |
| Missing regional requirements | Use regulatory checklist per target region |
| Protocol amendment creates inconsistencies | Track all changes against previous version; update cross-references |

## References

- ICH E6(R3) Good Clinical Practice
- ICH E8(R1) General Considerations for Clinical Trials
- ICH E9 Statistical Principles for Clinical Trials
- FDA 21 CFR 312.23 IND Content and Format
- EU Clinical Trials Regulation 536/2014
- SPIRIT 2013 Statement for protocol items
