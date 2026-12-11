---
name: target-analysis
description: Analyze therapeutic targets and competitive landscape for drug development decisions. Use when the user requests "analyze drug target", "assess competitive landscape", "evaluate target viability", "map competitor pipeline", "compare mechanism of action", or "assess therapeutic area opportunity". Best used during early drug development planning, after gathering data from ct-gov-crawler and regulatory-crawler skills.
type: workflow
best_for:
  - Target validation and opportunity assessment
  - Competitive landscape mapping for therapeutic areas
  - Mechanism of action comparison across competitor products
  - Pipeline gap identification
  - Go/no-go decisions for drug development programs
allowed-tools:
  - ct-gov-crawler
  - regulatory-crawler
  - rag-search
  - Read
  - Write
  - RunCommand
  - SearchCodebase
  - WebSearch
  - WebFetch
estimated_time: 30-60 minutes per target analysis
---

# Target Analysis

## Core Principle

**Evidence-based decisions only.** Every claim about target viability must be supported by published data, clinical trial results, or regulatory precedent. Do not rely on speculation or single-source information. Consider the full evidence chain from preclinical to Phase 3.

## Decision Tree

### "I need to evaluate a new target"

If evaluating a novel or existing therapeutic target:

```
Target Assessment Flow
======================
1. Is there biological rationale? 
   → YES → Continue to Step 2
   → NO → Target may not be viable; review basic science literature

2. Are there existing drugs targeting this mechanism?
   → YES → Continue to Competitive Assessment (Step 3)
   → NO → This may be first-in-class; higher risk but higher reward

3. What is the competitive landscape?
   → Use ct-gov-crawler to find all trials
   → Use regulatory-crawler to find approvals/rejections
   → Map competitor pipeline by phase

4. What is the clinical evidence?
   → Review Phase 2/3 results if available
   → Assess efficacy and safety signals
   → Compare across competitors

5. What is the commercial opportunity?
   → Market size and growth
   → Unmet need assessment
   → Differentiation potential
```

### "I need to compare competitor products"

If comparing existing or pipeline products:

```
Competitor Comparison Flow
===========================
1. Identify all relevant products:
   → Approved products (regulatory-crawler)
   → Late-stage pipeline (Phase 2/3 from ct-gov-crawler)
   → Early-stage pipeline (Phase 1)

2. Compare by attributes:
   → Mechanism of action
   → Efficacy endpoints
   → Safety profile
   → Dosing regimen
   → Administration route
   → Patient population
   → Approved indications

3. Assess competitive positioning:
   → Best-in-class potential
   → Differentiation factors
   → Patent landscape
   → Market access barriers
```

### "I need to assess a therapeutic area"

If evaluating market opportunity:

```
Therapeutic Area Assessment Flow
=================================
1. Disease burden and epidemiology
2. Current standard of care
3. Unmet medical needs
4. Approved therapies and pipeline
5. Regulatory environment
6. Market size and growth projections
7. Key opinion leader activity
8. Recent clinical trial successes/failures
```

## Tools Used

| Tool | Function | Purpose |
|------|----------|---------|
| `ct-gov-crawler` | `crawl_ct_gov(condition, intervention)` | Search ClinicalTrials.gov for competitor trials |
| `regulatory-crawler` | `crawl_regulatory(drug_name, agency)` | Search FDA/EMA/NMPA/PMDA for approvals |
| `rag-search` | `rag_search(query, notebook_id)` | Search internal knowledge base for published data |

## Execution Protocol

### Step 1: Gather Competitive Intelligence

Run prerequisite tools:
1. Use `ct-gov-crawler` to extract all trials for the target/therapeutic area:
   ```bash
   python tools/ct-gov-crawler/crawler_adapter.py --condition "<disease>" --intervention "<drug>" --page-size 500
   ```
2. Use `regulatory-crawler` to find approvals and regulatory actions:
   ```bash
   python tools/regulatory-crawler/regulatory_adapter.py "<drug_name>" --agency FDA
   ```
3. Use `rag-search` to gather published data from knowledge base

Compile data:

### Step 2: Build Competitive Landscape Map

Create structured overview:

```
Competitive Landscape: <Target/Therapeutic Area>
=================================================

APPROVED PRODUCTS:
Product          | Sponsor    | MoA          | Indications      | Year
-----------------|------------|--------------|------------------|------
<drug A>         | <company>  | <mechanism>  | <indication>     | <year>
<drug B>         | <company>  | <mechanism>  | <indication>     | <year>

LATE-STAGE PIPELINE (Phase 2/3):
Product          | Sponsor    | Phase | Indication    | Status        | Topline
-----------------|------------|-------|---------------|---------------|---------
<drug C>         | <company>  | Ph3   | <indication>  | Recruiting    | -
<drug D>         | <company>  | Ph2   | <indication>  | Active        | Positive

FAILED/TERMINATED:
Product          | Sponsor    | Phase | Reason for Failure              | Year
-----------------|------------|-------|---------------------------------|------
<drug E>         | <company>  | Ph3   | Failed primary endpoint         | 2024
<drug F>         | <company>  | Ph2   | Safety concerns                 | 2023
```

### Step 3: Analyze Efficacy Comparisons

Compare efficacy across products (if data available):

```
Efficacy Comparison
===================
Endpoint: <primary endpoint>

Product     | Phase | N    | Result          | CI           | p-value  | Population
------------|-------|------|-----------------|--------------|----------|----------
Drug A      | Ph3   | 500  | 45% response    | 38-52%       | <0.001   | ITT
Drug B      | Ph3   | 450  | 52% response    | 45-59%       | <0.001   | ITT
Drug C      | Ph2   | 120  | 58% response    | 48-67%       | 0.003    | FAS

Notes:
- Cross-trial comparisons are exploratory; direct comparison requires head-to-head trial
- Differences in patient populations may explain efficacy differences
- <drug B> shows numerical superiority but has not been compared head-to-head with <drug A>
```

### Step 4: Analyze Safety Comparisons

Compare safety profiles:

```
Safety Comparison
=================
Product     | Any AE | Grade 3+ AE | SAE Rate | Discontinuation | Notable Risks
------------|--------|-------------|----------|-----------------|---------------
Drug A      | 85%    | 25%         | 12%      | 8%              | Hepatotoxicity
Drug B      | 78%    | 18%         | 8%       | 5%              | Infusion reactions
Drug C      | 72%    | 15%         | 6%       | 4%              | Hypertension
```

### Step 5: Assess Market Opportunity

```
Market Opportunity Assessment
=============================
Target Indication: <indication>
Market Size: $<X>B globally, growing at <Y>% CAGR
Key Drivers: <demographics, awareness, guidelines>
Unmet Need: <gap in current treatment landscape>

Competitive Intensity:
  - Approved products: <count>
  - Late-stage pipeline: <count>
  - First-in-class products: <count>
  - Best-in-class potential: <assessment>

Differentiation Opportunities:
  - <opportunity 1>
  - <opportunity 2>
  - <opportunity 3>

Barriers to Entry:
  - Patent landscape: <summary>
  - Regulatory precedent: <summary>
  - Reimbursement landscape: <summary>
```

### Step 6: Generate Target Analysis Report

```
TARGET ANALYSIS REPORT
======================
Target: <target name>
Therapeutic Area: <TA>
Analysis Date: <date>

EXECUTIVE SUMMARY:
<Key findings and recommendations in 3-5 bullet points>

1. BIOLOGICAL RATIONALE
<Target mechanism, pathway, preclinical evidence>

2. CLINICAL EVIDENCE
<Clinical trial results across all phases and products>

3. COMPETITIVE LANDSCAPE
<Approved products, pipeline, failed programs>

4. EFFICACY COMPARISON
<Cross-product efficacy analysis>

5. SAFETY COMPARISON
<Cross-product safety analysis>

6. MARKET OPPORTUNITY
<Market size, unmet need, differentiation>

7. RISK ASSESSMENT
<Key risks and mitigations>

8. RECOMMENDATION
<Go/No-Go/Conditional recommendation with rationale>

Data Sources:
- ClinicalTrials.gov (retrieved: <date>)
- FDA/EMA databases (retrieved: <date>)
- Published literature (searched: <date>)
```

Save to: `output/target_analysis/<target_name>_analysis_<date>.md`

## Troubleshooting

| Issue | Solution |
|-------|----------|
| Limited trial data available | Target may be novel; emphasize preclinical and early clinical data |
| Conflicting efficacy results across trials | Analyze patient population differences; assess trial design differences |
| No head-to-head comparisons available | Acknowledge limitation; use indirect comparison methods (network meta-analysis) |
| Incomplete safety data | Note that safety profile may evolve with more exposure |
| Market size data unavailable | Use multiple market research sources; triangulate estimates |
| Pipeline data outdated | Re-run ct-gov-crawler with current date; check for recent updates |
