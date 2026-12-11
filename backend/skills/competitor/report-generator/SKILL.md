---
name: report-generator
description: Generate competitive intelligence monthly reports by aggregating data from multiple sources. Use when the user requests "generate monthly competitor report", "create competitive intelligence summary", "compile competitive landscape report", "write monthly pipeline update", or "aggregate competitor intelligence". Best used after running ct-gov-crawler, regulatory-crawler, and target-analysis skills. Produces structured monthly intelligence reports.
type: workflow
best_for:
  - Monthly competitive intelligence reports
  - Quarterly pipeline landscape updates
  - Ad-hoc competitor activity alerts
  - Executive summaries of competitive landscape
  - Therapeutic area intelligence briefings
allowed-tools:
  - ct-gov-crawler
  - regulatory-crawler
  - rag-search
  - Read
  - Write
  - RunCommand
  - SearchCodebase
  - WebSearch
estimated_time: 15-30 minutes per report
---

# Monthly Report Generator

## Core Principle

**Timeliness and accuracy are paramount.** Monthly reports must be generated within 5 business days of the month end. Every data point must have a retrieval date and source citation. Highlight changes from the previous report — readers need to know what's new.

## Prerequisites

- Previous month's report (for comparison)
- Current month's data from ct-gov-crawler and regulatory-crawler
- Target analysis reports for relevant therapeutic areas
- Report template and formatting requirements
- Distribution list and confidentiality level

## Tools Used

| Tool | Function | Purpose |
|------|----------|---------|
| `ct-gov-crawler` | `crawl_ct_gov(condition)` | Get latest clinical trial data |
| `regulatory-crawler` | `crawl_regulatory(drug_name)` | Get latest regulatory approvals |
| `rag-search` | `rag_search(query, notebook_id)` | Search internal intelligence knowledge base |

## Steps

### Step 1: Gather Data Sources

Collect all intelligence data for the reporting period using the following tools:
```bash
# ClinicalTrials.gov data
python tools/ct-gov-crawler/crawler_adapter.py --condition "<disease>" --page-size 500

# Regulatory data
python tools/regulatory-crawler/regulatory_adapter.py "<drug_name>" --agency FDA

# Search internal knowledge
python tools/rag-search/rag_search_adapter.py "competitor intelligence" --notebook-id <id>
```


### Step 2: Identify Changes from Previous Month

Compare current data with previous month's report. Identify new trials, completed trials, new approvals, status changes, and new safety events.

### Step 3: Generate Executive Summary

Write concise executive summary (max 1 page):

```
EXECUTIVE SUMMARY
=================
<Month Year> Competitive Intelligence Report

KEY DEVELOPMENTS THIS MONTH:
• [Competitor X] announced positive topline results from Phase 3 trial in <indication>
• [Competitor Y] received FDA approval for <drug> in <indication>
• [Company Z] terminated Phase 2 program for <drug> due to <reason>
• [Competitor A] initiated Phase 1 trial for <drug> in <indication>

PIPELINE SNAPSHOT:
  Total Active Trials: <count> (+/- <change> from last month)
  New This Month: <count>
  Completed This Month: <count>
  Late-Stage (Phase 2/3): <count>

REGULATORY ACTIVITY:
  New Approvals: <count>
  New Submissions: <count>
  Safety Communications: <count>

ATTENTION REQUIRED:
• [High priority items requiring action or decision]
• [Items on the radar for next month]
```

### Step 4: Generate Detailed Sections

**Section 1: Clinical Trial Activity**

```
CLINICAL TRIAL ACTIVITY
=======================
New Trials Initiated:
| Trial ID | Sponsor | Drug | Phase | Indication | Status |
|----------|---------|------|-------|------------|--------|

Trial Status Changes:
| Trial ID | Sponsor | Drug | Previous Status | New Status | Date |
|----------|---------|------|----------------|------------|------|

Completed Trials:
| Trial ID | Sponsor | Drug | Phase | Indication | Results Posted? |
|----------|---------|------|-------|------------|-----------------|

Trials with Results Posted:
| Trial ID | Sponsor | Drug | Primary Endpoint | Result |
|----------|---------|------|-----------------|--------|
```

**Section 2: Regulatory Activity**

```
REGULATORY ACTIVITY
===================
New Approvals:
| Drug | Sponsor | Agency | Indication | Date |
|------|---------|--------|------------|------|

New Submissions:
| Drug | Sponsor | Agency | Application Type | Indication | Date |
|------|---------|--------|-----------------|------------|------|

Safety Communications:
| Drug | Agency | Issue | Date | Link |
|------|--------|-------|------|------|

Label Changes:
| Drug | Sponsor | Change | Date |
|------|---------|--------|------|
```

**Section 3: Pipeline Landscape**

```
PIPELINE LANDSCAPE BY THERAPEUTIC AREA
======================================
<Therapeutic Area 1>:
  Active Trials: <count>
  Phase Distribution: Ph1 <n>, Ph2 <n>, Ph3 <n>
  Key Players: <list>
  Recent Developments: <summary>

<Therapeutic Area 2>:
  ...
```

**Section 4: Competitor Spotlight**

```
COMPETITOR SPOTLIGHT
====================
[Competitor Name]
  Pipeline: <count> active programs
  Recent Activity: <summary of key events>
  Strategic Direction: <assessment based on pipeline patterns>
  Financial Context: <relevant funding, partnerships, M&A>
```

### Step 5: Generate Appendices

```
APPENDIX A: Complete Trial Listing
[All trials tracked, organized by therapeutic area]

APPENDIX B: Regulatory Calendar
[Upcoming regulatory decision dates]

APPENDIX C: Conference Calendar
[Upcoming conferences with potential data readouts]

APPENDIX D: Methodology
[Data sources, search criteria, limitations]
```

### Step 6: Quality Review and Distribution

Quality checks:
- [ ] All data points have source citations
- [ ] All data retrieval dates recorded
- [ ] Changes from previous month accurately captured
- [ ] No data inconsistencies between sections
- [ ] Confidentiality markings applied
- [ ] Document version number and date correct

```
DOCUMENT CONTROL
================
Report Title: <Month Year> Competitive Intelligence Report
Version: 1.0
Date: <date>
Classification: <Confidential/Internal/Public>
Prepared By: <name>
Reviewed By: <name>
Distribution: <list>
```

Save to: `output/reports/monthly/<YYYY-MM>_competitive_intelligence_report.md`

## Fallback

If data from a source is incomplete:
1. Note the data gap in the methodology section
2. Use alternative sources where available
3. Flag items for follow-up in next month's report

## Troubleshooting

| Issue | Solution |
|-------|----------|
| Previous month's report unavailable | Create baseline report; note limitations for trend analysis |
| Major data discrepancy with previous report | Investigate source; may indicate data correction or methodology change |
| Report too long | Focus on high-impact items; move detailed listings to appendices |
| Missing competitor data | Note limitation; use public sources (press releases, earnings calls) |
| Multiple therapeutic areas | Consider splitting into separate reports by TA |
| Urgent breaking news | Issue ad-hoc alert report; include in next monthly report |
