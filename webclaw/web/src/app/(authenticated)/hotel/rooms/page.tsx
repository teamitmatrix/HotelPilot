"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";

export default function LegacyRoomsRedirect() {
  const router = useRouter();
  useEffect(() => {
    router.replace("/app/hotel/inventory");
  }, [router]);
  return (
    <div className="flex min-h-[40vh] items-center justify-center">
      <div className="h-8 w-8 animate-spin rounded-full border-4 border-gold-600 border-t-transparent dark:border-gold-400 dark:border-t-transparent" />
    </div>
  );
}
