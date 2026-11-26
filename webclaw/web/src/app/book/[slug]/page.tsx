"use client";

import { FormEvent, use, useEffect, useState } from "react";
import {
  createPublicBooking,
  getPublicHotel,
  searchPublicAvailability,
} from "@/lib/booking-engine-api";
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
      <div className="flex min-h-screen items-center justify-center bg-stone-100">
        <Loader2 className="h-7 w-7 animate-spin text-stone-500" />
      </div>
    );
  }

  if (hotelError || !hotel) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-stone-100 p-6">
        <div className="max-w-md rounded-2xl bg-white p-8 shadow-sm">
          <h1 className="text-xl font-semibold text-stone-900">Booking unavailable</h1>
          <p className="mt-2 text-sm text-stone-600">
            This booking page was not found or has been disabled.
          </p>
        </div>
      </div>
    );
  }

  if (confirmation) {
    return (
      <div className="min-h-screen bg-gradient-to-b from-emerald-50 to-stone-100 px-4 py-16">
        <div className="mx-auto max-w-lg rounded-2xl bg-white p-8 shadow-sm">
          <p className="text-sm font-medium uppercase tracking-wide text-emerald-700">Confirmed</p>
          <h1 className="mt-2 text-2xl font-semibold text-stone-900">You&apos;re booked</h1>
          <p className="mt-2 text-stone-600">
            {String(confirmation.hotel_name)} · {String(confirmation.room_type)}
          </p>
          <dl className="mt-6 space-y-2 text-sm">
            <div className="flex justify-between">
              <dt className="text-stone-500">Check-in</dt>
              <dd>{String(confirmation.check_in)}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-stone-500">Check-out</dt>
              <dd>{String(confirmation.check_out)}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-stone-500">Total</dt>
              <dd className="font-medium">
                {money(String(confirmation.total || confirmation.rate), currency)}
              </dd>
            </div>
          </dl>
          {confirmation.guest_portal_path ? (
            <a
              href={String(confirmation.guest_portal_path)}
              className="mt-8 inline-flex w-full items-center justify-center rounded-xl bg-stone-900 px-4 py-3 text-sm font-medium text-white"
            >
              Open guest portal
            </a>
          ) : null}
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[radial-gradient(ellipse_at_top,_var(--tw-gradient-stops))] from-amber-50 via-stone-100 to-stone-200">
      <div className="mx-auto max-w-3xl px-4 py-10 sm:py-16">
        <header className="mb-8">
          <p className="text-sm font-medium uppercase tracking-[0.2em] text-amber-800/80">
            Direct booking
          </p>
          <h1 className="mt-2 text-3xl font-semibold tracking-tight text-stone-900 sm:text-4xl">
            {String(hotel.headline || hotel.name)}
          </h1>
          <p className="mt-3 max-w-xl text-stone-600">
            {String(hotel.intro || "Reserve commission-free on the hotel website.")}
          </p>
          {hotel.address ? (
            <p className="mt-2 text-sm text-stone-500">{String(hotel.address)}</p>
          ) : null}
        </header>

        <form
          onSubmit={onSearch}
          className="rounded-2xl border border-stone-200/80 bg-white/90 p-5 shadow-sm backdrop-blur"
        >
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            <label className="text-xs font-medium text-stone-500">
              Check-in
              <input
                type="date"
                required
                value={checkIn}
                onChange={(e) => setCheckIn(e.target.value)}
                className="mt-1 w-full rounded-lg border border-stone-200 px-3 py-2 text-sm"
              />
            </label>
            <label className="text-xs font-medium text-stone-500">
              Check-out
              <input
                type="date"
                required
                value={checkOut}
                onChange={(e) => setCheckOut(e.target.value)}
                className="mt-1 w-full rounded-lg border border-stone-200 px-3 py-2 text-sm"
              />
            </label>
            <label className="text-xs font-medium text-stone-500">
              Adults
              <input
                type="number"
                min={1}
                max={12}
                value={adults}
                onChange={(e) => setAdults(Number(e.target.value) || 1)}
                className="mt-1 w-full rounded-lg border border-stone-200 px-3 py-2 text-sm"
              />
            </label>
            <label className="text-xs font-medium text-stone-500">
              Children
              <input
                type="number"
                min={0}
                max={12}
                value={children}
                onChange={(e) => setChildren(Number(e.target.value) || 0)}
                className="mt-1 w-full rounded-lg border border-stone-200 px-3 py-2 text-sm"
              />
            </label>
            <label className="text-xs font-medium text-stone-500">
              Promo code
              <input
                value={promo}
                onChange={(e) => setPromo(e.target.value.toUpperCase())}
                placeholder="Optional"
                className="mt-1 w-full rounded-lg border border-stone-200 px-3 py-2 text-sm uppercase"
              />
            </label>
          </div>
          <button
            type="submit"
            className="mt-4 w-full rounded-xl bg-stone-900 px-4 py-3 text-sm font-medium text-white hover:bg-stone-800 sm:w-auto"
          >
            Check availability
          </button>
        </form>

        {searched ? (
          <div className="mt-6 space-y-4">
            {searching ? (
              <div className="flex justify-center py-12">
                <Loader2 className="h-6 w-6 animate-spin text-stone-500" />
              </div>
            ) : searchError ? (
              <p className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-700">{searchError}</p>
            ) : offers.length === 0 ? (
              <p className="rounded-xl bg-white px-4 py-6 text-center text-sm text-stone-600">
                No rooms available for these dates.
              </p>
            ) : (
              offers.map((o) => (
                <button
                  key={String(o.room_type_id)}
                  type="button"
                  onClick={() => setSelectedType(String(o.room_type_id))}
                  className={`w-full rounded-2xl border bg-white p-5 text-left shadow-sm transition ${
                    selectedType === o.room_type_id
                      ? "border-amber-500 ring-2 ring-amber-200"
                      : "border-stone-200 hover:border-stone-300"
                  }`}
                >
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <h2 className="text-lg font-semibold text-stone-900">{String(o.name)}</h2>
                      {o.description ? (
                        <p className="mt-1 text-sm text-stone-500">{String(o.description)}</p>
                      ) : null}
                      <p className="mt-2 text-xs text-stone-400">
                        {String(o.available)} left · {String(o.nights)} night(s)
                      </p>
                    </div>
                    <div className="text-right">
                      <div className="text-xl font-semibold tabular-nums">
                        {money(String(o.total), currency)}
                      </div>
                      <div className="text-xs text-stone-500">
                        avg {money(String(o.avg_nightly), currency)}/night
                      </div>
                      {Number(o.discount) > 0 ? (
                        <div className="text-xs text-emerald-700">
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
            className="mt-6 space-y-3 rounded-2xl border border-stone-200 bg-white p-5 shadow-sm"
          >
            <h2 className="text-base font-semibold text-stone-900">Guest details</h2>
            <div className="grid gap-3 sm:grid-cols-2">
              <input
                required
                placeholder="First name"
                value={guest.first_name}
                onChange={(e) => setGuest({ ...guest, first_name: e.target.value })}
                className="rounded-lg border border-stone-200 px-3 py-2 text-sm"
              />
              <input
                required
                placeholder="Last name"
                value={guest.last_name}
                onChange={(e) => setGuest({ ...guest, last_name: e.target.value })}
                className="rounded-lg border border-stone-200 px-3 py-2 text-sm"
              />
              <input
                type="email"
                placeholder="Email"
                value={guest.email}
                onChange={(e) => setGuest({ ...guest, email: e.target.value })}
                className="rounded-lg border border-stone-200 px-3 py-2 text-sm"
              />
              <input
                placeholder="Phone"
                value={guest.phone}
                onChange={(e) => setGuest({ ...guest, phone: e.target.value })}
                className="rounded-lg border border-stone-200 px-3 py-2 text-sm"
              />
              <input
                placeholder="Company (optional)"
                value={guest.company_name}
                onChange={(e) => setGuest({ ...guest, company_name: e.target.value })}
                className="rounded-lg border border-stone-200 px-3 py-2 text-sm sm:col-span-2"
              />
            </div>
            {error ? <p className="text-sm text-red-600">{error}</p> : null}
            <button
              type="submit"
              disabled={busy}
              className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-amber-700 px-4 py-3 text-sm font-medium text-white hover:bg-amber-800 disabled:opacity-60"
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
