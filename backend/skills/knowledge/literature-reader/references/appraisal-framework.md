# Literature Critical Appraisal Framework

## Overview

This reference provides a framework for critically appraising published clinical trial literature. The framework helps identify strengths, weaknesses, and limitations of published studies to inform clinical and regulatory decision-making.

## Appraisal Dimensions

### 1. Study Design Assessment

| Criterion | Good | Questionable | Poor |
|-----------|------|-------------|------|
| Study design | RCT, double-blind | Open-label RCT | Observational, retrospective |
| Control group | Active control or placebo | Historical control | No control |
| Randomization | Clearly described, adequate method | Method not described | Not randomized |
| Blinding | Double-blind, maintained | Single-blind | Open-label |
| Allocation concealment | Central, computer-generated | Not described | Not concealed |

### 2. Population Assessment

| Criterion | Good | Questionable | Poor |
|-----------|------|-------------|------|
| Inclusion/exclusion | Clear, appropriate, pre-specified | Somewhat vague | Unclear or too restrictive |
| Recruitment | Representative, multi-center | Single center, selected population | Convenience sample |
| Sample size | Pre-specified, justified calculation | Not justified | Underpowered |
| Attrition | < 5% dropout | 5-20% dropout | > 20% dropout |
| ITT analysis | Yes, with appropriate imputation | Not clearly ITT | Per-protocol only |

### 3. Endpoint Assessment

| Criterion | Good | Questionable | Poor |
|-----------|------|-------------|------|
| Primary endpoint | Clinically relevant, pre-specified, validated | Clinically relevant but not validated | Surrogate, not clinically meaningful |
| Secondary endpoints | Pre-specified, limited number | Some post-hoc | Numerous post-hoc endpoints |
| Measurement method | Validated instrument, blinded assessment | Non-validated but reasonable | Subjective, unblinded |
| Multiplicity | Controlled | Partially controlled | Not controlled |
| Statistical analysis | Pre-specified in protocol/SAP | Post-hoc analysis without acknowledgment | Data dredging |

### 4. Results Assessment

| Criterion | Good | Questionable | Poor |
|-----------|------|-------------|------|
| Effect size | Clinically meaningful | Statistically significant but small | Not clinically meaningful |
| Confidence intervals | Narrow, precise | Wide but not crossing null | Very wide, crosses null |
| P-values | Two-sided, appropriate | One-sided without justification | P-hacking or selective reporting |
| Consistency | Primary and secondary consistent | Mixed results | Contradictory |
| Subgroup analysis | Pre-specified, interaction test | Post-hoc subgroup claims | Subgroup mining |

### 5. Safety Assessment

| Criterion | Good | Questionable | Poor |
|-----------|------|-------------|------|
| AE collection | Systematic, pre-specified methods | Passive collection | Spontaneous reporting only |
| AE reporting | Complete, by SOC and PT | Selective reporting | Minimal reporting |
| Follow-up duration | Appropriate for expected AEs | Moderate | Insufficient for delayed AEs |
| Serious AEs | Complete narratives, independent review | Summaries only | Not reported |
| Laboratory safety | Pre-specified monitoring, Hy's Law | Basic labs only | No lab monitoring |

### 6. Conflict of Interest Assessment

| Factor | Risk Level |
|--------|-----------|
| Funding source | Industry-sponsored (higher scrutiny) |
| Author affiliations | All authors employed by sponsor |
| Financial disclosures | Significant financial interests |
| Data access | Sponsor-controlled data access |
| Publication rights | Author restrictions on publication |
| Statistical analysis | Sponsor-conducted without independent review |

## Appraisal Output Format

```
Study: [title, authors, journal, year]
NCT ID: [if available]

Design Quality: [High/Moderate/Low]
Population Quality: [High/Moderate/Low]
Endpoint Quality: [High/Moderate/Low]
Results Quality: [High/Moderate/Low]
Safety Quality: [High/Moderate/Low]

Overall Assessment: [Strong/Moderate/Weak evidence]

Key Strengths:
1. ...
2. ...

Key Limitations:
1. ...
2. ...

Clinical Relevance: [High/Moderate/Low]

Notes: [additional observations]
```

## Common Red Flags

| Red Flag | Implication |
|----------|------------|
| Protocol not published or not registered | Potential selective reporting |
| Primary endpoint changed after study began | Potential outcome switching |
| Subgroup analysis presented as primary finding | Over-interpretation |
| Only p-values reported, no confidence intervals | Incomplete results |
| Post-hoc analyses presented without acknowledgment | Hypothesis-generating, not confirmatory |
| Funding source not disclosed | Potential bias |
| Author list includes ghostwriters | Credibility concern |
| Data not available for independent verification | Reproducibility concern |

## References

- CONSORT 2010: Reporting of Randomized Trials
- STROBE: Reporting of Observational Studies
- Cochrane Risk of Bias Tool (RoB 2)
- GRADE: Grading of Recommendations Assessment
- ICH E9: Statistical Principles for Clinical Trials
