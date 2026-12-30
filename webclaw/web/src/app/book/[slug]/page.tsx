"use client";

import { FormEvent, use, useEffect, useState } from "react";
import {
  createPublicBooking,
  getPublicHotel,
  searchPublicAvailability,
} from "@/lib/booking-engine-api";
import { BrandLogo } from "@/components/brand-logo";
import { Loader2 } from "lucide-react";

function todayIso() {
  return new Date().toISOString().slice(0, 10);
}

function addDays(iso: string, days: number) {
  const d = new Date(`${iso}T12:00:00`);
  d.setDate(d.getDate() + days);
  return d.toISOString().slice(0, 10);
}

function money(amount: string | number, currency = "USD") {
  const n = Number(amount);
  if (Number.isNaN(n)) return String(amount);
  try {
    return new Intl.NumberFormat(undefined, {
      style: "currency",
      currency: currency.toUpperCase(),
    }).format(n);
  } catch {
    return `${n} ${currency}`;
  }
}

const inputClass =
  "mt-1 w-full rounded-lg border border-gold-100 bg-background px-3 py-2 text-sm text-foreground outline-none focus:border-gold-600 focus:ring-2 focus:ring-gold-400/30 dark:border-border";

export default function PublicBookingPage({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = use(params);
  const [hotel, setHotel] = useState<Record<string, unknown> | null>(null);
  const [hotelError, setHotelError] = useState(false);
  const [hotelLoading, setHotelLoading] = useState(true);

  const [checkIn, setCheckIn] = useState(todayIso);
  const [checkOut, setCheckOut] = useState(addDays(todayIso(), 1));
  const [adults, setAdults] = useState(2);
  const [children, setChildren] = useState(0);
  const [promo, setPromo] = useState("");
  const [offers, setOffers] = useState<Record<string, unknown>[]>([]);
  const [searching, setSearching] = useState(false);
  const [searched, setSearched] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [selectedType, setSelectedType] = useState("");
  const [guest, setGuest] = useState({
    first_name: "",
    last_name: "",
    email: "",
    phone: "",
    company_name: "",
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [confirmation, setConfirmation] = useState<Record<string, unknown> | null>(null);

  useEffect(() => {
    let cancelled = false;
    setHotelLoading(true);
    getPublicHotel(slug)
      .then((data) => {
        if (!cancelled) setHotel(data);
      })
      .catch(() => {
        if (!cancelled) setHotelError(true);
      })
      .finally(() => {
        if (!cancelled) setHotelLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [slug]);

  const currency = String(hotel?.currency || "USD");
  const selected = offers.find((o) => String(o.room_type_id) === selectedType);

  async function onSearch(e: FormEvent) {
    e.preventDefault();
    setSearching(true);
    setSearchError(null);
    setConfirmation(null);
    setSelectedType("");
    setSearched(true);
    try {
      const data = await searchPublicAvailability(slug, {
        check_in: checkIn,
        check_out: checkOut,
        adults,
        children,
        promo_code: promo || undefined,
      });
      setOffers(Array.isArray(data.offers) ? data.offers : []);
    } catch (err) {
      setOffers([]);
      setSearchError(err instanceof Error ? err.message : "Could not search");
    } finally {
      setSearching(false);
    }
  }

  async function onBook(e: FormEvent) {
    e.preventDefault();
    if (!selectedType) {
      setError("Select a room type");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const result = await createPublicBooking(slug, {
        check_in: checkIn,
        check_out: checkOut,
        room_type_id: selectedType,
        adults,
        children,
        promo_code: promo || undefined,
        ...guest,
      });
      setConfirmation(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Booking failed");
    } finally {
      setBusy(false);
    }
  }

  if (hotelLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background">
        <Loader2 className="h-7 w-7 animate-spin text-gold-600 dark:text-gold-400" />
      </div>
    );
  }

  if (hotelError || !hotel) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background p-6">
        <div className="max-w-md rounded-2xl border border-gold-100 bg-card p-8 shadow-sm dark:border-border">
          <h1 className="text-xl font-semibold text-forest-800 dark:text-ivory">Booking unavailable</h1>
          <p className="mt-2 text-sm text-forest-700 dark:text-gold-100">
            This booking page was not found or has been disabled.
          </p>
        </div>
      </div>
    );
  }

  if (confirmation) {
    return (
      <div className="min-h-screen bg-gradient-to-b from-forest-50 to-background px-4 py-16 dark:from-forest-900 dark:to-forest-950">
        <div className="mx-auto max-w-lg rounded-2xl border border-gold-100 bg-card p-8 shadow-sm dark:border-border">
          <p className="text-sm font-medium uppercase tracking-wide text-forest-800 dark:text-gold-400">Confirmed</p>
          <h1 className="mt-2 text-2xl font-semibold text-forest-800 dark:text-ivory">You&apos;re booked</h1>
          <p className="mt-2 text-forest-700 dark:text-gold-100">
            {String(confirmation.hotel_name)} · {String(confirmation.room_type)}
          </p>
          <dl className="mt-6 space-y-2 text-sm">
            <div className="flex justify-between">
              <dt className="text-forest-700 dark:text-gold-100">Check-in</dt>
              <dd>{String(confirmation.check_in)}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-forest-700 dark:text-gold-100">Check-out</dt>
              <dd>{String(confirmation.check_out)}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-forest-700 dark:text-gold-100">Total</dt>
              <dd className="font-medium text-gold-700 dark:text-gold-400">
                {money(String(confirmation.total || confirmation.rate), currency)}
              </dd>
            </div>
          </dl>
          {confirmation.guest_portal_path ? (
            <a
              href={String(confirmation.guest_portal_path)}
              className="mt-8 inline-flex w-full items-center justify-center rounded-xl bg-forest-800 px-4 py-3 text-sm font-medium text-ivory hover:bg-forest-900"
            >
              Open guest portal
            </a>
          ) : null}
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[radial-gradient(ellipse_at_top,_var(--tw-gradient-stops))] from-gold-100 via-background to-forest-50 text-foreground dark:from-forest-900 dark:via-forest-950 dark:to-forest-950">
      <div className="mx-auto max-w-3xl px-4 py-10 sm:py-16">
        <header className="mb-8">
          <BrandLogo variant="stacked" className="mb-6 h-20" />
          <p className="text-sm font-medium uppercase tracking-[0.2em] text-gold-700 dark:text-gold-400">
            Direct booking
          </p>
          <h1 className="mt-2 text-3xl font-semibold tracking-tight text-forest-800 dark:text-ivory sm:text-4xl">
            {String(hotel.headline || hotel.name)}
          </h1>
          <p className="mt-3 max-w-xl text-forest-700 dark:text-gold-100">
            {String(hotel.intro || "Reserve commission-free on the hotel website.")}
          </p>
          {hotel.address ? (
            <p className="mt-2 text-sm text-forest-700/80 dark:text-gold-100/80">{String(hotel.address)}</p>
          ) : null}
        </header>

        <form
          onSubmit={onSearch}
          className="rounded-2xl border border-gold-100 bg-card/90 p-5 shadow-sm backdrop-blur dark:border-border"
        >
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            <label className="text-xs font-medium text-forest-700 dark:text-gold-100">
              Check-in
              <input
                type="date"
                required
                value={checkIn}
                onChange={(e) => setCheckIn(e.target.value)}
                className={inputClass}
              />
            </label>
            <label className="text-xs font-medium text-forest-700 dark:text-gold-100">
              Check-out
              <input
                type="date"
                required
                value={checkOut}
                onChange={(e) => setCheckOut(e.target.value)}
                className={inputClass}
              />
            </label>
            <label className="text-xs font-medium text-forest-700 dark:text-gold-100">
              Adults
              <input
                type="number"
                min={1}
                max={12}
                value={adults}
                onChange={(e) => setAdults(Number(e.target.value) || 1)}
                className={inputClass}
              />
            </label>
            <label className="text-xs font-medium text-forest-700 dark:text-gold-100">
              Children
              <input
                type="number"
                min={0}
                max={12}
                value={children}
                onChange={(e) => setChildren(Number(e.target.value) || 0)}
                className={inputClass}
              />
            </label>
            <label className="text-xs font-medium text-forest-700 dark:text-gold-100">
              Promo code
              <input
                value={promo}
                onChange={(e) => setPromo(e.target.value.toUpperCase())}
                placeholder="Optional"
                className={`${inputClass} uppercase`}
              />
            </label>
          </div>
          <button
            type="submit"
            className="mt-4 w-full rounded-xl bg-forest-800 px-4 py-3 text-sm font-medium text-ivory hover:bg-forest-900 sm:w-auto"
          >
            Check availability
          </button>
        </form>

        {searched ? (
          <div className="mt-6 space-y-4">
            {searching ? (
              <div className="flex justify-center py-12">
                <Loader2 className="h-6 w-6 animate-spin text-gold-600 dark:text-gold-400" />
              </div>
            ) : searchError ? (
              <p className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-700">{searchError}</p>
            ) : offers.length === 0 ? (
              <p className="rounded-xl border border-gold-100 bg-card px-4 py-6 text-center text-sm text-forest-700 dark:border-border dark:text-gold-100">
                No rooms available for these dates.
              </p>
            ) : (
              offers.map((o) => (
                <button
                  key={String(o.room_type_id)}
                  type="button"
                  onClick={() => setSelectedType(String(o.room_type_id))}
                  className={`w-full rounded-2xl border bg-card p-5 text-left shadow-sm transition ${
                    selectedType === o.room_type_id
                      ? "border-gold-600 ring-2 ring-gold-400/40"
                      : "border-gold-100 hover:border-gold-600/50 dark:border-border"
                  }`}
                >
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <h2 className="text-lg font-semibold text-forest-800 dark:text-ivory">{String(o.name)}</h2>
                      {o.description ? (
                        <p className="mt-1 text-sm text-forest-700 dark:text-gold-100">{String(o.description)}</p>
                      ) : null}
                      <p className="mt-2 text-xs text-forest-700/80 dark:text-gold-100/80">
                        {String(o.available)} left · {String(o.nights)} night(s)
                      </p>
                    </div>
                    <div className="text-right">
                      <div className="text-xl font-semibold tabular-nums text-gold-700 dark:text-gold-400">
                        {money(String(o.total), currency)}
                      </div>
                      <div className="text-xs text-forest-700 dark:text-gold-100">
                        avg {money(String(o.avg_nightly), currency)}/night
                      </div>
                      {Number(o.discount) > 0 ? (
                        <div className="text-xs text-forest-800 dark:text-gold-400">
                          −{money(String(o.discount), currency)} promo
                        </div>
                      ) : null}
                    </div>
                  </div>
                </button>
              ))
            )}
          </div>
        ) : null}

        {selected ? (
          <form
            onSubmit={onBook}
            className="mt-6 space-y-3 rounded-2xl border border-gold-100 bg-card p-5 shadow-sm dark:border-border"
          >
            <h2 className="text-base font-semibold text-forest-800 dark:text-ivory">Guest details</h2>
            <div className="grid gap-3 sm:grid-cols-2">
              <input
                required
                placeholder="First name"
                value={guest.first_name}
                onChange={(e) => setGuest({ ...guest, first_name: e.target.value })}
                className={inputClass.replace("mt-1 ", "")}
              />
              <input
                required
                placeholder="Last name"
                value={guest.last_name}
                onChange={(e) => setGuest({ ...guest, last_name: e.target.value })}
                className={inputClass.replace("mt-1 ", "")}
              />
              <input
                type="email"
                placeholder="Email"
                value={guest.email}
                onChange={(e) => setGuest({ ...guest, email: e.target.value })}
                className={inputClass.replace("mt-1 ", "")}
              />
              <input
                placeholder="Phone"
                value={guest.phone}
                onChange={(e) => setGuest({ ...guest, phone: e.target.value })}
                className={inputClass.replace("mt-1 ", "")}
              />
              <input
                placeholder="Company (optional)"
                value={guest.company_name}
                onChange={(e) => setGuest({ ...guest, company_name: e.target.value })}
                className={`${inputClass.replace("mt-1 ", "")} sm:col-span-2`}
              />
            </div>
            {error ? <p className="text-sm text-red-600">{error}</p> : null}
            <button
              type="submit"
              disabled={busy}
              className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-gold-600 px-4 py-3 text-sm font-medium text-ivory hover:bg-gold-700 disabled:opacity-60"
            >
              {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
              Book {String(selected.name)} · {money(String(selected.total), currency)}
            </button>
          </form>
        ) : null}
      </div>
    </div>
  );
}
