import { Suspense } from "react";
import { NurseVitalsPage } from "@/features/clinical/NurseVitalsPage";

export default function NurseVitalsRoutePage() {
  return (
    <Suspense
      fallback={
        <div className="p-8 text-center text-sm text-slate-500">
          Loading nurse vitals workspace...
        </div>
      }
    >
      <NurseVitalsPage />
    </Suspense>
  );
}
