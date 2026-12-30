"use client";

import { FormEvent, useCallback, useEffect, useRef, useState } from "react";
import { useParams } from "next/navigation";
import { loadStripe, type Stripe } from "@stripe/stripe-js";
import {
  Elements,
  PaymentElement,
  useElements,
  useStripe,
} from "@stripe/react-stripe-js";
import {
  acceptGuestUpsell,
  confirmGuestPayment,
  createGuestPaymentIntent,
  fetchGuestStay,
  fetchGuestUpsells,
  guestDocumentUrl,
  requestGuestCheckout,
  submitPreRegister,
  uploadIdDocument,
  type GuestStayPayload,
  type GuestUpsellOffer,
} from "@/lib/guest-portal-api";
import { BrandLogo } from "@/components/brand-logo";
import { Loader2 } from "lucide-react";

const stripeCache = new Map<string, Promise<Stripe | null>>();

function stripeFor(key: string) {
  if (!stripeCache.has(key)) stripeCache.set(key, loadStripe(key));
  return stripeCache.get(key)!;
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

const fieldClass =
  "mt-1 w-full rounded-lg border border-gold-100 bg-background px-3 py-2 text-sm text-foreground outline-none focus:border-gold-600 focus:ring-2 focus:ring-gold-400/30 dark:border-border";

function SignaturePad({
  onChange,
}: {
  onChange: (dataUrl: string | null) => void;
}) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const drawing = useRef(false);

  const clear = useCallback(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.fillStyle = "#F3F3EE";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    onChange(null);
  }, [onChange]);

  useEffect(() => {
    clear();
  }, [clear]);

  function pos(e: React.MouseEvent | React.TouchEvent) {
    const canvas = canvasRef.current!;
    const rect = canvas.getBoundingClientRect();
    const scaleX = canvas.width / rect.width;
    const scaleY = canvas.height / rect.height;
    if ("touches" in e) {
      const t = e.touches[0];
      return {
        x: (t.clientX - rect.left) * scaleX,
        y: (t.clientY - rect.top) * scaleY,
      };
    }
    return {
      x: (e.clientX - rect.left) * scaleX,
      y: (e.clientY - rect.top) * scaleY,
    };
  }

  function start(e: React.MouseEvent | React.TouchEvent) {
    e.preventDefault();
    drawing.current = true;
    const ctx = canvasRef.current?.getContext("2d");
    if (!ctx) return;
    const p = pos(e);
    ctx.beginPath();
    ctx.moveTo(p.x, p.y);
  }

  function move(e: React.MouseEvent | React.TouchEvent) {
    if (!drawing.current) return;
    e.preventDefault();
    const ctx = canvasRef.current?.getContext("2d");
    if (!ctx) return;
    const p = pos(e);
    ctx.strokeStyle = "#223A2B";
    ctx.lineWidth = 2;
    ctx.lineCap = "round";
    ctx.lineTo(p.x, p.y);
    ctx.stroke();
  }

  function end() {
    if (!drawing.current) return;
    drawing.current = false;
    const canvas = canvasRef.current;
    if (canvas) onChange(canvas.toDataURL("image/png"));
  }

  return (
    <div className="space-y-2">
      <canvas
        ref={canvasRef}
        width={600}
        height={180}
        className="w-full touch-none rounded-lg border border-gold-100 bg-ivory dark:border-border"
        onMouseDown={start}
        onMouseMove={move}
        onMouseUp={end}
        onMouseLeave={end}
        onTouchStart={start}
        onTouchMove={move}
        onTouchEnd={end}
      />
      <button
        type="button"
        onClick={clear}
        className="text-sm text-gold-700 underline dark:text-gold-400"
      >
        Clear signature
      </button>
    </div>
  );
}

function PayForm({
  token,
  paymentIntentId,
  amountLabel,
  onDone,
  onCancel,
}: {
  token: string;
  paymentIntentId: string;
  amountLabel: string;
  onDone: (msg: string) => void;
  onCancel: () => void;
}) {
  const stripe = useStripe();
  const elements = useElements();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (!stripe || !elements) return;
    setBusy(true);
    setError("");
    try {
      const result = await stripe.confirmPayment({
        elements,
        redirect: "if_required",
      });
      if (result.error) {
        setError(result.error.message || "Payment failed");
        setBusy(false);
        return;
      }
      const pi = result.paymentIntent;
      if (pi?.status !== "succeeded") {
        setError(`Payment status: ${pi?.status || "unknown"}`);
        setBusy(false);
        return;
      }
      const conf = await confirmGuestPayment(token, paymentIntentId || pi.id);
      onDone(String(conf.message || `Paid ${amountLabel}`));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Payment failed");
      setBusy(false);
    }
  }

  return (
    <form onSubmit={onSubmit} className="space-y-4">
      <PaymentElement />
      {error ? <p className="text-sm text-red-600">{error}</p> : null}
      <div className="flex gap-2">
        <button
          type="button"
          onClick={onCancel}
          className="flex-1 rounded-lg border border-gold-100 px-4 py-2.5 text-sm font-medium dark:border-border"
          disabled={busy}
        >
          Cancel
        </button>
        <button
          type="submit"
          disabled={!stripe || busy}
          className="flex-1 rounded-lg bg-forest-800 px-4 py-2.5 text-sm font-semibold text-ivory disabled:opacity-50"
        >
          {busy ? "Processing…" : `Pay ${amountLabel}`}
        </button>
      </div>
    </form>
  );
}

function GuestPayPanel({
  token,
  balance,
  currency,
  onSuccess,
}: {
  token: string;
  balance: string;
  currency: string;
  onSuccess: () => void;
}) {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [clientSecret, setClientSecret] = useState("");
  const [publishableKey, setPublishableKey] = useState("");
  const [paymentIntentId, setPaymentIntentId] = useState("");
  const [open, setOpen] = useState(false);

  async function start() {
    setOpen(true);
    setLoading(true);
    setError("");
    try {
      const intent = await createGuestPaymentIntent(token);
      setClientSecret(intent.client_secret);
      setPublishableKey(intent.publishable_key);
      setPaymentIntentId(intent.payment_intent_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not start payment");
    } finally {
      setLoading(false);
    }
  }

  if (!open) {
    return (
      <button
        type="button"
        onClick={start}
        className="w-full rounded-xl bg-forest-800 px-4 py-3 text-sm font-semibold text-ivory hover:bg-forest-900"
      >
        Pay with card · {money(balance, currency)}
      </button>
    );
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center gap-2 py-8 text-sm text-forest-700 dark:text-gold-100">
        <Loader2 className="h-4 w-4 animate-spin text-gold-600 dark:text-gold-400" /> Preparing secure payment…
      </div>
    );
  }

  if (error || !clientSecret || !publishableKey) {
    return (
      <div className="space-y-3 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">
        <p>{error || "Card payments are not configured for this hotel."}</p>
        <button type="button" className="underline" onClick={() => setOpen(false)}>
          Close
        </button>
      </div>
    );
  }

  return (
    <div className="rounded-xl border border-gold-100 bg-card p-4 dark:border-border">
      <Elements
        stripe={stripeFor(publishableKey)}
        options={{ clientSecret, appearance: { theme: "stripe" } }}
      >
        <PayForm
          token={token}
          paymentIntentId={paymentIntentId}
          amountLabel={money(balance, currency)}
          onCancel={() => setOpen(false)}
          onDone={() => {
            setOpen(false);
            onSuccess();
          }}
        />
      </Elements>
    </div>
  );
}

export default function GuestPortalPage() {
  const params = useParams();
  const token = String(params?.booking_token || params?.token || "");
  const [stay, setStay] = useState<GuestStayPayload | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [toast, setToast] = useState("");
  const [form, setForm] = useState({
    first_name: "",
    last_name: "",
    email: "",
    phone: "",
    nationality: "",
    id_number: "",
  });
  const [signature, setSignature] = useState<string | null>(null);
  const [idFile, setIdFile] = useState<File | null>(null);
  const [upsells, setUpsells] = useState<GuestUpsellOffer[]>([]);
  const [acceptingOfferId, setAcceptingOfferId] = useState<string | null>(null);

  const reload = useCallback(async () => {
    const data = await fetchGuestStay(token);
    setStay(data);
    setForm({
      first_name: data.guest.first_name || "",
      last_name: data.guest.last_name || "",
      email: data.guest.email || "",
      phone: data.guest.phone || "",
      nationality: data.guest.nationality || "",
      id_number: data.guest.id_number || "",
    });
    try {
      const u = await fetchGuestUpsells(token);
      setUpsells(u.offers);
    } catch {
      setUpsells([]);
    }
  }, [token]);

  useEffect(() => {
    if (!token) {
      setError("Missing booking link");
      setLoading(false);
      return;
    }
    (async () => {
      try {
        await reload();
      } catch (err) {
        setError(err instanceof Error ? err.message : "Could not load stay");
      } finally {
        setLoading(false);
      }
    })();
  }, [token, reload]);

  async function onPreRegister(e: FormEvent) {
    e.preventDefault();
    if (!signature) {
      setToast("Please sign the registration card");
      return;
    }
    setBusy(true);
    setToast("");
    try {
      if (idFile) {
        await uploadIdDocument(token, idFile, "id_photo");
      }
      const updated = await submitPreRegister(token, {
        ...form,
        signature_data_url: signature,
      });
      setStay(updated);
      setToast("Pre-registration submitted — front desk has been notified.");
    } catch (err) {
      setToast(err instanceof Error ? err.message : "Registration failed");
    } finally {
      setBusy(false);
    }
  }

  async function onCheckoutRequest() {
    setBusy(true);
    setToast("");
    try {
      const res = await requestGuestCheckout(token);
      setToast(String(res.message || "Checkout requested"));
      await reload();
    } catch (err) {
      setToast(err instanceof Error ? err.message : "Request failed");
    } finally {
      setBusy(false);
    }
  }

  async function onAcceptUpsell(offerId: string) {
    setAcceptingOfferId(offerId);
    setToast("");
    try {
      await acceptGuestUpsell(token, offerId);
      setToast("Offer added to your folio. Thank you!");
      await reload();
    } catch (err) {
      setToast(err instanceof Error ? err.message : "Could not accept offer");
    } finally {
      setAcceptingOfferId(null);
    }
  }

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background">
        <Loader2 className="h-8 w-8 animate-spin text-gold-600 dark:text-gold-400" />
      </div>
    );
  }

  if (error || !stay) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background p-6">
        <div className="max-w-md rounded-2xl border border-gold-100 bg-card p-6 text-center shadow-sm dark:border-border">
          <h1 className="text-xl font-semibold text-forest-800 dark:text-ivory">Link unavailable</h1>
          <p className="mt-2 text-sm text-forest-700 dark:text-gold-100">{error || "Stay not found"}</p>
        </div>
      </div>
    );
  }

  const currency = stay.hotel.currency || "USD";
  const statusLabel =
    stay.status === "pre_checked_in"
      ? "Pre-checked in"
      : stay.status.replace(/_/g, " ");

  return (
    <div className="min-h-screen bg-gradient-to-b from-forest-50 to-background text-foreground dark:from-forest-900 dark:to-forest-950">
      <header className="border-b border-gold-100 bg-background/90 px-4 py-5 backdrop-blur dark:border-border">
        <div className="mx-auto max-w-lg">
          <BrandLogo variant="mark" className="mb-3 h-10" />
          <p className="text-xs font-medium uppercase tracking-wider text-gold-700 dark:text-gold-400">
            Guest portal
          </p>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight text-forest-800 dark:text-ivory">
            {stay.hotel.name || "Your stay"}
          </h1>
          <p className="mt-1 text-sm text-forest-700 dark:text-gold-100">
            Confirmation {stay.confirmation_code} ·{" "}
            <span className="capitalize">{statusLabel}</span>
          </p>
        </div>
      </header>

      <main className="mx-auto max-w-lg space-y-4 px-4 py-6 pb-24">
        {toast ? (
          <div className="rounded-xl border border-gold-100 bg-card px-4 py-3 text-sm shadow-sm dark:border-border">
            {toast}
          </div>
        ) : null}

        {/* Booking summary */}
        <section className="rounded-2xl border border-gold-100 bg-card p-5 shadow-sm dark:border-border">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-gold-700 dark:text-gold-400">
            Booking summary
          </h2>
          <dl className="mt-3 grid grid-cols-2 gap-3 text-sm">
            <div>
              <dt className="text-forest-700 dark:text-gold-100">Guest</dt>
              <dd className="font-medium">
                {stay.guest.first_name} {stay.guest.last_name}
              </dd>
            </div>
            <div>
              <dt className="text-forest-700 dark:text-gold-100">Room</dt>
              <dd className="font-medium">
                {stay.stay.room_type}
                {stay.stay.room_number ? ` · ${stay.stay.room_number}` : ""}
              </dd>
            </div>
            <div>
              <dt className="text-forest-700 dark:text-gold-100">Check-in</dt>
              <dd className="font-medium">
                {stay.stay.check_in}
                <span className="block text-xs text-forest-700 dark:text-gold-100">
                  from {stay.hotel.check_in_time}
                </span>
              </dd>
            </div>
            <div>
              <dt className="text-forest-700 dark:text-gold-100">Check-out</dt>
              <dd className="font-medium">
                {stay.stay.check_out}
                <span className="block text-xs text-forest-700 dark:text-gold-100">
                  by {stay.hotel.check_out_time}
                </span>
              </dd>
            </div>
            <div>
              <dt className="text-forest-700 dark:text-gold-100">Nightly rate</dt>
              <dd className="font-medium text-gold-700 dark:text-gold-400">{money(stay.stay.rate, currency)}</dd>
            </div>
            <div>
              <dt className="text-forest-700 dark:text-gold-100">Balance due</dt>
              <dd className="text-lg font-semibold text-gold-700 dark:text-gold-400">
                {money(stay.folio.balance, currency)}
              </dd>
            </div>
          </dl>
          {stay.hotel.address ? (
            <p className="mt-4 text-xs text-forest-700 dark:text-gold-100">{stay.hotel.address}</p>
          ) : null}
        </section>

        {upsells.length > 0 &&
        ["reserved", "pre_checked_in", "checked_in"].includes(stay.status) ? (
          <section className="rounded-2xl border border-gold-100 bg-card p-5 shadow-sm dark:border-border">
            <h2 className="text-sm font-semibold uppercase tracking-wide text-gold-700 dark:text-gold-400">
              Enhance your stay
            </h2>
            <p className="mt-1 text-sm text-forest-700 dark:text-gold-100">
              Optional upgrades — accepted offers are added to your folio.
            </p>
            <ul className="mt-4 space-y-3">
              {upsells.map((offer) => (
                <li
                  key={offer.id}
                  className="flex flex-wrap items-start justify-between gap-3 rounded-xl border border-gold-100 p-3 dark:border-border"
                >
                  <div className="min-w-0">
                    <p className="font-medium">{offer.title}</p>
                    {offer.description ? (
                      <p className="mt-0.5 text-sm text-forest-700 dark:text-gold-100">{offer.description}</p>
                    ) : null}
                    <p className="mt-1 text-sm font-semibold tabular-nums text-gold-700 dark:text-gold-400">
                      {money(offer.amount, currency)}
                    </p>
                  </div>
                  <button
                    type="button"
                    disabled={Boolean(acceptingOfferId)}
                    onClick={() => onAcceptUpsell(offer.id)}
                    className="rounded-lg bg-forest-800 px-4 py-2 text-sm font-semibold text-ivory disabled:opacity-50"
                  >
                    {acceptingOfferId === offer.id ? "Adding…" : "Add"}
                  </button>
                </li>
              ))}
            </ul>
          </section>
        ) : null}

        {/* Folio charges */}
        <section className="rounded-2xl border border-gold-100 bg-card p-5 shadow-sm dark:border-border">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-gold-700 dark:text-gold-400">
            Folio & charges
          </h2>
          {stay.folio.charges.length === 0 ? (
            <p className="mt-3 text-sm text-forest-700 dark:text-gold-100">No charges posted yet.</p>
          ) : (
            <ul className="mt-3 divide-y divide-gold-100 dark:divide-border">
              {stay.folio.charges.map((c) => (
                <li key={c.id} className="flex justify-between gap-3 py-2 text-sm">
                  <span>
                    <span className="font-medium">{c.description}</span>
                    <span className="mt-0.5 block text-xs text-forest-700 dark:text-gold-100">
                      {c.posting_date} · {c.charge_type}
                    </span>
                  </span>
                  <span className="font-medium tabular-nums">
                    {c.charge_type === "payment" ? "−" : ""}
                    {money(c.amount, currency)}
                  </span>
                </li>
              ))}
            </ul>
          )}
          {stay.can_pay ? (
            <div className="mt-4">
              <GuestPayPanel
                token={token}
                balance={stay.folio.balance}
                currency={currency}
                onSuccess={async () => {
                  setToast("Payment received. Thank you!");
                  await reload();
                }}
              />
            </div>
          ) : null}
        </section>

        {/* Pre-arrival registration */}
        {stay.can_pre_register ? (
          <section className="rounded-2xl border border-gold-100 bg-card p-5 shadow-sm dark:border-border">
            <h2 className="text-sm font-semibold uppercase tracking-wide text-gold-700 dark:text-gold-400">
              Pre-arrival registration
            </h2>
            <p className="mt-1 text-sm text-forest-700 dark:text-gold-100">
              Upload your ID and sign the registration card. Front desk will see you as{" "}
              <strong>Pre-checked in</strong>.
            </p>
            {stay.pre_checked_in ? (
              <p className="mt-3 rounded-lg border-forest-700/40 bg-forest-50 px-3 py-2 text-sm text-forest-800 dark:bg-forest-800 dark:text-ivory">
                You are pre-checked in
                {stay.registration_signed ? " · registration signed" : ""}.
              </p>
            ) : null}
            <form onSubmit={onPreRegister} className="mt-4 space-y-3">
              <div className="grid grid-cols-2 gap-3">
                <label className="block text-xs font-medium text-forest-700 dark:text-gold-100">
                  First name
                  <input
                    className={fieldClass}
                    value={form.first_name}
                    onChange={(e) => setForm({ ...form, first_name: e.target.value })}
                    required
                  />
                </label>
                <label className="block text-xs font-medium text-forest-700 dark:text-gold-100">
                  Last name
                  <input
                    className={fieldClass}
                    value={form.last_name}
                    onChange={(e) => setForm({ ...form, last_name: e.target.value })}
                    required
                  />
                </label>
              </div>
              <label className="block text-xs font-medium text-forest-700 dark:text-gold-100">
                Email
                <input
                  type="email"
                  className={fieldClass}
                  value={form.email}
                  onChange={(e) => setForm({ ...form, email: e.target.value })}
                />
              </label>
              <label className="block text-xs font-medium text-forest-700 dark:text-gold-100">
                Phone
                <input
                  className={fieldClass}
                  value={form.phone}
                  onChange={(e) => setForm({ ...form, phone: e.target.value })}
                />
              </label>
              <div className="grid grid-cols-2 gap-3">
                <label className="block text-xs font-medium text-forest-700 dark:text-gold-100">
                  Nationality
                  <input
                    className={fieldClass}
                    value={form.nationality}
                    onChange={(e) => setForm({ ...form, nationality: e.target.value })}
                  />
                </label>
                <label className="block text-xs font-medium text-forest-700 dark:text-gold-100">
                  ID / passport #
                  <input
                    className={fieldClass}
                    value={form.id_number}
                    onChange={(e) => setForm({ ...form, id_number: e.target.value })}
                  />
                </label>
              </div>
              <label className="block text-xs font-medium text-forest-700 dark:text-gold-100">
                ID / passport photo
                <input
                  type="file"
                  accept="image/*"
                  capture="environment"
                  className="mt-1 block w-full text-sm"
                  onChange={(e) => setIdFile(e.target.files?.[0] || null)}
                />
              </label>
              <div>
                <p className="text-xs font-medium text-forest-700 dark:text-gold-100">Registration signature</p>
                <p className="mb-2 text-xs text-forest-700/80 dark:text-gold-100/80">
                  I agree to the hotel registration terms for this stay.
                </p>
                <SignaturePad onChange={setSignature} />
              </div>
              <button
                type="submit"
                disabled={busy}
                className="w-full rounded-xl bg-forest-800 px-4 py-3 text-sm font-semibold text-ivory disabled:opacity-50"
              >
                {busy ? "Submitting…" : stay.pre_checked_in ? "Update registration" : "Complete pre-check-in"}
              </button>
            </form>
            {stay.documents.length > 0 ? (
              <div className="mt-4 border-t border-gold-100 pt-3 dark:border-border">
                <p className="text-xs font-medium text-forest-700 dark:text-gold-100">Uploaded documents</p>
                <ul className="mt-2 space-y-1 text-sm">
                  {stay.documents.map((d) => (
                    <li key={d.id}>
                      <a
                        className="text-gold-700 underline dark:text-gold-400"
                        href={guestDocumentUrl(token, d.id)}
                        target="_blank"
                        rel="noreferrer"
                      >
                        {d.doc_type.replace(/_/g, " ")} · {d.file_name || d.id.slice(0, 8)}
                      </a>
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}
          </section>
        ) : null}

        {/* Checkout request */}
        {stay.can_request_checkout ? (
          <section className="rounded-2xl border border-gold-100 bg-card p-5 shadow-sm dark:border-border">
            <h2 className="text-sm font-semibold uppercase tracking-wide text-gold-700 dark:text-gold-400">
              Digital checkout
            </h2>
            <p className="mt-1 text-sm text-forest-700 dark:text-gold-100">
              Settle any balance above, then request checkout. Front desk will complete your
              departure.
            </p>
            {stay.checkout_requested ? (
              <p className="mt-3 rounded-lg border border-gold-600/40 bg-gold-100 px-3 py-2 text-sm text-gold-700 dark:bg-gold-400/15 dark:text-gold-400">
                Checkout already requested — waiting for front desk.
              </p>
            ) : (
              <button
                type="button"
                disabled={busy || Number(stay.folio.balance) > 0}
                onClick={onCheckoutRequest}
                className="mt-4 w-full rounded-xl border border-forest-800 px-4 py-3 text-sm font-semibold text-forest-800 disabled:opacity-40 dark:border-gold-400 dark:text-ivory"
              >
                {Number(stay.folio.balance) > 0
                  ? "Settle balance to request checkout"
                  : "Request checkout"}
              </button>
            )}
          </section>
        ) : null}
      </main>
    </div>
  );
}
