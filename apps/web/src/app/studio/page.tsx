import React, { Suspense } from "react";
import { TriageStudioClient } from "@/components/triage-studio";
import { Skeleton } from "@/components/ui-primitives";

export default function StudioPage() {
  return (
    <Suspense
      fallback={
        <div className="space-y-4">
          <Skeleton className="h-14 w-full" />
          <Skeleton className="h-[520px] w-full" />
        </div>
      }
    >
      <TriageStudioClient />
    </Suspense>
  );
}
