"use client";

import { useEffect } from "react";
import { useRouter, useSearchParams } from "next/navigation";

/** Legacy SuperAdmin plans route → /subscriptions */
export default function PlansRedirect() {
  const router = useRouter();
  const searchParams = useSearchParams();

  useEffect(() => {
    const qs = searchParams.toString();
    router.replace(qs ? `/subscriptions?${qs}` : "/subscriptions");
  }, [router, searchParams]);

  return (
    <div className="flex min-h-[40vh] items-center justify-center gap-3 text-sm text-muted-foreground">
      <div className="h-5 w-5 animate-spin rounded-full border-2 border-primary border-t-transparent" />
      Redirecting to Subscriptions…
    </div>
  );
}
