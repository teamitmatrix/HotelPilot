"use client";

import Link from "next/link";
import { useSyncExternalStore } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { useAuth } from "@/lib/auth";
import { postLoginPath } from "@/lib/auth-routing";
import { HeroDashboard } from "@/components/marketing/hero-dashboard";
import {
  DisconnectedTeamsIllustration,
  LimitedVisibilityIllustration,
  ScatteredOperationsIllustration,
} from "@/components/marketing/problem-illustrations";
import {
  AnalyticsMock,
  OperationsMock,
  ReservationsMock,
} from "@/components/marketing/product-mocks";
import {
  ArrowRight,
  BarChart3,
  BedDouble,
  Building2,
  CalendarDays,
  ChevronDown,
  Eye,
  Globe2,
  LayoutDashboard,
  MonitorSmartphone,
  Sparkles,
  Users,
  UsersRound,
} from "lucide-react";
import { BrandLogo } from "@/components/brand-logo";

const challenges = [
  {
    title: "Scattered Operations",
    description: "Too many tasks and tools to manage throughout the day.",
    illustration: ScatteredOperationsIllustration,
  },
  {
    title: "Limited Visibility",
    description:
      "Difficulty tracking occupancy, revenue and hotel performance.",
    illustration: LimitedVisibilityIllustration,
  },
  {
    title: "Disconnected Teams",
    description:
      "Important updates and tasks can get lost between departments.",
    illustration: DisconnectedTeamsIllustration,
  },
];

const features = [
  {
    icon: CalendarDays,
    title: "Reservation Management",
    description:
      "See arrivals, in-house guests, and upcoming stays on a 14-day board. Create bookings, assign rooms, and check guests in or out from the front desk.",
  },
  {
    icon: Globe2,
    title: "Channel Management",
    description:
      "Connect supported channels such as Booking.com and Agoda, then keep rates, availability, and incoming reservations aligned with the property. Available on plans that include the channel manager.",
  },
  {
    icon: Sparkles,
    title: "Housekeeping Management",
    description:
      "Track vacant clean, vacant dirty, occupied, and out-of-service rooms, assign cleaning work, and see which rooms are ready for the next arrival.",
  },
  {
    icon: Users,
    title: "Guest Management",
    description:
      "Keep guest profiles, stay history, preferences, and VIP or repeat-guest details in one record that the desk and management can share.",
  },
  {
    icon: BarChart3,
    title: "Reports and Analytics",
    description:
      "Review occupancy, average daily rate, RevPAR, reservations, and revenue from the hotel’s own reports, with Excel and PDF export where those reports provide it.",
  },
  {
    icon: Building2,
    title: "Multi-Property Management",
    description:
      "Owners with more than one hotel can switch properties, review a portfolio dashboard, and compare branch occupancy, ADR, RevPAR, and revenue. Available on plans that include multi-property management.",
  },
];

const showcases = [
  {
    title: "Reservations at a glance.",
    description:
      "The front desk board shows who is arriving, who is in house, and which rooms are assigned, so the team can work the day from one calendar.",
    mock: ReservationsMock,
  },
  {
    title: "Stay on top of hotel operations.",
    description:
      "Room status and housekeeping stay visible together, so supervisors can see which rooms are ready, which still need cleaning, and which are out of service.",
    mock: OperationsMock,
  },
  {
    title: "Make informed business decisions.",
    description:
      "Owners and managers can review occupancy, ADR, RevPAR, and revenue without rebuilding the same figures in a separate spreadsheet.",
    mock: AnalyticsMock,
  },
];

const steps = [
  {
    number: "01",
    title: "Receive Bookings",
    description:
      "Take reservations at the front desk, from the hotel’s public booking page, or from a connected channel, and keep each stay on the same board.",
  },
  {
    number: "02",
    title: "Manage Operations",
    description:
      "Assign rooms, update housekeeping, post folio charges, and let each department work from the same stay record through checkout.",
  },
  {
    number: "03",
    title: "Track Performance",
    description:
      "Review occupancy, rates, revenue, and operational reports so owners and managers can see how the hotel is running.",
  },
];

const roles = [
  {
    title: "Hotel Owners",
    description:
      "See how the property is performing, review portfolio figures when more than one hotel is in the group, and keep guest, room, and billing records in a private workspace.",
  },
  {
    title: "Hotel Managers",
    description:
      "Follow occupancy, arrivals, room readiness, and reports from one workspace, then coordinate the desk, housekeeping, and finance teams with the same information.",
  },
  {
    title: "Front Desk Teams",
    description:
      "Handle reservations, room assignment, check-in, check-out, and folio charges without leaving the desk board.",
  },
  {
    title: "Housekeeping Teams",
    description:
      "Work from a current room list, update cleaning status, and mark rooms ready so the front desk knows what can be sold or assigned.",
  },
];

const metrics = [
  {
    title: "Occupancy Rate",
    description: "See how many available rooms are sold across the selected dates.",
  },
  {
    title: "Average Daily Rate (ADR)",
    description: "Review room revenue against the rooms that were sold.",
  },
  {
    title: "Revenue per Available Room (RevPAR)",
    description: "Compare room revenue with the rooms the hotel had available.",
  },
  {
    title: "Reservations",
    description: "Follow bookings, arrivals, in-house stays, and cancellations.",
  },
  {
    title: "Revenue Performance",
    description: "Review room revenue and related finance reports for the property.",
  },
];

const reasons = [
  {
    icon: LayoutDashboard,
    title: "Centralized hotel operations",
    description:
      "Reservations, rooms, guests, housekeeping, and billing sit in one hotel workspace instead of separate tools.",
  },
  {
    icon: MonitorSmartphone,
    title: "Easy-to-use management interface",
    description:
      "The desk board, room board, and reports use the same clear layout, so staff can find the day’s work without a long setup.",
  },
  {
    icon: Eye,
    title: "Current operational visibility",
    description:
      "Front desk and housekeeping screens refresh as the team works, so room status and reservation changes stay current.",
  },
  {
    icon: BedDouble,
    title: "Flexible property management",
    description:
      "Each hotel can set its rooms, rates, staff roles, and daily workflow around the way that property actually operates.",
  },
  {
    icon: UsersRound,
    title: "Access across supported devices",
    description:
      "HotelPilot runs in the browser on desktop and supported mobile devices, including a mobile ops view for daily hotel work.",
  },
  {
    icon: Building2,
    title: "Multi-property architecture",
    description:
      "Operators with more than one hotel can manage branches, switch properties, and review portfolio performance from the same account.",
  },
];

const faqs = [
  {
    question: "What is HotelPilot?",
    answer:
      "HotelPilot is a hotel property management system. It gives each property a private workspace for reservations, rooms, guests, housekeeping, billing, and performance reports.",
  },
  {
    question: "Which types of hotels can use HotelPilot?",
    answer:
      "HotelPilot is built for independent hotels, boutique hotels, resorts, mid-sized hotels, and multi-property operators who want one place to run daily hotel work.",
  },
  {
    question: "Can I manage multiple hotel properties?",
    answer:
      "Yes. HotelPilot supports multi-property operators with branch management, a property switcher, a portfolio dashboard, and a multi-property report for occupancy, ADR, RevPAR, and revenue. Multi-property tools are included on plans that enable them.",
  },
  {
    question: "Does HotelPilot integrate with Booking.com and Agoda?",
    answer:
      "Yes. The channel manager supports Booking.com and Agoda, along with Airbnb and Expedia. A hotel connects those channels from its workspace, then can push rates and availability and receive reservations. Channel connections are available on plans that include the channel manager.",
  },
  {
    question: "Can I access HotelPilot from mobile devices?",
    answer:
      "Yes. HotelPilot runs in the browser, and staff can use the mobile ops view on supported phones and tablets for arrivals, departures, room status, and other daily hotel work.",
  },
  {
    question: "Can I manage housekeeping and front desk operations?",
    answer:
      "Yes. Front desk teams can manage reservations, room assignment, check-in, and check-out. Housekeeping teams can update room status and work from a cleaning task list.",
  },
  {
    question: "Does HotelPilot provide hotel performance reports?",
    answer:
      "Yes. HotelPilot includes analytics and operational reports for occupancy, ADR, RevPAR, reservations, revenue, night audit, and related hotel activity. Many reports can be exported to Excel or PDF. Advanced reporting is included on plans that enable reports.",
  },
  {
    question: "How can I request a demonstration?",
    answer:
      "HotelPilot does not publish a separate public demo-request form. Use Book a Demo or Register your hotel to create a property workspace. If your hotel is already set up, use Sign In.",
  },
];

function SectionHeading({
  eyebrow,
  title,
  description,
}: {
  eyebrow?: string;
  title: string;
  description?: string;
}) {
  return (
    <div className="mx-auto mb-10 max-w-3xl text-center md:mb-12">
      {eyebrow ? (
        <p className="mb-3 text-xs font-medium uppercase tracking-[0.18em] text-gold-700 dark:text-gold-400">
          {eyebrow}
        </p>
      ) : null}
      <h2 className="text-3xl font-bold tracking-tight text-forest-800 dark:text-ivory sm:text-4xl">
        {title}
      </h2>
      {description ? (
        <p className="mt-4 text-base leading-relaxed text-muted-foreground sm:text-lg">
          {description}
        </p>
      ) : null}
    </div>
  );
}

const emptySubscribe = () => () => {};

function useMounted() {
  return useSyncExternalStore(emptySubscribe, () => true, () => false);
}

export function LandingPage() {
  const { user, loading } = useAuth();
  const mounted = useMounted();

  // Keep the first client render aligned with the server markup.
  const signedIn = mounted && !loading && Boolean(user);

  return (
    <div className="min-h-screen bg-background">
      <nav className="sticky top-0 z-30 border-b bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/60">
        <div className="mx-auto flex min-h-16 max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <Link href="/" className="flex items-center gap-2">
            <BrandLogo variant="horizontal" className="h-9 sm:h-10" />
          </Link>
          <div className="flex items-center gap-2 sm:gap-3">
            {signedIn && user ? (
              <Link href={postLoginPath(user)}>
                <Button>
                  Go to Dashboard
                  <ArrowRight className="ml-2 h-4 w-4" />
                </Button>
              </Link>
            ) : (
              <>
                <Link href="/login">
                  <Button variant="ghost">Sign In</Button>
                </Link>
                <Link href="/register">
                  <Button>
                    Register your hotel
                    <ArrowRight className="ml-2 h-4 w-4" />
                  </Button>
                </Link>
              </>
            )}
          </div>
        </div>
      </nav>

      <section className="relative overflow-hidden border-b border-gold-100 dark:border-border">
        <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_top_right,rgba(201,162,84,0.12),transparent_52%),radial-gradient(ellipse_at_bottom_left,rgba(34,58,43,0.08),transparent_48%)]" />
        <div className="relative mx-auto grid max-w-7xl items-center gap-10 px-4 py-12 sm:px-6 sm:py-16 lg:grid-cols-[minmax(0,0.92fr)_minmax(0,1.08fr)] lg:gap-12 lg:py-20">
          <div className="hero-copy max-w-xl text-center lg:max-w-none lg:text-left">
            <p className="text-xs font-semibold uppercase tracking-[0.2em] text-gold-700 dark:text-gold-400">
              HOTEL MANAGEMENT, SIMPLIFIED
            </p>
            <h1 className="mt-4 text-4xl font-bold tracking-tight text-forest-800 dark:text-ivory sm:text-5xl lg:text-[3.35rem] lg:leading-[1.08]">
              Run Your Hotel Smarter. Deliver Better Stays.
            </h1>
            <p className="mx-auto mt-5 max-w-xl text-base leading-relaxed text-muted-foreground sm:text-lg lg:mx-0">
              Manage reservations, streamline daily operations, monitor
              performance, and keep your entire hotel team connected — all from
              one intelligent platform.
            </p>
            <div className="mt-8 flex flex-col items-center gap-3 sm:flex-row sm:justify-center lg:justify-start">
              {signedIn && user ? (
                <Link href={postLoginPath(user)}>
                  <Button size="lg">
                    Go to Dashboard
                    <ArrowRight className="ml-2 h-4 w-4" />
                  </Button>
                </Link>
              ) : (
                <>
                  <Link href="/register">
                    <Button size="lg">
                      Book a Demo
                      <ArrowRight className="ml-2 h-4 w-4" />
                    </Button>
                  </Link>
                  <Button variant="outline" size="lg" asChild>
                    <a href="#introduction">Explore HotelPilot</a>
                  </Button>
                </>
              )}
            </div>
            <p className="mt-5 text-sm font-medium tracking-wide text-forest-700 dark:text-forest-100">
              One platform. Complete visibility. Better hospitality.
            </p>
          </div>
          <HeroDashboard />
        </div>
      </section>

      <section
        id="introduction"
        className="scroll-mt-24 border-y border-gold-100 bg-muted/40 dark:border-border"
      >
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-20">
          <SectionHeading
            title="Everything Your Hotel Needs, Working Together."
            description="HotelPilot brings essential hotel operations into one connected workspace, helping your team stay organized and your management stay informed."
          />
          <p className="mx-auto max-w-3xl text-center text-sm leading-relaxed text-muted-foreground sm:text-base">
            Built for independent hotels, boutique hotels, resorts, mid-sized
            hotels, and multi-property operators.
          </p>
        </div>
      </section>

      <section
        id="challenges"
        className="scroll-mt-24 mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-20"
      >
        <SectionHeading
          title="Hotel Management Shouldn't Feel Complicated."
          description="Running a hotel involves dozens of moving parts. Disconnected systems, manual processes and scattered information make it harder to maintain efficiency."
        />
        <div className="grid gap-6 lg:grid-cols-3">
          {challenges.map((challenge) => {
            const Illustration = challenge.illustration;
            return (
              <article
                key={challenge.title}
                className="group flex h-full flex-col overflow-hidden rounded-2xl border border-gold-100 bg-ivory shadow-sm transition duration-300 ease-out hover:-translate-y-1 hover:border-gold-400/70 hover:shadow-lg dark:border-border dark:bg-card motion-reduce:transition-none motion-reduce:hover:translate-y-0"
              >
                <div className="relative aspect-[16/10] overflow-hidden border-b border-gold-100 bg-ivory dark:border-border">
                  <Illustration className="transition duration-500 ease-out group-hover:scale-[1.035] motion-reduce:transition-none motion-reduce:group-hover:scale-100" />
                </div>
                <div className="flex flex-1 flex-col px-5 py-5 sm:px-6 sm:py-6">
                  <h3 className="text-lg font-semibold text-forest-800 dark:text-ivory">
                    {challenge.title}
                  </h3>
                  <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
                    {challenge.description}
                  </p>
                </div>
              </article>
            );
          })}
        </div>
        <p className="mx-auto mt-10 max-w-3xl text-center text-base leading-relaxed text-forest-800 dark:text-ivory sm:mt-12 sm:text-lg">
          HotelPilot brings these operations together, giving your team a
          clearer, more organized way to work.
        </p>
      </section>

      <section
        id="features"
        className="scroll-mt-24 border-y border-gold-100 bg-muted/40 dark:border-border"
      >
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-20">
          <SectionHeading
            title="One Platform. Every Part of Your Hotel."
            description="From the front desk to the back office, HotelPilot gives you the tools to manage your property without constantly switching between systems."
          />
          <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
            {features.map((feature) => {
              const Icon = feature.icon;
              return (
                <Card key={feature.title} className="bg-card">
                  <CardContent className="pt-6">
                    <div className="mb-4 flex h-10 w-10 items-center justify-center rounded-lg bg-accent">
                      <Icon className="h-5 w-5 text-gold-700 dark:text-gold-400" />
                    </div>
                    <h3 className="mb-2 font-semibold text-forest-800 dark:text-ivory">
                      {feature.title}
                    </h3>
                    <p className="text-sm leading-relaxed text-muted-foreground">
                      {feature.description}
                    </p>
                  </CardContent>
                </Card>
              );
            })}
          </div>
        </div>
      </section>

      <section id="showcase" className="scroll-mt-24 mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-20">
        <SectionHeading title="A Clearer View of Your Entire Hotel." />
        <div className="space-y-16">
          {showcases.map((showcase, index) => {
            const Mock = showcase.mock;
            return (
              <div
                key={showcase.title}
                className="grid items-center gap-8 lg:grid-cols-2 lg:gap-12"
              >
                <div
                  className={
                    index % 2 === 1 ? "min-w-0 lg:order-2" : "min-w-0"
                  }
                >
                  <h3 className="text-2xl font-semibold tracking-tight text-forest-800 dark:text-ivory">
                    {showcase.title}
                  </h3>
                  <p className="mt-3 text-base leading-relaxed text-muted-foreground">
                    {showcase.description}
                  </p>
                </div>
                <div
                  className={
                    index % 2 === 1 ? "min-w-0 lg:order-1" : "min-w-0"
                  }
                >
                  <Mock />
                </div>
              </div>
            );
          })}
        </div>
      </section>

      <section className="border-y border-gold-100 bg-muted/40 dark:border-border">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-20">
          <SectionHeading title="From Reservation to Checkout, Everything Stays Connected." />
          <div className="grid gap-8 md:grid-cols-3">
            {steps.map((step) => (
              <div key={step.number}>
                <div className="mb-3 text-5xl font-bold text-gold-600/30 dark:text-gold-400/30">
                  {step.number}
                </div>
                <h3 className="mb-2 font-semibold text-forest-800 dark:text-ivory">
                  {step.title}
                </h3>
                <p className="text-sm leading-relaxed text-muted-foreground">
                  {step.description}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-20">
        <SectionHeading title="One Connected Workspace. Different Teams. Shared Visibility." />
        <div className="grid gap-6 md:grid-cols-2">
          {roles.map((role) => (
            <Card key={role.title} className="border-0 bg-muted/40 shadow-none">
              <CardContent className="pt-6">
                <h3 className="mb-2 font-semibold text-forest-800 dark:text-ivory">
                  {role.title}
                </h3>
                <p className="text-sm leading-relaxed text-muted-foreground">
                  {role.description}
                </p>
              </CardContent>
            </Card>
          ))}
        </div>
      </section>

      <section
        id="analytics"
        className="scroll-mt-24 border-y border-gold-100 bg-muted/40 dark:border-border"
      >
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-20">
          <SectionHeading
            title="Turn Hotel Data into Better Decisions."
            description="Understand your hotel's performance without spending hours compiling spreadsheets."
          />
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
            {metrics.map((metric) => (
              <Card key={metric.title} className="bg-card">
                <CardContent className="pt-6">
                  <h3 className="mb-2 text-sm font-semibold text-forest-800 dark:text-ivory">
                    {metric.title}
                  </h3>
                  <p className="text-sm leading-relaxed text-muted-foreground">
                    {metric.description}
                  </p>
                </CardContent>
              </Card>
            ))}
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-20">
        <SectionHeading title="Technology That Works Around the Way Hotels Operate." />
        <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
          {reasons.map((reason) => {
            const Icon = reason.icon;
            return (
              <Card key={reason.title} className="border-0 bg-muted/40 shadow-none">
                <CardContent className="pt-6">
                  <div className="mb-4 flex h-10 w-10 items-center justify-center rounded-lg bg-accent">
                    <Icon className="h-5 w-5 text-gold-700 dark:text-gold-400" />
                  </div>
                  <h3 className="mb-2 font-semibold text-forest-800 dark:text-ivory">
                    {reason.title}
                  </h3>
                  <p className="text-sm leading-relaxed text-muted-foreground">
                    {reason.description}
                  </p>
                </CardContent>
              </Card>
            );
          })}
        </div>
      </section>

      <section
        id="faq"
        className="scroll-mt-24 border-y border-gold-100 bg-muted/40 dark:border-border"
      >
        <div className="mx-auto max-w-3xl px-4 py-16 sm:px-6 sm:py-20">
          <SectionHeading title="Frequently asked questions" />
          <div className="space-y-3">
            {faqs.map((faq) => (
              <details
                key={faq.question}
                className="group rounded-xl border border-border bg-card px-4 py-3 sm:px-5 [&_summary::-webkit-details-marker]:hidden"
              >
                <summary className="flex cursor-pointer list-none items-center justify-between gap-4 text-left font-medium text-forest-800 dark:text-ivory">
                  <h3 className="text-base font-medium">{faq.question}</h3>
                  <ChevronDown className="h-4 w-4 shrink-0 text-muted-foreground transition-transform group-open:rotate-180" />
                </summary>
                <p className="mt-3 text-sm leading-relaxed text-muted-foreground">
                  {faq.answer}
                </p>
              </details>
            ))}
          </div>
        </div>
      </section>

      <section id="contact" className="scroll-mt-24 mx-auto max-w-6xl px-4 py-16 text-center sm:px-6 sm:py-20">
        <h2 className="text-3xl font-bold tracking-tight text-forest-800 dark:text-ivory sm:text-4xl">
          Ready to Transform the Way You Manage Your Hotel?
        </h2>
        <p className="mx-auto mt-4 max-w-2xl text-base leading-relaxed text-muted-foreground sm:text-lg">
          Bring your reservations, operations and hotel performance together
          with HotelPilot. Give your team the tools to work smarter and your
          guests the experience they deserve.
        </p>
        <div className="mt-8 flex flex-col items-center justify-center gap-3 sm:flex-row sm:gap-4">
          {signedIn && user ? (
            <Link href={postLoginPath(user)}>
              <Button size="lg">
                Go to Dashboard
                <ArrowRight className="ml-2 h-4 w-4" />
              </Button>
            </Link>
          ) : (
            <>
              <Link href="/register">
                <Button size="lg">
                  Book Your Demo
                  <ArrowRight className="ml-2 h-4 w-4" />
                </Button>
              </Link>
              <Button variant="outline" size="lg" asChild>
                <a href="#faq">Contact Our Team</a>
              </Button>
            </>
          )}
        </div>
      </section>

      <footer className="border-t">
        <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6">
          <div className="flex flex-col items-center justify-between gap-4 sm:flex-row">
            <div className="flex items-center gap-2">
              <BrandLogo variant="horizontal" className="h-8" />
              <span className="text-sm text-muted-foreground">
                Property management for independent hotels
              </span>
            </div>
            <div className="flex items-center gap-6 text-sm text-muted-foreground">
              <Link href="/login" className="hover:text-foreground transition-colors">
                Sign In
              </Link>
              <Link href="/register" className="hover:text-foreground transition-colors">
                Register
              </Link>
            </div>
          </div>
        </div>
      </footer>
    </div>
  );
}
