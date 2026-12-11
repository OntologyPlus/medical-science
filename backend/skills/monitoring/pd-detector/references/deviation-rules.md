# Protocol Deviation Detection Rules

## Overview

This reference defines the standard rules and categories for detecting protocol deviations in clinical trial conduct data. These rules are applied systematically to identify deviations across all subjects and sites.

## Deviation Categories

### Category 1: Visit Schedule Deviations

| Rule ID | Rule Description | Severity | Detection Method |
|---------|-----------------|----------|-----------------|
| VS-1 | Missed mandatory visit | Major | Visit date is null for a required visit |
| VS-2 | Visit outside protocol window | Minor/Major | Visit date not within [start, end] days of planned |
| VS-3 | Visit performed out of order | Major | Visit N+1 date before Visit N date |
| VS-4 | Unscheduled visit not documented | Minor | Visit without "unscheduled" flag in EDC |
| VS-5 | End of treatment visit missed | Major | EOT visit not performed at treatment completion |

Window Definitions:
- Screening: Day -28 to Day -1
- Baseline/Day 1: Day 0 (± 0 days)
- Week 2: Day 14 (± 3 days)
- Week 4: Day 28 (± 5 days)
- Week 8: Day 56 (± 7 days)
- Week 12: Day 84 (± 7 days)
- Every 4 weeks thereafter: ± 7 days

### Category 2: Assessment Deviations

| Rule ID | Rule Description | Severity | Detection Method |
|---------|-----------------|----------|-----------------|
| AS-1 | Missing required assessment at visit | Major | Required lab/test null at visit where required |
| AS-2 | Assessment outside visit window | Minor | Assessment date not within visit window |
| AS-3 | Wrong assessment methodology used | Major | Method/field value not matching protocol specification |
| AS-4 | Assessment timing violation (pre/post dosing) | Major | Assessment performed at wrong relative time to dosing |
| AS-5 | Missing response assessment | Major | RECIST/response assessment missing at scheduled timepoint |

### Category 3: Treatment Deviations

| Rule ID | Rule Description | Severity | Detection Method |
|---------|-----------------|----------|-----------------|
| TX-1 | Wrong dose administered | Critical | Administered dose ≠ protocol-specified dose |
| TX-2 | Wrong route of administration | Critical | Route not matching protocol |
| TX-3 | Missed dose without make-up | Major | Dose gap > protocol allowed interval |
| TX-4 | Dose modification without meeting criteria | Major | Dose changed when protocol criteria not met |
| TX-5 | Treatment re-challenge after permanent DC | Critical | Treatment resumed after permanent discontinuation criteria met |
| TX-6 | Treatment beyond maximum duration | Major | Treatment continues past protocol maximum |
| TX-7 | Prohibited concomitant medication used | Major | Prohibited med documented in concomitant medication form |

### Category 4: Eligibility Deviations

| Rule ID | Rule Description | Severity | Detection Method |
|---------|-----------------|----------|-----------------|
| EL-1 | Inclusion criterion not met | Critical | Subject enrolled despite failing I/N criterion |
| EL-2 | Exclusion criterion met | Critical | Subject enrolled despite meeting E/N criterion |
| EL-3 | Informed consent after screening procedures | Critical | Screening date < ICF signature date |
| EL-4 | Randomized before eligibility confirmed | Major | Randomization date before all eligibility checks complete |
| EL-5 | Screening window violation | Minor | Screening assessments outside allowed window |

### Category 5: Administrative Deviations

| Rule ID | Rule Description | Severity | Detection Method |
|---------|-----------------|----------|-----------------|
| AD-1 | ICF not signed before any procedure | Critical | Any study procedure date before ICF date |
| AD-2 | Missing source document | Minor | Data point without corresponding source document |
| AD-3 | Data entered outside acceptable time frame | Minor | EDC entry date significantly after visit date |
| AD-4 | Query not resolved within timeline | Minor | Open query >30 days |
| AD-5 | Protocol version not documented | Minor | Study documents don't reference correct protocol version |

## Severity Classification

| Severity | Definition | Regulatory Impact |
|----------|-----------|------------------|
| Critical | Significant risk to subject safety or trial validity | Requires immediate CAPA; potential regulatory reporting |
| Major | Affects subject safety or data integrity | Requires monitoring; may affect analysis population |
| Minor | Administrative/scheduling deviation without safety or data impact | Tracked for trend analysis; typically no immediate action |

## Systemic Deviation Detection

Identify patterns across subjects and sites:

| Pattern | Threshold | Action |
|---------|-----------|--------|
| Same deviation at single site | ≥3 subjects | Site retraining; targeted monitoring visit |
| Same deviation across multiple sites | ≥2 sites | Protocol amendment consideration; sponsor review |
| Deviation rate per site | >20% of subjects | Root cause analysis; corrective action |
| Missing assessment rate | >10% per visit | CRF design review; site training |

## Output Format

```
Subject: <SubjectID>
Site: <SiteID>
Visit: <Visit Name/Number>
Deviation ID: <Rule ID>
Description: <detailed description>
Category: <Visit Schedule/Assessment/Treatment/Eligibility/Administrative>
Severity: <Critical/Major/Minor>
Impact Assessment: <subject safety / data integrity / regulatory / systemic>
Source Data Reference: <form/field>
Date Detected: <date>
```

## References

- ICH E6(R3): Good Clinical Practice
- ICH E8(R1): General Considerations for Clinical Trials
- FDA Guidance: Protocol Deviations in Clinical Trials
- TransCelerate: Protocol Deviation Classification Framework
