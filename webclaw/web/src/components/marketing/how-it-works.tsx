"use client";

import Image from "next/image";
import { useEffect, useRef, useState } from "react";
import { cn } from "@/lib/utils";

const steps = [
  {
    number: "01",
    title: "Receive Bookings",
    description: "Bring reservations into your centralized management workflow.",
    src: "/marketing/how-bookings.png",
    alt: "HotelPilot front desk board used to receive and manage reservations",
    width: 1056,
    height: 660,
    frameLabel: "Front desk",
  },
  {
    number: "02",
    title: "Manage Operations",
    description:
      "Coordinate rooms, guests, housekeeping and front desk activities.",
    src: "/marketing/how-operations.png",
    alt: "HotelPilot housekeeping board used to coordinate rooms and daily operations",
    width: 1056,
    height: 660,
    frameLabel: "Housekeeping",
  },
  {
    number: "03",
    title: "Track Performance",
    description: "Monitor reports and understand how your property is performing.",
    src: "/marketing/how-performance.png",
    alt: "HotelPilot analytics view showing RevPAR, ADR, occupancy, and room revenue",
    width: 1146,
    height: 716,
    frameLabel: "Analytics",
  },
] as const;

function useInView<T extends HTMLElement>() {
  const ref = useRef<T | null>(null);
  const [inView, setInView] = useState(false);

  useEffect(() => {
    const node = ref.current;
    if (!node) return;

    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setInView(true);
          observer.disconnect();
        }
      },
      { threshold: 0.2, rootMargin: "0px 0px -10% 0px" },
    );

    observer.observe(node);
    return () => observer.disconnect();
  }, []);

  return { ref, inView };
}

export function HowItWorks() {
  const { ref, inView } = useInView<HTMLOListElement>();

  return (
    <ol
      ref={ref}
      className={cn("how-flow relative grid gap-10 lg:grid-cols-3 lg:gap-8", inView && "is-visible")}
    >
      <div
        aria-hidden="true"
        className="how-connector-x pointer-events-none absolute top-5 hidden h-px bg-gold-400/70 lg:block"
      />
      <div
        aria-hidden="true"
        className="how-connector-y pointer-events-none absolute top-5 bottom-8 left-[1.35rem] w-px bg-gold-400/70 lg:hidden"
      />

      {steps.map((step, index) => (
        <li
          key={step.number}
          className="how-step relative grid grid-cols-[2.75rem_minmax(0,1fr)] gap-x-4 lg:flex lg:flex-col lg:items-center lg:text-center"
          style={{ transitionDelay: `${index * 0.12}s` }}
        >
          <div className="relative z-10 flex h-11 w-11 items-center justify-center rounded-full border border-gold-400/70 bg-ivory text-sm font-semibold tracking-wide text-forest-800 shadow-sm dark:border-gold-400/50 dark:bg-card dark:text-ivory lg:mb-6">
            {step.number}
          </div>

          <div className="min-w-0 lg:w-full">
            <figure className="overflow-hidden rounded-2xl border border-gold-100 bg-card shadow-[0_22px_50px_-30px_rgba(34,58,43,0.45)] dark:border-border">
              <div className="flex items-center gap-2 border-b border-forest-900/15 bg-forest-800 px-3 py-2">
                <div className="flex items-center gap-1" aria-hidden="true">
                  <span className="size-2 rounded-full bg-[#E7C7B8]" />
                  <span className="size-2 rounded-full bg-[#C9A254]" />
                  <span className="size-2 rounded-full bg-[#8FA58A]" />
                </div>
                <figcaption className="min-w-0 flex-1 truncate rounded-md bg-forest-950/35 px-2.5 py-0.5 text-[10px] tracking-wide text-ivory/85">
                  HotelPilot · {step.frameLabel}
                </figcaption>
              </div>
              <div className="relative aspect-[16/10] bg-ivory">
                <Image
                  src={step.src}
                  alt={step.alt}
                  width={step.width}
                  height={step.height}
                  unoptimized
                  className="h-full w-full object-cover object-left-top"
                />
              </div>
            </figure>

            <p className="mt-5 text-xs font-medium uppercase tracking-[0.18em] text-gold-700 dark:text-gold-400">
              Step {step.number}
            </p>
            <h3 className="mt-2 text-xl font-semibold tracking-tight text-forest-800 dark:text-ivory">
              {step.title}
            </h3>
            <p className="mt-2 text-sm leading-relaxed text-muted-foreground lg:mx-auto lg:max-w-xs">
              {step.description}
            </p>
          </div>
        </li>
      ))}
    </ol>
  );
}
