import type {
  DepartmentRef,
  TriageRuleSet,
  TriageSessionResult,
  TriageSubmitPayload,
} from "./types";

/**
 * TEMPORARY synthetic seed/mock fallback matching SRS Section 4.8.
 * Used ONLY when the FastAPI backend triage endpoints are unreachable.
 * Production data lives in PostgreSQL (`triage_rule_sets`, `triage_questions`,
 * `triage_red_flag_rules`, `departments`).
 */
export const MOCK_DEPARTMENTS: DepartmentRef[] = [
  { code: "EMERGENCY", name: "Emergency Medicine" },
  { code: "GENERAL_OPD", name: "General Outpatient (OPD)" },
  { code: "CARDIOLOGY", name: "Cardiology" },
  { code: "PEDIATRICS", name: "Pediatrics" },
  { code: "OBGYN", name: "Obstetrics & Gynecology" },
  { code: "RESPIRATORY", name: "Pulmonology & Respiratory" },
  { code: "DERMATOLOGY", name: "Dermatology" },
];

export const MOCK_TRIAGE_RULE_SET: TriageRuleSet = {
  id: "synthetic-ruleset-v1",
  version: "v1.0-synthetic",
  effectiveFrom: "2026-12-01T00:00:00Z",
  departments: MOCK_DEPARTMENTS,
  symptomDepartmentMap: {
    chest_pain: "CARDIOLOGY",
    shortness_of_breath: "RESPIRATORY",
    cough: "RESPIRATORY",
    fever: "GENERAL_OPD",
    headache: "GENERAL_OPD",
    abdominal_pain: "GENERAL_OPD",
    skin_rash: "DERMATOLOGY",
    pregnancy_concern: "OBGYN",
    child_fever: "PEDIATRICS",
  },
  redFlagRules: [
    {
      id: "rf-1",
      code: "RF_CHEST_BREATH",
      name: "Chest pain with shortness of breath",
      description:
        "Combined chest pain and breathing difficulty requires immediate emergency evaluation.",
      requiredConcepts: ["chest_pain", "shortness_of_breath"],
      departmentCode: "EMERGENCY",
    },
    {
      id: "rf-2",
      code: "RF_LOW_SPO2",
      name: "Critical low oxygen saturation (SpO2 < 90%)",
      description: "Measured oxygen saturation below 90% indicates severe hypoxia risk.",
      requiredConcepts: [],
      minSpo2Below: 90,
      departmentCode: "EMERGENCY",
    },
    {
      id: "rf-3",
      code: "RF_CONSCIOUSNESS",
      name: "Altered consciousness or fainting",
      description: "Loss of consciousness, confusion, or inability to wake is an emergency.",
      requiredConcepts: ["altered_consciousness"],
      departmentCode: "EMERGENCY",
    },
    {
      id: "rf-4",
      code: "RF_STROKE_SIGNS",
      name: "Sudden weakness or slurred speech",
      description: "New focal neurological signs require urgent stroke pathway assessment.",
      requiredConcepts: ["sudden_weakness_speech"],
      departmentCode: "EMERGENCY",
    },
    {
      id: "rf-5",
      code: "RF_SEVERE_BLEEDING",
      name: "Heavy uncontrolled bleeding",
      description: "Active severe bleeding requires immediate stabilization.",
      requiredConcepts: ["severe_bleeding"],
      departmentCode: "EMERGENCY",
    },
  ],
  questions: [
    {
      id: "q-chief",
      code: "chief_complaint",
      prompt: "What is the main reason for this visit?",
      helpText: "Select the single symptom that bothers you most right now.",
      category: "chief_complaint",
      inputType: "single_select",
      required: true,
      displayOrder: 1,
      options: [
        { value: "chest_pain", conceptKey: "chest_pain", label: "Chest pain or pressure" },
        {
          value: "shortness_of_breath",
          conceptKey: "shortness_of_breath",
          label: "Shortness of breath",
        },
        { value: "fever", conceptKey: "fever", label: "Fever or chills" },
        { value: "cough", conceptKey: "cough", label: "Cough" },
        { value: "headache", conceptKey: "headache", label: "Headache or dizziness" },
        {
          value: "abdominal_pain",
          conceptKey: "abdominal_pain",
          label: "Stomach or abdominal pain",
        },
        { value: "skin_rash", conceptKey: "skin_rash", label: "Skin rash or itching" },
        {
          value: "pregnancy_concern",
          conceptKey: "pregnancy_concern",
          label: "Pregnancy-related concern",
        },
        {
          value: "child_fever",
          conceptKey: "child_fever",
          label: "Child illness / fever",
        },
      ],
    },
    {
      id: "q-associated",
      code: "associated_symptoms",
      prompt: "Are any of these additional symptoms present?",
      helpText: "Tap all that apply. Leave blank if none apply.",
      category: "symptoms",
      inputType: "multi_select",
      required: false,
      displayOrder: 2,
      options: [
        {
          value: "shortness_of_breath",
          conceptKey: "shortness_of_breath",
          label: "Difficulty breathing",
        },
        { value: "chest_pain", conceptKey: "chest_pain", label: "Chest tightness or pain" },
        { value: "vomiting", conceptKey: "vomiting", label: "Persistent vomiting" },
        { value: "sore_throat", conceptKey: "sore_throat", label: "Sore throat" },
        { value: "fatigue", conceptKey: "fatigue", label: "Severe weakness / fatigue" },
        { value: "diarrhea", conceptKey: "diarrhea", label: "Watery diarrhea" },
      ],
    },
    {
      id: "q-danger",
      code: "danger_signs",
      prompt: "Do any urgent warning signs apply right now?",
      helpText: "These screen for conditions needing immediate emergency care.",
      category: "risk_factor",
      inputType: "multi_select",
      required: false,
      displayOrder: 3,
      options: [
        {
          value: "altered_consciousness",
          conceptKey: "altered_consciousness",
          label: "Confusion, fainting, or difficulty staying awake",
        },
        {
          value: "sudden_weakness_speech",
          conceptKey: "sudden_weakness_speech",
          label: "Sudden weakness on one side or slurred speech",
        },
        {
          value: "severe_bleeding",
          conceptKey: "severe_bleeding",
          label: "Heavy or uncontrolled bleeding",
        },
        {
          value: "pregnant_high_risk",
          conceptKey: "pregnant_high_risk",
          label: "Currently pregnant with pain or bleeding",
        },
      ],
    },
    {
      id: "q-duration",
      code: "symptom_duration",
      prompt: "How long have these symptoms lasted?",
      category: "duration",
      inputType: "single_select",
      required: true,
      displayOrder: 4,
      options: [
        { value: "hours", conceptKey: "onset_acute_hours", label: "Less than 24 hours" },
        { value: "days_1_3", conceptKey: "duration_1_3_days", label: "1 to 3 days" },
        { value: "days_4_7", conceptKey: "duration_4_7_days", label: "4 to 7 days" },
        { value: "weeks", conceptKey: "duration_chronic", label: "More than 1 week" },
      ],
    },
    {
      id: "q-severity",
      code: "severity_level",
      prompt: "How severe do the symptoms feel overall?",
      category: "severity",
      inputType: "single_select",
      required: true,
      displayOrder: 5,
      options: [
        {
          value: "mild",
          conceptKey: "severity_mild",
          label: "Mild",
          description: "Noticeable, still able to do normal daily activities.",
        },
        {
          value: "moderate",
          conceptKey: "severity_moderate",
          label: "Moderate",
          description: "Interferes with work, sleep, or eating.",
        },
        {
          value: "severe",
          conceptKey: "severity_severe",
          label: "Severe",
          description: "Hard to rest, move, or perform basic tasks.",
        },
      ],
    },
  ],
};

function departmentName(code: string): string {
  return MOCK_DEPARTMENTS.find((d) => d.code === code)?.name ?? code;
}

/**
 * Local mock implementation of the SRS 4.8 hybrid safety-first triage pipeline:
 * Layer 1: Deterministic red-flag rules (cannot be downgraded by LLM)
 * Layer 2: Mock LLM suggestion (strict structured payload, no PII)
 * Layer 3: Conservative fallback (Same-day + nurse review flag)
 */
export function evaluateTriageLocally(
  payload: TriageSubmitPayload,
  ruleSet: TriageRuleSet = MOCK_TRIAGE_RULE_SET,
): TriageSessionResult {
  const conceptSet = new Set<string>([payload.chiefComplaintConcept]);
  Object.values(payload.answers).forEach((values) => {
    values.forEach((v) => conceptSet.add(v));
  });

  const matchedRules = ruleSet.redFlagRules
    .filter((rule) => {
      const conceptsOk =
        rule.requiredConcepts.length > 0 &&
        rule.requiredConcepts.every((concept) => conceptSet.has(concept));
      const spo2Ok =
        typeof rule.minSpo2Below === "number" &&
        typeof payload.vitals?.spo2Percent === "number" &&
        payload.vitals.spo2Percent < rule.minSpo2Below;
      return conceptsOk || spo2Ok;
    })
    .map(({ code, name, description }) => ({ code, name, description }));

  const now = new Date().toISOString();
  const id = `ts-mock-${Math.random().toString(36).slice(2, 10)}`;

  if (matchedRules.length > 0) {
    return {
      id,
      ruleSetVersion: ruleSet.version,
      mode: payload.mode,
      status: "completed",
      ageBand: payload.ageBand,
      sex: payload.sex,
      chiefComplaintConcept: payload.chiefComplaintConcept,
      selectedConcepts: Array.from(conceptSet),
      optionalNote: payload.optionalNote,
      suggestedUrgency: "emergency",
      finalUrgency: "emergency",
      suggestedDepartmentCode: "EMERGENCY",
      suggestedDepartmentName: departmentName("EMERGENCY"),
      finalDepartmentCode: "EMERGENCY",
      finalDepartmentName: departmentName("EMERGENCY"),
      decisionSource: "red_flag_rule",
      matchedRules,
      reasoningSummary: `Matched deterministic red-flag rule(s): ${matchedRules
        .map((r) => r.name)
        .join("; ")}. The LLM was bypassed and cannot downgrade this result.`,
      flaggedForNurseReview: true,
      llmCalled: false,
      overrideHistory: [],
      createdAt: now,
      sourceMode: "mock",
    };
  }

  const mappedDept =
    payload.ageBand === "0-5"
      ? "PEDIATRICS"
      : (ruleSet.symptomDepartmentMap[payload.chiefComplaintConcept] ?? "GENERAL_OPD");

  const isSevere = conceptSet.has("severity_severe");
  const isModerate = conceptSet.has("severity_moderate");
  const isHighRiskAge = payload.ageBand === "0-5" || payload.ageBand === "65+";
  const highFever =
    typeof payload.vitals?.temperatureC === "number" && payload.vitals.temperatureC >= 38.5;
  const highRiskPregnancy = conceptSet.has("pregnant_high_risk");

  if (highRiskPregnancy) {
    return {
      id,
      ruleSetVersion: ruleSet.version,
      mode: payload.mode,
      status: "completed",
      ageBand: payload.ageBand,
      sex: payload.sex,
      chiefComplaintConcept: payload.chiefComplaintConcept,
      selectedConcepts: Array.from(conceptSet),
      optionalNote: payload.optionalNote,
      suggestedUrgency: "same_day",
      finalUrgency: "same_day",
      suggestedDepartmentCode: "OBGYN",
      suggestedDepartmentName: departmentName("OBGYN"),
      finalDepartmentCode: "OBGYN",
      finalDepartmentName: departmentName("OBGYN"),
      decisionSource: "conservative_fallback",
      matchedRules: [],
      reasoningSummary:
        "No hard red-flag rule matched, but pregnancy-related warning signs triggered a conservative Same-day recommendation flagged for immediate nurse review.",
      flaggedForNurseReview: true,
      llmCalled: true,
      overrideHistory: [],
      createdAt: now,
      sourceMode: "mock",
    };
  }

  const urgency =
    isSevere || highFever || (isModerate && (isHighRiskAge || conceptSet.has("onset_acute_hours")))
      ? "same_day"
      : "routine";

  return {
    id,
    ruleSetVersion: ruleSet.version,
    mode: payload.mode,
    status: "completed",
    ageBand: payload.ageBand,
    sex: payload.sex,
    chiefComplaintConcept: payload.chiefComplaintConcept,
    selectedConcepts: Array.from(conceptSet),
    optionalNote: payload.optionalNote,
    suggestedUrgency: urgency,
    finalUrgency: urgency,
    suggestedDepartmentCode: mappedDept,
    suggestedDepartmentName: departmentName(mappedDept),
    finalDepartmentCode: mappedDept,
    finalDepartmentName: departmentName(mappedDept),
    decisionSource: "llm_suggestion",
    matchedRules: [],
    reasoningSummary:
      urgency === "same_day"
        ? `Mock LLM assessment (no PII sent) suggests Same-day review in ${departmentName(mappedDept)} based on reported symptom severity, duration, or elevated temperature.`
        : `Mock LLM assessment (no PII sent) suggests a Routine appointment in ${departmentName(mappedDept)}. No red-flag criteria were triggered.`,
    confidence: urgency === "same_day" ? 0.78 : 0.86,
    flaggedForNurseReview: urgency === "same_day",
    llmCalled: true,
    overrideHistory: [],
    createdAt: now,
    sourceMode: "mock",
  };
}
