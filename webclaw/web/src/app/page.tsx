import type { Metadata } from "next";
import { LandingPage } from "@/components/marketing/landing-page";

export const metadata: Metadata = {
  title: "HotelPilot — Complete Hotel Management, Made Simple.",
  description:
    "Manage reservations, streamline daily operations, monitor performance, and keep your entire hotel team connected — all from one intelligent platform.",
};

export default function HomePage() {
  return <LandingPage />;
}
