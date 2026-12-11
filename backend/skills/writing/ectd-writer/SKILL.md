---
name: ectd-writer
description: Generate eCTD (electronic Common Technical Document) submission documents for regulatory filings. Use when the user requests "generate eCTD documents", "create CTD sections", "prepare regulatory submission package", "write eCTD module", or "format CTD for FDA/EMA submission". Best used after CSR completion, before regulatory submission. Processes clinical data into eCTD-compliant document formats.
type: workflow
best_for:
  - Generating eCTD Module 5 (Clinical Study Reports)
  - Creating CTD-compliant document structures
  - Preparing IND/NDA/BLA submission documents
  - Converting clinical documents to eCTD format
  - Building regulatory submission packages for FDA, EMA, PMDA
allowed-tools:
  - tfl-parser
  - rag-search
  - Read
  - Write
  - RunCommand
  - SearchCodebase
estimated_time: 1-3 hours per submission module
---

# eCTD Document Generator

## Core Principle

**Regulatory compliance is non-negotiable.** Every eCTD document must follow exact formatting, naming, and structural requirements defined by ICH M4 and regional guidelines. Do not deviate from required formats. Any deviation requires documented justification.

## Tools Used

| Tool | Function | Purpose |
|------|----------|---------|
| `tfl-parser` | `parse_tfl(tfl_files)` | Parse TFL files for eCTD appendix inclusion |
| `rag-search` | `rag_search(query, notebook_id)` | Search for eCTD formatting guidelines, regional requirements, and validation rules |

## Prerequisites

- Completed Clinical Study Report (from csr-writer skill)
- Protocol and amendments
- TFL outputs (from tfl-parser tool):
  ```bash
  python tools/tfl-parser/tfl_parser_adapter.py <tfl_files> --output-dir output/<study_id>/ --study-id <study_id>
  ```
- Investigator brochure
- Regional submission requirements (FDA, EMA, PMDA, NMPA)
- eCTD specification and validation criteria
- Target submission type (IND, NDA, BLA, MAA)

## Steps

### Step 1: Determine Submission Scope and Structure

Identify required eCTD modules:
```
Module 1: Regional Administrative Information
  1.1 Cover Letter
  1.2 Application Form
  1.3 Product Information
  1.4 Prescribing Information
  1.5 Information on Experts
  
Module 2: Common Technical Document Summaries
  2.1 Overall Table of Contents
  2.2 Introduction
  2.3 Quality Overall Summary
  2.4 Nonclinical Overview
  2.5 Clinical Overview
  2.6 Nonclinical Written Summary and Tabulated Summary
  2.7 Clinical Summary
  
Module 3: Quality (CMC)
  3.1 Table of Contents
  3.2 Body of Data
  3.3 Literature References
  
Module 4: Nonclinical Study Reports
  4.1 Table of Contents
  4.2 Pharmacology
  4.3 Pharmacokinetics
  4.4 Toxicology
  
Module 5: Clinical Study Reports
  5.1 Table of Contents
  5.2 Tabular Listing of All Clinical Studies
  5.3 Clinical Study Reports
  5.4 Literature References
```

Focus area depends on submission type:
- **IND**: Modules 1, 2.5, 2.7, 5 (clinical focus)
- **NDA/BLA**: All modules (complete submission)
- **MAA (EMA)**: All modules with EU-specific Module 1
- **Variations/Supplements**: Only affected modules/sections

### Step 2: Generate Module 5 (Clinical Study Reports)

Structure Module 5 per ICH E3:
```
5.3.1 Reports of Biopharmaceutics Studies
5.3.2 Reports of Studies Pertinent to the Claimed Pharmacokinetics
5.3.3 Reports of Human Pharmacokinetics Studies
5.3.4 Reports of Human Pharmacodynamics Studies
5.3.5 Reports of Efficacy and Safety Studies
  5.3.5.1 Reports of Controlled Clinical Studies
  5.3.5.2 Reports of Uncontrolled Clinical Studies
  5.3.5.3 Reports of Multiple Studies Integrated
5.3.6 Reports of Postmarketing Experience
5.3.7 Case Report Forms and Patient Data Listings
```

For each clinical study:
1. Place CSR in appropriate subsection
2. Create study-level document metadata:
```xml
<study>
  <study_id>CT-2024-001</study_id>
  <study_title>A Phase 3, Randomized, Double-Blind...</study_title>
  <phase>Phase 3</phase>
  <indication>Non-Small Cell Lung Cancer</indication>
  <status>Completed</status>
  <number_of_subjects>245</number_of_subjects>
  <countries>US, EU, APAC</countries>
  <start_date>2024-01-15</start_date>
  <completion_date>2025-06-30</completion_date>
</study>
```

3. Include required appendices:
   - Protocol and amendments
   - Sample CRF
   - Investigator list
   - IRB/IEC approvals
   - Patient narratives (if required)
   - TFLs

### Step 3: Generate Module 2 (CTD Summaries)

**2.5 Clinical Overview:**
- Product development rationale
- Overview of biopharmaceutics
- Overview of clinical pharmacology
- Overview of efficacy
- Overview of safety
- Benefits and risks conclusions

**2.7 Clinical Summary:**
- Synopsis of individual studies
- Narrative summaries
- Summary of biopharmaceutics
- Summary of clinical pharmacology
- Summary of efficacy
- Summary of safety
- Integrated summary of safety

Extract and synthesize from:
- CSR (from csr-writer skill)
- TFL summaries (from tfl-parser tool output)
- Safety reports (from safety-monitor skill)
- Efficacy reports (from efficacy-monitor skill)
- Use `rag-search` for regulatory guidance queries:
  ```bash
  python tools/rag-search/rag_search_adapter.py "ICH E3 clinical overview structure" --notebook-id <id>
  ```

### Step 4: Format Documents for eCTD

Apply eCTD formatting requirements:

**Document formatting:**
- PDF/A format for long-term archiving
- Page size: A4 or Letter (region-dependent)
- Margins: minimum 2cm all sides
- Font: readable, consistent (Arial/Times New Roman, 10-12pt)
- Bookmarks: hierarchical, matching document structure
- Hyperlinks: functional within and across documents

**File naming convention:**
```
<module>-<section>-<sequence>-<description>.pdf
Example: 5-3-5-1-1-ct-2024-001-csr.pdf
```

**Document metadata:**
- Title
- Author
- Subject
- Keywords
- Creation date
- Document version

### Step 5: Build eCTD XML Backbone

Generate eCTD XML structure:
```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE region SYSTEM "region.dtd">
<region id="r5">
  <submission>
    <submission-message>
      <application-type>original</application-type>
      <application-number>NDA-212345</application-number>
      <submission-type>NDA</submission-type>
      <submission-description>Original NDA Submission</submission-description>
    </submission-message>
    <setting id="ctd">
      <idctd format="eCTD" version="4.0"/>
      <application-root>
        <folder path="m1">...</folder>
        <folder path="m2">...</folder>
        <folder path="m3">...</folder>
        <folder path="m4">...</folder>
        <folder path="m5">...</folder>
      </application-root>
    </setting>
  </submission>
</region>
```

For each document, create XML lifecycle operation:
```xml
<document>
  <id>5.3.5.1.1</id>
  <name>CT-2024-001 Clinical Study Report</name>
  <type>csr</type>
  <operation>new</operation>
  <leafid>leaf-ct-2024-001-csr</leafid>
  <href>m5/53-clinical-study-reports/535-reports-of-efficacy-and-safety-studies/5351-reports-of-controlled-clinical-studies/ct-2024-001-csr.pdf</href>
</document>
```

### Step 6: Validate eCTD Package

Run validation checks:
- [ ] All required modules present
- [ ] XML backbone well-formed and valid
- [ ] All file references resolve correctly
- [ ] PDFs meet technical specifications
- [ ] Bookmarks and hyperlinks functional
- [ ] File naming convention followed
- [ ] Document metadata populated
- [ ] No broken links or missing files
- [ ] Regional Module 1 requirements met
- [ ] Sequence numbers are consecutive

Use eCTD validation tools:
```bash
# Example validation command
python scripts/ectd_validator.py --package <package_directory> --region <US/EU/JP>
```

### Step 7: Generate eCTD Submission Package

Final package structure:
```
submission_package/
├── index.xml                    # eCTD backbone
├── m1/                          # Regional information
│   ├── us/
│   │   ├── cover-letter.pdf
│   │   ├── application-form.pdf
│   │   └── prescribing-info.pdf
├── m2/                          # CTD summaries
│   ├── 2.5-clinical-overview.pdf
│   └── 2.7-clinical-summary.pdf
├── m3/                          # Quality
├── m4/                          # Nonclinical
├── m5/                          # Clinical
│   ├── 5.3-clinical-study-reports/
│   │   ├── 5.3.5-efficacy-safety/
│   │   │   ├── ct-2024-001-csr.pdf
│   │   │   └── ct-2024-001-appendices/
│   │   └── tabular-listing.pdf
│   └── 5.4-literature-references/
└── validation-report.txt        # Validation results
```

## Fallback

If eCTD XML generation fails:
1. Use `resources/ectd_xml_template.xml` as starting point
2. Manually populate required fields
3. Validate with regional eCTD gateway test submission
4. For urgent submissions, consider non-eCTD format with eCTD conversion planned

## Troubleshooting

| Issue | Solution |
|-------|----------|
| XML validation error | Check for unescaped special characters in document titles |
| PDF bookmark error | Regenerate PDF with proper bookmark structure; use Acrobat Pro |
| File reference broken | Verify file path matches href exactly (case-sensitive) |
| Module 1 regional mismatch | Use regional template; FDA vs. EMA Module 1 structures differ |
| Sequence number conflict | Check existing sequences; use next available number |
| Document exceeds size limit | Split into multiple files; compress images |
| Validation tool error | Check tool version matches regional eCTD specification |
