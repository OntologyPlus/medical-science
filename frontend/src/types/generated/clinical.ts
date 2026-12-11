/** Generated from backend/schemas/linkml — do not edit by hand. */
export const VALIDATOR_VERSION = "0.1.0";

export const NullValueMenu = {
  Not_Applicable: "Not Applicable",
  Not_Collected: "Not Collected",
  Not_Provided: "Not Provided",
  Missing: "Missing",
  Restricted_Access: "Restricted Access",
} as const;
export type NullValueMenuValue = (typeof NullValueMenu)[keyof typeof NullValueMenu];

export const AEGrade = {
  G1: "1",
  G2: "2",
  G3: "3",
  G4: "4",
  G5: "5",
} as const;
export type AEGradeValue = (typeof AEGrade)[keyof typeof AEGrade];

export const AERelationship = {
  definite: "definite",
  probable: "probable",
  possible: "possible",
  unlikely: "unlikely",
  not_related: "not_related",
} as const;
export type AERelationshipValue = (typeof AERelationship)[keyof typeof AERelationship];

export const AEOutcome = {
  recovered: "recovered",
  recovering: "recovering",
  not_recovered: "not_recovered",
  fatal: "fatal",
  unknown: "unknown",
} as const;
export type AEOutcomeValue = (typeof AEOutcome)[keyof typeof AEOutcome];

export const ClinicalSignificance = {
  CS: "CS",
  NCS: "NCS",
} as const;
export type ClinicalSignificanceValue = (typeof ClinicalSignificance)[keyof typeof ClinicalSignificance];

export const LabUnit = {
  U_L: "U/L",
  IU_L: "IU/L",
  g_L: "g/L",
  g_dL: "g/dL",
  G109_L: "10^9/L",
  umol_L: "umol/L",
  mmol_L: "mmol/L",
  mg_dL: "mg/dL",
} as const;
export type LabUnitValue = (typeof LabUnit)[keyof typeof LabUnit];

export const ICSRSeriousness = {
  non_serious: "non_serious",
  serious: "serious",
} as const;
export type ICSRSeriousnessValue = (typeof ICSRSeriousness)[keyof typeof ICSRSeriousness];

export const ICSRCausality = {
  certain: "certain",
  probable: "probable",
  possible: "possible",
  unlikely: "unlikely",
  conditional: "conditional",
  unassessable: "unassessable",
  not_related: "not_related",
} as const;
export type ICSRCausalityValue = (typeof ICSRCausality)[keyof typeof ICSRCausality];

export const ICSRExpectedness = {
  expected: "expected",
  unexpected: "unexpected",
} as const;
export type ICSRExpectednessValue = (typeof ICSRExpectedness)[keyof typeof ICSRExpectedness];

export const ICSROutcome = {
  recovered: "recovered",
  recovering: "recovering",
  not_recovered: "not_recovered",
  fatal: "fatal",
  unknown: "unknown",
} as const;
export type ICSROutcomeValue = (typeof ICSROutcome)[keyof typeof ICSROutcome];
