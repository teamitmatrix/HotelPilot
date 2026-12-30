"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { SidebarTrigger } from "@/components/ui/sidebar";
import { Separator } from "@/components/ui/separator";
import { ChatToggleButton } from "@/components/chat-panel";
import { ThemeToggle } from "@/components/theme-toggle";
import { ConnectionStatus } from "@/components/connection-status";
import { HotelOpsHeader } from "@/components/hotel/hotel-ops-header";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from "@/components/ui/select";
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table";
import { useAuth } from "@/lib/auth";
import { useHotelPermissions } from "@/lib/rbac";
import { useToast } from "@/components/toast-provider";
import { todayIso } from "@/components/hotel/report-page-shell";
import {
  listDocumentTemplates, listFxRates, renderGuestDocument, saveDocumentTemplate, saveFxRate,
} from "@/lib/p3-api";
import { Loader2 } from "lucide-react";

export default function GuestDocumentsSettingsPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const { showToast } = useToast();
  const qc = useQueryClient();
  const canView = perms.canManageHotel || perms.canSeeFolios || perms.canGenerateReports;
  const canWrite = perms.canManageHotel || perms.canWriteFolios;

  const [fromCur, setFromCur] = useState("USD");
  const [toCur, setToCur] = useState("EUR");
  const [rate, setRate] = useState("0.92");
  const [locale, setLocale] = useState("en");
  const [docKind, setDocKind] = useState("folio");
  const [folioId, setFolioId] = useState("");
  const [displayCur, setDisplayCur] = useState("");
  const [preview, setPreview] = useState("");
  const [busy, setBusy] = useState(false);

  const fxQ = useQuery({ queryKey: ["fx-rates"], queryFn: listFxRates, enabled: canView });
  const rates = useMemo(() => (Array.isArray(fxQ.data?.rates) ? fxQ.data.rates : []), [fxQ.data]);
  const tmplQ = useQuery({ queryKey: ["doc-templates"], queryFn: listDocumentTemplates, enabled: canView });
  const templates = useMemo(
    () => (Array.isArray(tmplQ.data?.templates) ? tmplQ.data.templates : []),
    [tmplQ.data],
  );

  return (
    <div className="flex flex-1 flex-col">
      <header className="flex h-14 items-center gap-2 border-b border-gold-100 bg-background px-4 dark:border-border">
        <SidebarTrigger />
        <Separator orientation="vertical" className="h-6" />
        <h1 className="text-lg font-semibold">Guest documents</h1>
        <div className="ml-auto flex items-center gap-2">
          <ConnectionStatus />
          <ThemeToggle />
          <ChatToggleButton />
        </div>
      </header>
      <div className="flex-1 space-y-6 p-6">
        <HotelOpsHeader
          title="Multi-currency & multi-language documents"
          subtitle="Manual FX rates, locale templates, and folio / registration card preview"
          perms={perms}
          actions={
            <Button asChild variant="outline" size="sm">
              <Link href="/app/hotel/settings">Back to settings</Link>
            </Button>
          }
        />
        {!canView ? (
          <p className="text-sm text-muted-foreground">Access required.</p>
        ) : (
          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader><CardTitle className="text-base">FX rates</CardTitle></CardHeader>
              <CardContent className="space-y-3">
                {canWrite ? (
                  <div className="grid grid-cols-3 gap-2">
                    <div>
                      <Label className="text-xs">From</Label>
                      <Input value={fromCur} onChange={(e) => setFromCur(e.target.value.toUpperCase())} />
                    </div>
                    <div>
                      <Label className="text-xs">To</Label>
                      <Input value={toCur} onChange={(e) => setToCur(e.target.value.toUpperCase())} />
                    </div>
                    <div>
                      <Label className="text-xs">Rate</Label>
                      <Input value={rate} onChange={(e) => setRate(e.target.value)} />
                    </div>
                    <Button
                      className="col-span-3"
                      disabled={busy}
                      onClick={async () => {
                        setBusy(true);
                        try {
                          await saveFxRate({
                            from_currency: fromCur,
                            to_currency: toCur,
                            rate,
                            as_of_date: todayIso(),
                          });
                          await qc.invalidateQueries({ queryKey: ["fx-rates"] });
                          showToast({ type: "success", message: "FX rate saved" });
                        } catch (err) {
                          showToast({ type: "error", message: err instanceof Error ? err.message : "Failed" });
                        } finally {
                          setBusy(false);
                        }
                      }}
                    >
                      Save rate
                    </Button>
                  </div>
                ) : null}
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Pair</TableHead>
                      <TableHead>As of</TableHead>
                      <TableHead className="text-right">Rate</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {rates.length === 0 ? (
                      <TableRow><TableCell colSpan={3} className="text-muted-foreground">No rates yet.</TableCell></TableRow>
                    ) : rates.map((r: Record<string, unknown>) => (
                      <TableRow key={String(r.id)}>
                        <TableCell className="font-medium">{String(r.from_currency)}→{String(r.to_currency)}</TableCell>
                        <TableCell>{String(r.as_of_date)}</TableCell>
                        <TableCell className="text-right tabular-nums">{String(r.rate)}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </CardContent>
            </Card>

            <Card>
              <CardHeader><CardTitle className="text-base">Templates & preview</CardTitle></CardHeader>
              <CardContent className="space-y-3">
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <Label className="text-xs">Document</Label>
                    <Select value={docKind} onValueChange={setDocKind}>
                      <SelectTrigger><SelectValue /></SelectTrigger>
                      <SelectContent>
                        <SelectItem value="folio">Folio</SelectItem>
                        <SelectItem value="registration_card">Registration card</SelectItem>
                        <SelectItem value="invoice">Invoice</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                  <div>
                    <Label className="text-xs">Locale</Label>
                    <Select value={locale} onValueChange={setLocale}>
                      <SelectTrigger><SelectValue /></SelectTrigger>
                      <SelectContent>
                        <SelectItem value="en">English</SelectItem>
                        <SelectItem value="es">Spanish</SelectItem>
                        <SelectItem value="fr">French</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                </div>
                {canWrite ? (
                  <Button
                    variant="outline"
                    disabled={busy}
                    onClick={async () => {
                      setBusy(true);
                      try {
                        await saveDocumentTemplate({
                          doc_kind: docKind,
                          locale,
                          title: docKind === "registration_card" ? "Registration" : "Folio",
                          is_default: true,
                        });
                        await qc.invalidateQueries({ queryKey: ["doc-templates"] });
                        showToast({ type: "success", message: "Template saved" });
                      } catch (err) {
                        showToast({ type: "error", message: err instanceof Error ? err.message : "Failed" });
                      } finally {
                        setBusy(false);
                      }
                    }}
                  >
                    Ensure default template
                  </Button>
                ) : null}
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <Label className="text-xs">Folio id (optional)</Label>
                    <Input value={folioId} onChange={(e) => setFolioId(e.target.value)} />
                  </div>
                  <div>
                    <Label className="text-xs">Display currency</Label>
                    <Input value={displayCur} onChange={(e) => setDisplayCur(e.target.value.toUpperCase())} placeholder="EUR" />
                  </div>
                </div>
                <Button
                  disabled={busy}
                  onClick={async () => {
                    setBusy(true);
                    try {
                      const res = await renderGuestDocument({
                        doc_kind: docKind,
                        locale,
                        folio_id: folioId || undefined,
                        display_currency: displayCur || undefined,
                      });
                      setPreview(String(res.text || ""));
                    } catch (err) {
                      showToast({ type: "error", message: err instanceof Error ? err.message : "Failed" });
                    } finally {
                      setBusy(false);
                    }
                  }}
                >
                  {busy ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : null}
                  Preview
                </Button>
                <pre className="max-h-64 overflow-auto rounded-md border bg-muted/40 p-3 text-xs whitespace-pre-wrap">
                  {preview || "Preview will appear here."}
                </pre>
                <div className="text-xs text-muted-foreground">
                  Saved templates: {templates.length}. Built-in locales: en / es / fr.
                </div>
              </CardContent>
            </Card>
          </div>
        )}
      </div>
    </div>
  );
}
