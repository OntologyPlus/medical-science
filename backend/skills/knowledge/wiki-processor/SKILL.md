---
name: wiki-processor
description: Process, structure, and enhance wiki-style knowledge bases through iterative refinement cycles. Use when the user requests "process wiki content", "structure knowledge base", "enhance wiki articles", "create wiki from documents", "refine wiki structure", or "organize knowledge content". Best used for building and maintaining internal knowledge bases, SOPs, and reference documentation. This skill runs repeated refinement cycles until the wiki is well-structured and comprehensive.
type: workflow
best_for:
  - Converting unstructured documents into wiki format
  - Restructuring existing wiki knowledge bases
  - Creating cross-references between wiki articles
  - Identifying and filling knowledge gaps
  - Maintaining wiki quality and consistency
allowed-tools:
  - rag-search
  - Read
  - Write
  - RunCommand
  - SearchCodebase
  - CheckCommandStatus
estimated_time: 15-45 minutes per wiki section
---

# Wiki Processor

## The Iron Law

**Never destroy original content.** When restructuring wiki content, always preserve the original information — reorganize it, don't delete it. Every change must be traceable. If uncertain about content accuracy, flag it for human review rather than "fixing" it silently.

## Prerequisites

- Source documents or existing wiki content
- Target wiki structure or template
- Domain taxonomy (for categorization)
- Style guide for wiki formatting
- Output directory for processed wiki

## Tools Used

| Tool | Function | Purpose |
|------|----------|---------|
| `rag-search` | `rag_search(query, notebook_id)` | Search existing knowledge base for related content and cross-references |

## The Loop

### CYCLE 1 — Content Ingestion and Analysis

Load all source content. Analyze content characteristics including total documents, word count, topics, knowledge areas, duplicates, and outdated content.

Assess content quality:
- [ ] Content is current (within acceptable date range)
- [ ] No contradictory information across documents
- [ ] Sufficient detail for target audience
- [ ] Proper citations and references
- [ ] Actionable information (not just descriptions)

### CYCLE 2 — Structure Design

Design wiki hierarchy:
```
Wiki Structure
==============
📁 Therapeutic Areas/
  ├── 📄 Oncology
  ├── 📄 Cardiovascular
  └── 📄 Immunology

📁 Clinical Trial Operations/
  ├── 📄 Site Selection
  ├── 📄 Patient Recruitment
  ├── 📄 Data Management
  └── 📄 Quality Assurance

📁 Regulatory/
  ├── 📄 FDA Guidelines
  ├── 📄 EMA Guidelines
  └── 📄 ICH Guidelines

📁 SOPs/
  ├── 📄 Trial Conduct
  ├── 📄 Safety Reporting
  └── 📄 Documentation

📁 Templates/
  ├── 📄 Protocol Template
  ├── 📄 CSR Template
  └── 📄 IB Template
```

For each section, define:
- Section purpose and scope
- Target audience
- Required content elements
- Cross-reference links to related sections
- Last review date

### CYCLE 3 — Content Transformation

Transform source content into wiki format:

```markdown
# <Article Title>

## Overview
<Brief summary of what this article covers (2-3 sentences)>

## Key Concepts
- <Concept 1>: <definition/explanation>
- <Concept 2>: <definition/explanation>

## Procedures
### <Procedure Name>
1. <Step 1>
2. <Step 2>
3. <Step 3>

**Notes**: <important considerations>
**Related SOP**: [[Link to SOP]]

## References
- [[Related Article 1]]
- [[Related Article 2]]
- External: <citation>

---
*Last Updated: <date>*
*Reviewed By: <name>*
*Category: <category>*
```

Transformation rules:
- Convert long paragraphs to bullet points where appropriate
- Extract procedures into numbered steps
- Create internal cross-references (`[[Article Name]]`)
- Add metadata (category, date, author)
- Flag outdated or unverified content with `[NEEDS REVIEW]`

### Verify Structure

Quality checks:
- [ ] All source content has been placed somewhere in the wiki
- [ ] No orphaned articles (every article is linked from at least one other page)
- [ ] Hierarchy depth is reasonable (max 4 levels)
- [ ] Cross-references are valid (no broken links)
- [ ] Metadata is complete for every article

If checks fail: **Return to CYCLE 2.** Fix structural issues.

### CYCLE 4 — Gap Identification

Identify missing content:
```
Knowledge Gap Analysis
======================
Expected Content Areas (based on domain taxonomy):
| Area | Has Content? | Quality | Gap Description |
|------|--------------|---------|-----------------|
| Site Selection | Yes | Good | - |
| Patient Recruitment | Yes | Fair | Missing recruitment strategy section |
| Data Management | Yes | Good | - |
| Statistical Analysis | No | - | No article on statistical methods |
| Safety Reporting | Yes | Poor | Outdated; needs regulatory update |

Priority Gaps (need content creation):
1. Statistical Analysis - High priority for clinical trial operations
2. Risk-Based Monitoring - Medium priority
3. eTMF Management - Medium priority
```

### CYCLE 5 — Enhancement and Optimization

Enhance wiki quality:
1. **Add summaries** to long articles (executive summary at top)
2. **Create navigation** (table of contents, breadcrumb navigation)
3. **Add visual elements** (diagrams, flowcharts where appropriate)
4. **Standardize formatting** (consistent headers, lists, code blocks)
5. **Create index pages** for each major section
6. **Add search tags** for better discoverability

```
Enhancement Checklist
=====================
[ ] Each article has a clear summary at the top
[ ] Long articles have table of contents
[ ] Related articles are cross-referenced
[ ] Procedures have step-by-step format
[ ] Key terms are defined or linked to glossary
[ ] Images/diagrams are properly attributed
[ ] All articles have metadata (date, author, category)
```

### Generate Wiki Report

```
WIKI PROCESSING REPORT
======================
Processing Date: <date>
Source Documents: <count>
Total Wiki Articles: <count>
New Articles Created: <count>
Articles Updated: <count>
Articles Flagged for Review: <count>
Knowledge Gaps Identified: <count>

WIKI STRUCTURE:
<tree view of final wiki structure>

CONTENT METRICS:
Total Words: <count>
Average Article Length: <count> words
Articles with Cross-References: <percentage>%
Articles with Complete Metadata: <percentage>%

QUALITY ASSESSMENT:
| Metric | Score | Notes |
|--------|-------|-------|
| Completeness | <X/5> | <description> |
| Accuracy | <X/5> | <description> |
| Currency | <X/5> | <description> |
| Navigation | <X/5> | <description> |
| Consistency | <X/5> | <description> |

Wiki output saved to: output/wiki/<project_name>/
```

### Repeat

Return to CYCLE 1 when:
- New source documents are available
- Significant content updates are needed
- Wiki structure needs reorganization
- User requests specific section enhancement

Exit the loop when:
- [ ] All source content processed and organized
- [ ] Wiki structure is logical and navigable
- [ ] Knowledge gaps documented and prioritized
- [ ] Quality assessment meets threshold (≥4/5 on all metrics)
- [ ] Human reviewer has validated the wiki

## Common Rationalizations

| Excuse | Reality |
|--------|---------|
| "This content is probably accurate, I won't flag it" | If you're not sure, flag it. Accuracy is more important than completeness. |
| "I'll reorganize this section my way" | Follow the existing taxonomy; document suggested changes for review. |
| "This article is long but comprehensive" | Long articles are hard to navigate. Add summaries and break into sub-articles. |
| "No one will read this section anyway" | Don't decide what's useful. Process all content; flag low-priority items. |
| "I'll skip the metadata for now" | Metadata is essential for wiki maintenance. Complete it now or it never gets done. |

## Completion Checklist

- [ ] All source content processed and placed in wiki
- [ ] Wiki hierarchy is logical (max 4 levels deep)
- [ ] All articles have cross-references
- [ ] All articles have complete metadata
- [ ] Knowledge gaps identified and documented
- [ ] Outdated content flagged for review
- [ ] Navigation pages created for each section
- [ ] Quality assessment completed
- [ ] Wiki report generated
- [ ] Human reviewer has validated the wiki
