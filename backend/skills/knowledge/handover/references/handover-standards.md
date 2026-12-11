# Handover Quality Standards and Checklist

## Overview

This reference defines quality standards and a checklist for project handovers between LLM agents. A good handover ensures continuity, prevents rework, and enables the receiving agent to pick up where the previous agent left off.

## Handover File Quality Criteria

### Minimum Required Fields
Every `.baton` file must contain:
- `project_id`: Unique project identifier
- `created_at`: ISO 8601 timestamp
- `last_updated`: ISO 8601 timestamp
- `project_name`: Descriptive project name
- `project_type`: Skill category
- `current_status`: One of: active, paused, blocked, completed

### Content Requirements

| Section | Required | Description |
|---------|----------|-------------|
| Summary | Yes | Concise overview of project purpose and current state |
| Objectives | Yes | Original and current objectives with completion status |
| Progress | Yes | Detailed progress narrative with specific artifacts |
| Key Decisions | Yes | Documented decisions with rationale |
| Artifacts | Yes | List of all deliverables with file paths |
| Next Steps | Yes | Concrete, prioritized action items |
| Risks | Yes | Identified risks with mitigation plans |
| Context | Yes | Background information needed to understand the project |
| Open Questions | Yes | Unresolved issues requiring attention |

## Quality Assessment Rubric

| Criterion | Excellent | Acceptable | Needs Improvement |
|-----------|-----------|------------|-------------------|
| Summary clarity | Clear, concise, complete | Somewhat clear, may need re-reading | Unclear, missing key context |
| Decision documentation | All decisions with rationale | Most decisions documented | Few or no decisions documented |
| Artifact completeness | All artifacts listed with paths | Most artifacts listed | Artifacts not tracked |
| Next steps specificity | Concrete, prioritized, actionable | Somewhat specific | Vague or missing |
| Context adequacy | Sufficient for any agent to continue | Basic context, may need clarification | Insufficient context |
| Risk identification | Proactive, with mitigation plans | Some risks identified | Risks not addressed |

## Acceptance Criteria

The receiving agent should be able to answer these questions after reading the baton:

1. What is this project about?
2. What has been completed so far?
3. What are the key decisions that have been made?
4. What artifacts have been produced?
5. What needs to be done next?
6. What are the risks or blockers?
7. Where can I find the relevant files and data?
8. Are there any open questions I need to resolve?

If any of these cannot be answered, the handover is incomplete.

## Common Handover Pitfalls

| Pitfall | Symptom | Solution |
|---------|---------|----------|
| Insufficient context | "As mentioned earlier" without details | Always re-state context; never assume prior knowledge |
| Missing artifact paths | "Analysis was completed" without file reference | Always include full file paths to all deliverables |
| Vague next steps | "Continue analysis" or "Review findings" | Specify exactly what analysis, what findings, and criteria for completion |
| Undocumented decisions | Changed approach without explaining why | Document decision, alternatives considered, and rationale |
| Hidden blockers | Agent discovers issues only after starting | Surface all blockers and dependencies explicitly |
| Stale information | Baton not updated since several sessions ago | Update baton at the end of every significant session |

## Cross-Skill Handover Protocol

When transferring between different skill types (e.g., monitoring → writing):

1. **Summarize findings from the source skill** in terms the target skill understands
   - Example: "Safety monitoring identified 3 Grade 3+ AEs in the treatment arm. The safety-monitor report is at `/path/to/safety_report.md`."

2. **Highlight decision points** that affect the target skill's work
   - Example: "The statistical analysis population was defined as FAS excluding subjects with major protocol violations affecting efficacy."

3. **Include references** to source skill outputs
   - Example: "See efficacy-monitor report at `/path/to/efficacy_report.md` for primary endpoint analysis."

4. **Specify what the target skill should NOT redo**
   - Example: "Do not re-parse the EDC data; use the already-parsed CSVs in `/path/to/parsed_data/`."

## Handover Review Checklist

- [ ] All required fields present and populated
- [ ] Summary is clear and complete
- [ ] All deliverables listed with file paths
- [ ] All key decisions documented with rationale
- [ ] Next steps are specific, prioritized, and actionable
- [ ] Risks and blockers identified
- [ ] File paths verified as accessible
- [ ] Timestamps are current
- [ ] Cross-skill references included (if applicable)
- [ ] No "as mentioned" without restating context

## References

- ICH E6(R3): Trial Master File and Documentation Standards
- GCP: Documentation and Record Retention Requirements
- ALCOA+ Principles for Data Integrity
