export type UrgencyLevel = "emergency" | "same_day" | "routine";

export type TriageMode = "patient" | "nurse";

export type TriageSessionStatus = "started" | "completed" | "overridden";

export type TriageDecisionSource = "red_flag_rule" | "llm_suggestion" | "conservative_fallback";

export type DataSourceMode = "api" | "mock";

export interface TriageOption {
  value: string;
  conceptKey: string;
  label: string;
  description?: string;
}

export interface TriageQuestion {
  id: string;
  code: string;
  prompt: string;
  helpText?: string;
  category: "chief_complaint" | "symptoms" | "duration" | "severity" | "risk_factor";
  inputType: "single_select" | "multi_select";
  required: boolean;
  displayOrder: number;
  options: TriageOption[];
}

export interface TriageRedFlagRule {
  id: string;
  code: string;
  name: string;
  description: string;
  /** Flat list of AND conditions (SRS 4.12). */
  requiredConcepts: string[];
  minSpo2Below?: number;
  departmentCode: string;
}

export interface DepartmentRef {
  code: string;
  name: string;
}

export interface TriageRuleSet {
  id: string;
  version: string;
  effectiveFrom: string;
  questions: TriageQuestion[];
  redFlagRules: TriageRedFlagRule[];
  departments: DepartmentRef[];
  symptomDepartmentMap: Record<string, string>;
}

export interface TriageVitalsInput {
  systolicBp?: number;
  diastolicBp?: number;
  heartRate?: number;
  respiratoryRate?: number;
  temperatureC?: number;
  spo2Percent?: number;
}

export interface TriageSubmitPayload {
  mode: TriageMode;
  ruleSetVersion: string;
  ageBand: "0-5" | "6-17" | "18-39" | "40-64" | "65+";
  sex: "female" | "male" | "other";
  chiefComplaintConcept: string;
  answers: Record<string, string[]>;
  optionalNote?: string;
  vitals?: TriageVitalsInput;
}

export interface TriageOverrideRecord {
  id: string;
  previousUrgency: UrgencyLevel;
  newUrgency: UrgencyLevel;
  previousDepartmentCode: string;
  newDepartmentCode: string;
  reason: string;
  overriddenBy: string;
  overriddenAt: string;
}

export interface TriageSessionResult {
  id: string;
  ruleSetVersion: string;
  mode: TriageMode;
  status: TriageSessionStatus;
  ageBand: string;
  sex: string;
  chiefComplaintConcept: string;
  selectedConcepts: string[];
  optionalNote?: string;
  suggestedUrgency: UrgencyLevel;
  finalUrgency: UrgencyLevel;
  suggestedDepartmentCode: string;
  suggestedDepartmentName: string;
  finalDepartmentCode: string;
  finalDepartmentName: string;
  decisionSource: TriageDecisionSource;
  matchedRules: Array<{ code: string; name: string; description: string }>;
  reasoningSummary: string;
  confidence?: number;
  flaggedForNurseReview: boolean;
  llmCalled: boolean;
  overrideHistory: TriageOverrideRecord[];
  createdAt: string;
  sourceMode: DataSourceMode;
}

export interface TriageOverridePayload {
  newUrgency: UrgencyLevel;
  newDepartmentCode: string;
  reason: string;
  overriddenBy?: string;
}
