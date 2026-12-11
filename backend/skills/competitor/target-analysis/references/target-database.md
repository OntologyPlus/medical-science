# Competitor Target Database Schema

## Overview

This reference defines the data schema and structure for tracking competitor products, clinical trials, and regulatory actions. This database supports competitive intelligence analysis and reporting.

## Core Entities

### Product

| Field | Type | Description |
|-------|------|-------------|
| product_id | string | Unique identifier (internal) |
| product_name | string | Generic and brand name |
| sponsor | string | Company/organization name |
| mechanism_of_action | string | MoA description |
| target | string | Molecular/cellular target |
| therapeutic_area | string | Primary therapeutic area |
| indications | array<string> | Approved/developed indications |
| development_phase | enum | IND, I, II, III, Submitted, Approved, Terminated, Failed |
| route_of_administration | string | PO, IV, SC, IM, etc. |
| dosing_regimen | string | Dose, frequency, duration |
| formulation | string | Tablet, injection, etc. |
| patent_expiry | date | Key patent expiration date |
| orphan_designation | boolean | Orphan drug status |
| breakthrough_designation | boolean | Breakthrough therapy status |
| fast_track_designation | boolean | Fast track status |
| first_approval_date | date | First regulatory approval date |
| first_approval_agency | enum | FDA, EMA, NMPA, PMDA |
| latest_update_date | date | Last data update |

### Clinical Trial

| Field | Type | Description |
|-------|------|-------------|
| nct_id | string | ClinicalTrials.gov identifier |
| product_id | string | FK to Product |
| trial_title | string | Official trial title |
| phase | enum | I, II, III, IV |
| status | enum | Recruiting, Active, Completed, Terminated, Suspended, Unknown |
| study_design | string | Randomized, open-label, double-blind, etc. |
| primary_endpoint | string | Primary endpoint description |
| secondary_endpoints | array<string> | Secondary endpoints |
| target_enrollment | integer | Planned number of subjects |
| actual_enrollment | integer | Actual number enrolled |
| countries | array<string> | Trial countries |
| start_date | date | Study start date |
| completion_date | date | Expected/actual completion date |
| results_posted | boolean | Results available on ClinicalTrials.gov |
| primary_outcome_value | string | Primary endpoint result |
| p_value | string | Statistical significance |
| notes | string | Additional context |

### Regulatory Action

| Field | Type | Description |
|-------|------|-------------|
| action_id | string | Unique identifier |
| product_id | string | FK to Product |
| agency | enum | FDA, EMA, NMPA, PMDA |
| action_type | enum | Approval, Submission, Rejection, Label Change, Safety Communication, Withdrawal |
| application_type | enum | IND, NDA, BLA, MAA, Supplement, Variation |
| application_number | string | Regulatory application number |
| indication | string | Indication for this action |
| decision_date | date | Date of regulatory decision |
| review_type | enum | Standard, Priority, Accelerated |
| decision_summary | string | Key points of the decision |
| label_url | string | Link to prescribing information |
| source_url | string | Source document URL |

### Safety Signal

| Field | Type | Description |
|-------|------|-------------|
| signal_id | string | Unique identifier |
| product_id | string | FK to Product |
| event_term | string | Adverse event preferred term |
| event_soc | string | System organ class |
| incidence_rate | float | Percentage of subjects affected |
| severity_grade | integer | CTCAE grade |
| comparison_rate | float | Rate in control/comparator |
| signal_source | string | Clinical trial, post-marketing, literature |
| first_reported | date | Date signal first identified |
| regulatory_action | string | Any regulatory action taken |
| notes | string | Additional context |

### Market Data

| Field | Type | Description |
|-------|------|-------------|
| product_id | string | FK to Product |
| market_region | string | Geographic market |
| market_size_usd | number | Annual market size in USD |
| market_share_pct | float | Product market share percentage |
| annual_sales_usd | number | Annual sales in USD |
| peak_sales_estimate | number | Projected peak sales |
| pricing_info | string | Pricing and reimbursement status |
| competitor_count | integer | Number of competitors in indication |

## Data Relationships

```
Product (1) ──┬── (N) Clinical Trial
              ├── (N) Regulatory Action
              ├── (N) Safety Signal
              └── (1) Market Data

Clinical Trial ──┬── Linked to Product via product_id
                 └── Results feed into Safety Signal
```

## Update Frequency

| Data Type | Update Frequency | Source |
|-----------|-----------------|--------|
| Clinical Trial | Weekly | ClinicalTrials.gov API |
| Regulatory Action | Weekly | FDA/EMA/NMPA databases |
| Product Info | Monthly | Company filings, press releases |
| Safety Signal | Event-driven | Regulatory safety communications |
| Market Data | Quarterly | Market research reports |

## Query Examples

### Find all Phase 3 trials in a therapeutic area
```
SELECT * FROM ClinicalTrial 
WHERE therapeutic_area = 'oncology' 
AND phase = 'III' 
AND status IN ('Recruiting', 'Active')
```

### Find competitor products with recent regulatory actions
```
SELECT p.product_name, r.action_type, r.decision_date 
FROM RegulatoryAction r 
JOIN Product p ON r.product_id = p.product_id 
WHERE r.decision_date > '2024-01-01'
```

### Safety comparison across competitors
```
SELECT p.product_name, s.event_term, s.incidence_rate, s.severity_grade
FROM SafetySignal s
JOIN Product p ON s.product_id = p.product_id
WHERE p.therapeutic_area = 'oncology'
ORDER BY s.severity_grade DESC, s.incidence_rate DESC
```

## Data Quality Rules

1. **Product names:** Use generic name as primary identifier; include brand name as alias
2. **Dates:** All dates in ISO 8601 format (YYYY-MM-DD)
3. **Missing data:** Use null for truly unknown; use "Not Reported" for known-to-be-missing
4. **Versioning:** Each record has a `last_updated` timestamp
5. **Source tracking:** Every data point must have a `source_url` or `source_reference`
6. **Deduplication:** Products matched by generic name + sponsor + MoA combination
7. **Validation:** Phase transitions must be logical (e.g., cannot go from Phase 3 to Phase 1)

## References

- ClinicalTrials.gov API v2 Documentation
- FDA Drugs@FDA Database
- EMA EPAR Database
- MedDRA Coding Dictionary
- WHO Drug Dictionary
