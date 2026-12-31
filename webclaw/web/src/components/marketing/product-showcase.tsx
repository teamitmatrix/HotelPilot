"use client";

import Image from "next/image";
import { useEffect, useRef, useState } from "react";
import { cn } from "@/lib/utils";

const showcases = [
  {
    label: "Front desk",
    title: "Reservations at a Glance",
    description:
      "See arrivals, departures, room availability and upcoming reservations in one organized view.",
    src: "/marketing/reservations.png",
    alt: "HotelPilot front desk board showing room availability, occupancy status, and reservation actions",
    frameLabel: "Front desk",
  },
  {
    label: "Housekeeping",
    title: "Stay on Top of Hotel Operations",
    description:
      "Track room status, housekeeping activities and daily operational tasks.",
    src: "/marketing/operations.png",
    alt: "HotelPilot housekeeping board showing room status, cleaning tasks, and maintenance rooms",
    frameLabel: "Housekeeping",
  },
  {
    label: "Analytics",
    title: "Make Informed Business Decisions",
    description: "Turn hotel performance data into meaningful insights.",
    src: "/marketing/analytics.png",
    alt: "HotelPilot analytics dashboard showing RevPAR, ADR, occupancy, and room revenue",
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
      { threshold: 0.18, rootMargin: "0px 0px -8% 0px" },
    );

    observer.observe(node);
    return () => observer.disconnect();
  }, []);

  return { ref, inView };
}

function BrowserFrame({
  src,
  alt,
  frameLabel,
}: {
  src: string;
  alt: string;
  frameLabel: string;
}) {
  return (
    <figure className="overflow-hidden rounded-2xl border border-gold-100 bg-card shadow-[0_28px_70px_-32px_rgba(34,58,43,0.5)] dark:border-border">
      <div className="flex items-center gap-3 border-b border-forest-900/15 bg-forest-800 px-3 py-2.5 sm:px-4">
        <div className="flex items-center gap-1.5" aria-hidden="true">
          <span className="size-2.5 rounded-full bg-[#E7C7B8]" />
          <span className="size-2.5 rounded-full bg-[#C9A254]" />
          <span className="size-2.5 rounded-full bg-[#8FA58A]" />
        </div>
        <figcaption className="min-w-0 flex-1 truncate rounded-md bg-forest-950/35 px-3 py-1 text-[11px] tracking-wide text-ivory/85">
          HotelPilot · {frameLabel}
        </figcaption>
      </div>
      <Image
        src={src}
        alt={alt}
        width={1926}
        height={788}
        unoptimized
        className="h-auto w-full bg-ivory"
      />
    </figure>
  );
}

export function ProductShowcase() {
  return (
    <div className="space-y-16 lg:space-y-24">
      {showcases.map((showcase, index) => {
        const imageLeft = index % 2 === 0;
        return (
          <ShowcaseRow
            key={showcase.title}
            showcase={showcase}
            imageLeft={imageLeft}
          />
        );
      })}
    </div>
  );
}

function ShowcaseRow({
  showcase,
  imageLeft,
}: {
  showcase: (typeof showcases)[number];
  imageLeft: boolean;
}) {
  const { ref, inView } = useInView<HTMLDivElement>();

  return (
    <div
      ref={ref}
      className={cn(
        "grid items-center gap-8 lg:gap-12",
        imageLeft
          ? "lg:grid-cols-[minmax(0,1.22fr)_minmax(0,0.78fr)]"
          : "lg:grid-cols-[minmax(0,0.78fr)_minmax(0,1.22fr)]",
      )}
    >
      <div
        className={cn(
          "order-1 min-w-0",
          imageLeft ? "lg:order-2" : "lg:order-1",
        )}
      >
        <p className="text-xs font-medium uppercase tracking-[0.18em] text-gold-700 dark:text-gold-400">
          {showcase.label}
        </p>
        <h3 className="mt-3 text-2xl font-semibold tracking-tight text-forest-800 dark:text-ivory sm:text-3xl">
          {showcase.title}
        </h3>
        <p className="mt-3 max-w-md text-base leading-relaxed text-muted-foreground">
          {showcase.description}
        </p>
      </div>
      <div
        className={cn(
          "showcase-visual order-2 min-w-0",
          imageLeft ? "lg:order-1" : "lg:order-2",
          inView && "is-visible",
        )}
      >
        <BrowserFrame
          src={showcase.src}
          alt={showcase.alt}
          frameLabel={showcase.frameLabel}
        />
      </div>
    </div>
  );
}
