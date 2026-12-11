---
name: literature-reader
description: Perform deep reading and analysis of scientific literature through iterative comprehension cycles. Use when the user requests "read this paper", "analyze scientific literature", "summarize research paper", "extract findings from paper", "critical appraisal of study", or "literature review". Best used for understanding clinical trial publications, systematic reviews, and key opinion leader publications. This skill runs repeated reading cycles until full comprehension and critical assessment are achieved.
type: workflow
best_for:
  - Critical appraisal of clinical trial publications
  - Systematic literature review extraction
  - Key opinion leader publication analysis
  - Evidence extraction for regulatory submissions
  - Competitor publication monitoring
allowed-tools:
  - rag-search
  - Read
  - Write
  - RunCommand
  - SearchCodebase
  - WebSearch
  - WebFetch
estimated_time: 10-30 minutes per paper
---

# Literature Reader

## The Iron Law

**Never accept conclusions at face value.** Every paper must be critically appraised for methodology quality, potential bias, and generalizability. A well-designed study with negative results is more valuable than a flawed study with positive results. Always distinguish between what the paper claims and what the data actually supports.

## Prerequisites

- Scientific paper (PDF, HTML, or plain text)
- Appraisal framework (e.g., CONSORT for RCTs, STROBE for observational studies)
- Domain knowledge for context assessment
- Comparison papers (if part of literature review)

## Tools Used

| Tool | Function | Purpose |
|------|----------|---------|
| `rag-search` | `rag_search(query, notebook_id)` | Search knowledge base for related papers, guidelines, and appraisal frameworks |

## The Loop

### CYCLE 1 — Paper Identification and Classification

Extract paper metadata:
```
Paper Identification
===================
Title: <full title>
Authors: <first author et al.>
Journal: <journal name>, <year>, <volume>(<issue>): <pages>
DOI: <doi>
PMID: <pmid>
Study Type: <RCT/observational/meta-analysis/case series/review>
Funding: <funding source>
Conflicts of Interest: <declared COIs>
```

Classify by:
- Study design (RCT, cohort, case-control, cross-sectional, meta-analysis)
- Therapeutic area
- Phase of research (preclinical, Phase 1-4, post-marketing)
- Evidence level (Oxford CEBM levels)

### CYCLE 2 — Methodology Assessment

Evaluate study methodology using appropriate framework:

**For RCTs (CONSORT checklist):**
```
Methodology Assessment (CONSORT)
=================================
Randomization:
  - Method described? [Yes/No/Unclear]
  - Allocation concealment? [Yes/No/Unclear]
  - Stratification factors? [List or None]

Blinding:
  - Participants blinded? [Yes/No/Unclear]
  - Investigators blinded? [Yes/No/Unclear]
  - Outcome assessors blinded? [Yes/No/Unclear]

Sample Size:
  - Power calculation described? [Yes/No]
  - Assumptions stated? [Yes/No]
  - Achieved target sample size? [Yes/No]

Analysis:
  - ITT analysis? [Yes/No]
  - Primary endpoint pre-specified? [Yes/No]
  - Multiplicity adjustment? [Yes/No]
  - Missing data handling? [LOCF/MI/MMRM/Other/Unclear]
```

**For Observational Studies (STROBE checklist):**
```
Methodology Assessment (STROBE)
================================
Study Design:
  - Design clearly stated? [Yes/No]
  - Setting described? [Yes/No]
  - Time period stated? [Yes/No]

Participants:
  - Eligibility criteria? [Yes/No]
  - Selection method? [Consecutive/Random/Convenience]
  - Matching/adjustment for confounders? [Yes/No]

Exposure/Outcome:
  - Exposure defined? [Yes/No]
  - Outcome defined? [Yes/No]
  - Measurement methods validated? [Yes/No]

Bias Assessment:
  - Confounding addressed? [Yes/No]
  - Selection bias assessed? [Yes/No]
  - Information bias assessed? [Yes/No]
```

### CYCLE 3 — Results Extraction

Extract key results:

```
Results Extraction
==================
Study Population:
  - Enrolled: <N>
  - Randomized/Analyzed: <N>
  - Completed: <N> (<percentage>%)
  - Baseline characteristics: [balanced/imbalanced]

Primary Endpoint:
  - Endpoint: <name>
  - Treatment arm: <result with CI>
  - Control arm: <result with CI>
  - Difference: <effect size with CI>
  - P-value: <p>
  - Clinical significance: <assessment>

Secondary Endpoints:
  <list each with results>

Safety:
  - Any AE: <percentage>% (treatment) vs <percentage>% (control)
  - Grade 3+ AE: <percentage>% vs <percentage>%
  - SAE: <percentage>% vs <percentage>%
  - Discontinuation due to AE: <percentage>% vs <percentage>%
  - Deaths: <n> vs <n>
```

### Verify Extraction

Cross-check extracted data:
- [ ] All numbers match source paper exactly
- [ ] Confidence intervals consistent with p-values
- [ ] Tables and figures consistent with text
- [ ] No data from supplementary materials confused with main results
- [ ] Intent-to-treat vs. per-protocol populations correctly identified

If discrepancies found: **Return to CYCLE 3.** Re-examine the source.

### CYCLE 4 — Critical Appraisal

Assess study quality and limitations:

```
Critical Appraisal
==================
Strengths:
  - <strength 1>
  - <strength 2>
  - <strength 3>

Limitations:
  - <limitation 1> (impact: high/medium/low)
  - <limitation 2> (impact: high/medium/low)

Risk of Bias:
  - Selection bias: [Low/Unclear/High]
  - Performance bias: [Low/Unclear/High]
  - Detection bias: [Low/Unclear/High]
  - Attrition bias: [Low/Unclear/High]
  - Reporting bias: [Low/Unclear/High]

Generalizability:
  - Population: [Broad/Narrow] — <rationale>
  - Setting: [Broad/Narrow] — <rationale>
  - Intervention: [Standard/Novel] — <rationale>

Conflict of Interest Assessment:
  - Funding source: <industry/academic/government>
  - Author COIs: <list>
  - Potential bias from COI: [Yes/No/Unclear]
```

### CYCLE 5 — Contextualization and Synthesis

Place findings in context:

```
Context and Synthesis
=====================
Position in Evidence Landscape:
  - This study [confirms/contradicts/extends] previous findings
  - Comparison with key studies:
    * <Study A>: Similar results (<reference>)
    * <Study B>: Contradictory results (<reference>) — possible reason: <explanation>

Clinical Implications:
  - <implication 1>
  - <implication 2>

Research Implications:
  - <future research direction 1>
  - <future research direction 2>

Regulatory Relevance:
  - <impact on regulatory position, if any>
```

### Generate Literature Analysis Report

```
LITERATURE ANALYSIS REPORT
==========================
Paper: <title>
Authors: <authors>
Journal: <journal>, <year>
Analysis Date: <date>

1. PAPER IDENTIFICATION
<metadata and classification>

2. METHODOLOGY ASSESSMENT
<framework checklist results>

3. RESULTS SUMMARY
<extracted key results>

4. CRITICAL APPRAISAL
<strengths, limitations, risk of bias>

5. CLINICAL RELEVANCE
<implications and context>

6. KEY TAKEAWAYS
<3-5 bullet points summarizing main messages>

7. CAVEATS AND LIMITATIONS
<important limitations readers should be aware of>

Confidence in Findings: [High/Moderate/Low]
Recommendation: [Use as strong evidence / Use with caution / Do not rely on]
```

Save to: `output/literature/<paper_title_short>_analysis.md`

### Repeat

Return to CYCLE 1 when:
- Analyzing multiple papers for a literature review
- New version or correction of paper published
- Additional context papers needed for comparison
- Peer review comments require re-evaluation

Exit the loop when:
- [ ] All methodology criteria assessed
- [ ] All results extracted and verified
- [ ] Critical appraisal completed
- [ ] Context and implications documented
- [ ] Human reviewer has validated the analysis

## Common Rationalizations

| Excuse | Reality |
|--------|---------|
| "The journal is reputable, so the study must be good" | Journal reputation doesn't guarantee study quality. Appraise every study on its merits. |
| "The p-value is significant, so the finding is real" | Statistical significance doesn't equal clinical significance. Assess effect size and CI. |
| "This is just one paper, I'll skip the critical appraisal" | Every paper needs appraisal. Uncritical acceptance of literature leads to bad decisions. |
| "The authors are experts, so I trust their conclusions" | Expert authors can still have bias or methodological flaws. Check the data, not the reputation. |
| "The funding is from academia, so no conflict of interest" | Academic funding can also create bias (career advancement, grant competition). |

## Completion Checklist

- [ ] Paper metadata correctly extracted
- [ ] Study design and type classified
- [ ] Methodology assessed using appropriate framework
- [ ] All key results extracted and verified against source
- [ ] Risk of bias assessed for all domains
- [ ] Strengths and limitations identified
- [ ] Findings placed in evidence context
- [ ] Clinical and research implications documented
- [ ] Conflict of interest assessed
- [ ] Overall confidence in findings stated
- [ ] Human reviewer has validated the analysis
