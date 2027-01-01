import type { VitalsInput, VitalsRecord } from "../types";

export interface VitalFlag {
  field: keyof VitalsInput;
  severity: "critical" | "warning";
  message: string;
}

export function calculateBmi(weightKg?: number, heightCm?: number): number | null {
  if (!weightKg || !heightCm || heightCm <= 0) return null;
  const meters = heightCm / 100;
  return Math.round((weightKg / (meters * meters)) * 10) / 10;
}

export function validateVitals(input: Partial<VitalsInput>): Record<string, string> {
  const errors: Record<string, string> = {};

  if (input.systolicBp === undefined || input.systolicBp < 40 || input.systolicBp > 300) {
    errors.systolicBp = "Enter systolic BP between 40 and 300 mmHg.";
  }
  if (input.diastolicBp === undefined || input.diastolicBp < 20 || input.diastolicBp > 200) {
    errors.diastolicBp = "Enter diastolic BP between 20 and 200 mmHg.";
  }
  if (
    input.systolicBp !== undefined &&
    input.diastolicBp !== undefined &&
    input.systolicBp <= input.diastolicBp
  ) {
    errors.systolicBp = "Systolic BP must be greater than diastolic BP.";
  }
  if (input.heartRate === undefined || input.heartRate < 20 || input.heartRate > 250) {
    errors.heartRate = "Enter heart rate between 20 and 250 bpm.";
  }
  if (
    input.respiratoryRate === undefined ||
    input.respiratoryRate < 4 ||
    input.respiratoryRate > 80
  ) {
    errors.respiratoryRate = "Enter respiratory rate between 4 and 80 breaths/min.";
  }
  if (input.temperatureC === undefined || input.temperatureC < 30 || input.temperatureC > 45) {
    errors.temperatureC = "Enter temperature between 30.0 and 45.0 °C.";
  }
  if (input.spo2Percent === undefined || input.spo2Percent < 50 || input.spo2Percent > 100) {
    errors.spo2Percent = "Enter SpO2 between 50 and 100%.";
  }
  if (input.weightKg !== undefined && (input.weightKg < 0.5 || input.weightKg > 350)) {
    errors.weightKg = "Enter weight between 0.5 and 350 kg.";
  }
  if (input.heightCm !== undefined && (input.heightCm < 30 || input.heightCm > 250)) {
    errors.heightCm = "Enter height between 30 and 250 cm.";
  }
  if (input.painScore !== undefined && (input.painScore < 0 || input.painScore > 10)) {
    errors.painScore = "Pain score must be between 0 and 10.";
  }

  return errors;
}

export function detectVitalFlags(vitals: Partial<VitalsInput | VitalsRecord>): VitalFlag[] {
  const flags: VitalFlag[] = [];

  if (typeof vitals.spo2Percent === "number" && vitals.spo2Percent < 90) {
    flags.push({
      field: "spo2Percent",
      severity: "critical",
      message: "Critical low oxygen saturation (SpO2 < 90%) — triggers Emergency red-flag rule.",
    });
  } else if (typeof vitals.spo2Percent === "number" && vitals.spo2Percent < 94) {
    flags.push({
      field: "spo2Percent",
      severity: "warning",
      message: "Borderline oxygen saturation (SpO2 90–93%). Monitor closely.",
    });
  }

  if (typeof vitals.temperatureC === "number" && vitals.temperatureC >= 39.5) {
    flags.push({
      field: "temperatureC",
      severity: "critical",
      message: "High fever (≥ 39.5 °C).",
    });
  } else if (typeof vitals.temperatureC === "number" && vitals.temperatureC >= 38.0) {
    flags.push({
      field: "temperatureC",
      severity: "warning",
      message: "Elevated temperature (fever).",
    });
  }

  if (
    (typeof vitals.systolicBp === "number" && vitals.systolicBp >= 180) ||
    (typeof vitals.diastolicBp === "number" && vitals.diastolicBp >= 120)
  ) {
    flags.push({
      field: "systolicBp",
      severity: "critical",
      message: "Hypertensive crisis range (≥ 180/120 mmHg).",
    });
  } else if (
    (typeof vitals.systolicBp === "number" && vitals.systolicBp >= 140) ||
    (typeof vitals.diastolicBp === "number" && vitals.diastolicBp >= 90)
  ) {
    flags.push({
      field: "systolicBp",
      severity: "warning",
      message: "Elevated blood pressure (≥ 140/90 mmHg).",
    });
  }

  if (typeof vitals.heartRate === "number" && (vitals.heartRate > 120 || vitals.heartRate < 50)) {
    flags.push({
      field: "heartRate",
      severity: "warning",
      message: "Abnormal heart rate (< 50 or > 120 bpm).",
    });
  }

  if (
    typeof vitals.respiratoryRate === "number" &&
    (vitals.respiratoryRate > 24 || vitals.respiratoryRate < 10)
  ) {
    flags.push({
      field: "respiratoryRate",
      severity: "warning",
      message: "Abnormal respiratory rate (< 10 or > 24 breaths/min).",
    });
  }

  return flags;
}

export function formatMinutesWaiting(isoTime: string): string {
  const diffMs = Date.now() - new Date(isoTime).getTime();
  const mins = Math.max(0, Math.floor(diffMs / 60_000));
  if (mins < 60) return `${mins} min`;
  const hrs = Math.floor(mins / 60);
  const rem = mins % 60;
  return `${hrs}h ${rem}m`;
}
