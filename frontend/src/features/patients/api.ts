export type NewPatient = Record<string, string>;

// TEMPORARY mock. Replace with: apiFetch("/api/v1/patients", { method: "POST", ... })
export async function registerPatient(patient: NewPatient) {
  void patient;
  return { mrn: `MOCK-${Date.now().toString().slice(-6)}` };
}
