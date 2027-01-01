// TEMPORARY mock data. Replace with API calls; nothing here is saved.
export const permissions = ["patient.read", "visit.write", "lab_result.enter"];
export const initialRoles = [
  { name: "Doctor", permissions: ["patient.read", "visit.write"] },
  { name: "Lab technician", permissions: ["lab_result.enter"] },
];
export const doctors = ["Dr. Hana (sample)", "Dr. Dawit (sample)"];
