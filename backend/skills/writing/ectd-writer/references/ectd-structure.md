# eCTD Document Structure and Validation Reference

## Overview

This reference provides the eCTD document structure requirements, file naming conventions, and validation rules for regulatory submission packages. Based on ICH M4 and regional eCTD specifications.

## eCTD Module Structure

### Module 1: Regional Administrative Information

| Section | FDA (US) | EMA (EU) | PMDA (JP) |
|---------|----------|----------|-----------|
| 1.1 | Cover Letter | Cover Letter | Cover Letter |
| 1.2 | FDA Form 356h | EU Application Form | Japanese Application Form |
| 1.3 | Prescribing Information | SmPC | Package Insert |
| 1.4 | Patient Labeling | PIL | Patient Information |
| 1.5 | Expert Reports | Not required | Expert Opinions |

### Module 2: CTD Summaries

| Section | Description |
|---------|-------------|
| 2.1 | Overall Table of Contents |
| 2.2 | CTD Introduction |
| 2.3 | Quality Overall Summary |
| 2.4 | Nonclinical Overview |
| 2.5 | Clinical Overview |
| 2.6 | Nonclinical Written and Tabulated Summaries |
| 2.7 | Clinical Summary |

### Module 5: Clinical Study Reports

| Section | Description |
|---------|-------------|
| 5.1 | Clinical Study Report Table of Contents |
| 5.2 | Tabular Listing of All Clinical Studies |
| 5.3 | Clinical Study Reports |
| 5.3.1 | Biopharmaceutics Studies |
| 5.3.2 | PK Studies |
| 5.3.3 | Human PK Studies |
| 5.3.4 | Human PD Studies |
| 5.3.5 | Efficacy and Safety Studies |
| 5.3.6 | Postmarketing Experience |
| 5.3.7 | Case Report Forms and Patient Listings |
| 5.4 | Literature References |

## File Naming Convention

Format: `<module>-<section>-<sequence>-<description>.<extension>`

Examples:
- `5-3-5-1-1-ct-2024-001-csr.pdf` — CSR for study CT-2024-001
- `5-3-5-1-2-ct-2024-001-protocol.pdf` — Protocol for study CT-2024-001
- `2-5-1-clinical-overview.pdf` — Clinical Overview document
- `1-1-1-cover-letter.pdf` — Cover letter

## Document Formatting Requirements

### PDF Requirements
- **Format:** PDF/A (archival)
- **Page size:** A4 or Letter (region-dependent)
- **Margins:** Minimum 2cm (0.79 inches) all sides
- **Font:** Readable, consistent (Arial/Times New Roman, 10-12pt)
- **Bookmarks:** Hierarchical, matching document structure
- **Hyperlinks:** Functional within and across documents
- **Images:** Minimum 300 DPI for graphics
- **Maximum file size:** 100MB per document (split if larger)

### XML Backbone Requirements

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE region SYSTEM "dtd/eCTD-region.dtd">
<region id="r5">
  <submission>
    <submission-message>
      <application-type>original|supplemental</application-type>
      <application-number>NDA-XXXXXX</application-number>
      <submission-type>NDA|BLA|IND|MAA</submission-type>
      <submission-description>Description of submission</submission-description>
    </submission-message>
    <setting id="ctd">
      <idctd format="eCTD" version="4.0"/>
      <application-root>
        <folder path="m1">
          <!-- Module 1 documents -->
        </folder>
        <!-- Modules 2-5 -->
      </application-root>
    </setting>
  </submission>
</region>
```

Document element:
```xml
<document>
  <id>5.3.5.1.1</id>
  <name>CT-2024-001 Clinical Study Report</name>
  <type>csr</type>
  <operation>new|replace|append|delete</operation>
  <leafid>leaf-ct-2024-001-csr</leafid>
  <href>m5/53-clinical-study-reports/.../ct-2024-001-csr.pdf</href>
  <title>Clinical Study Report: CT-2024-001</title>
  <modification-date>2025-01-15</modification-date>
</document>
```

## Validation Checklist

### Pre-Submission Validation

| Check | Description | Status |
|-------|-------------|--------|
| XML Well-formed | XML backbone passes XML validation | ☐ |
| XML Valid | XML backbone passes DTD validation | ☐ |
| File References | All href attributes resolve to existing files | ☐ |
| File Naming | All files follow naming convention | ☐ |
| PDF Format | All PDFs meet technical specifications | ☐ |
| Bookmarks | PDFs have hierarchical bookmarks | ☐ |
| Hyperlinks | All hyperlinks are functional | ☐ |
| Metadata | Document metadata populated | ☐ |
| Module Completeness | All required modules present | ☐ |
| Regional Requirements | Module 1 meets regional requirements | ☐ |
| Sequence Numbers | Consecutive, no gaps | ☐ |
| File Size | No file exceeds 100MB | ☐ |

### Common Validation Errors

| Error | Cause | Solution |
|-------|-------|----------|
| XML parsing error | Unescaped special characters in titles | Escape &, <, >, ", ' in all text fields |
| Broken file reference | Case-sensitive path mismatch | Ensure href matches file path exactly |
| PDF bookmark error | Missing or incorrect bookmark structure | Regenerate with proper bookmarks |
| Module 1 mismatch | Wrong regional template used | Use FDA/EMA/PMDA-specific template |
| Operation type error | Wrong lifecycle operation | Use "new" for first submission, "replace" for updates |

## Submission Package Structure

```
submission_package/
├── index.xml                    # eCTD backbone
├── m1/                          # Regional information
│   ├── us/
│   │   ├── 1-1-1-cover-letter.pdf
│   │   ├── 1-2-1-fda-form-356h.pdf
│   │   └── 1-3-1-prescribing-info.pdf
├── m2/                          # CTD summaries
│   ├── 2-5-1-clinical-overview.pdf
│   └── 2-7-1-clinical-summary.pdf
├── m3/                          # Quality (CMC)
├── m4/                          # Nonclinical
├── m5/                          # Clinical
│   ├── 5-2-tabular-listing.pdf
│   └── 5-3-clinical-study-reports/
│       ├── 5-3-5-efficacy-safety/
│       │   ├── 5-3-5-1-1-ct-2024-001-csr.pdf
│       │   └── 5-3-5-1-1-ct-2024-001-appendices/
│       └── 5-4-literature-references/
└── validation-report.txt        # Validation results
```

## References

- ICH M4: The Common Technical Document
- ICH M4E: CTD — Efficacy
- eCTD Specification v4.0
- FDA eCTD Technical Conformance Guide
- EMA eCTD Validation Criteria
