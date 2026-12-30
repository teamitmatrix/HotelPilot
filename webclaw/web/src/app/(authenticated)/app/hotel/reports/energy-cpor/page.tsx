"use client";

import { useMemo, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from "@/components/ui/select";
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table";
import {
  ReportDateRange, ReportExportButtons, ReportPageShell, monthStartIso, todayIso,
} from "@/components/hotel/report-page-shell";
import { useAuth } from "@/lib/auth";
import { useHotelPermissions } from "@/lib/rbac";
import { useToast } from "@/components/toast-provider";
import {
  deleteEnergyReading, getEnergyCpor, listEnergyReadings, saveEnergyReading,
} from "@/lib/p3-api";
import { formatMoney, hotelCurrency } from "@/lib/hospitality";
import type { ReportCell, ReportExportDoc } from "@/lib/report-export";
import { Loader2 } from "lucide-react";

export default function EnergyCporPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const { showToast } = useToast();
  const qc = useQueryClient();
  const canView = perms.canGenerateReports || perms.canManageHotel;
  const canWrite = perms.canManageHotel || perms.canGenerateReports;
  const [fromDate, setFromDate] = useState(monthStartIso);
  const [toDate, setToDate] = useState(todayIso);
  const [meterType, setMeterType] = useState("electricity");
  const [readingDate, setReadingDate] = useState(todayIso);
  const [quantity, setQuantity] = useState("");
  const [unit, setUnit] = useState("kWh");
  const [cost, setCost] = useState("");
  const [busy, setBusy] = useState(false);

  const q = useQuery({
    queryKey: ["energy-cpor", fromDate, toDate],
    queryFn: () => getEnergyCpor(fromDate, toDate),
    enabled: canView,
  });
  const readingsQ = useQuery({
    queryKey: ["energy-readings", fromDate, toDate],
    queryFn: () => listEnergyReadings(fromDate, toDate),
    enabled: canView,
  });

  const hotel = (q.data?.hotel || {}) as { currency?: string };
  const currency = hotelCurrency(hotel.currency);
  const summary = (q.data?.summary || {}) as Record<string, ReportCell>;
  const byMeter = useMemo(
    () => (Array.isArray(q.data?.by_meter) ? (q.data.by_meter as Record<string, unknown>[]) : []),
    [q.data],
  );
  const byDate = useMemo(
    () => (Array.isArray(q.data?.by_date) ? (q.data.by_date as Record<string, unknown>[]) : []),
    [q.data],
  );
  const readings = useMemo(
    () => (Array.isArray(readingsQ.data?.readings) ? (readingsQ.data.readings as Record<string, unknown>[]) : []),
    [readingsQ.data],
  );
  const ready = canView && !!q.data && !q.isLoading && !q.isError;

  function buildExportDoc(): ReportExportDoc | null {
    if (!ready) return null;
    return {
      title: "Energy / cost per occupied room",
      subtitle: `${fromDate} → ${toDate}`,
      kpis: [
        { label: "Occupied nights", value: summary.occupied_room_nights ?? 0 },
        { label: "Total cost", value: formatMoney(summary.total_cost, currency) },
        { label: "CPOR", value: summary.cost_per_occupied_room != null ? formatMoney(summary.cost_per_occupied_room, currency) : "—" },
      ],
      sheets: [
        {
          name: "By meter",
          headers: ["Meter", "Readings", "Quantity", "Unit", "Cost", "CPOR"],
          rows: byMeter.map((r) => [
            r.meter_type, r.readings, r.quantity, r.unit, r.cost, r.cost_per_occupied_room,
          ] as ReportCell[]),
        },
        {
          name: "By date",
          headers: ["Date", "Occupied", "Quantity", "Cost", "CPOR"],
          rows: byDate.map((r) => [
            r.date, r.occupied, r.quantity, r.cost, r.cost_per_occupied_room,
          ] as ReportCell[]),
        },
      ],
    };
  }

  return (
    <ReportPageShell
      title="Energy / cost per occupied room"
      subtitle="Utility meter readings vs occupied room nights (CPOR)"
      actions={
        <div className="flex flex-wrap items-end gap-3">
          <ReportDateRange fromDate={fromDate} toDate={toDate} onFromChange={setFromDate} onToChange={setToDate} />
          <ReportExportButtons disabled={!ready} filename={`energy-cpor-${fromDate}`} buildDoc={buildExportDoc} />
        </div>
      }
    >
      {!canView ? (
        <p className="text-sm text-muted-foreground">Report access required.</p>
      ) : q.isLoading ? (
        <div className="flex h-48 items-center justify-center"><Loader2 className="h-6 w-6 animate-spin text-muted-foreground" /></div>
      ) : q.isError ? (
        <Card><CardContent className="p-6 text-sm text-destructive">Could not load energy report.</CardContent></Card>
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-4">
            {[
              { label: "Occupied nights", value: String(summary.occupied_room_nights ?? 0) },
              { label: "Total cost", value: formatMoney(summary.total_cost, currency) },
              { label: "CPOR", value: summary.cost_per_occupied_room != null ? formatMoney(summary.cost_per_occupied_room, currency) : "—" },
              { label: "Readings", value: String(summary.reading_count ?? 0) },
            ].map((c) => (
              <Card key={c.label}>
                <CardHeader className="pb-2"><CardTitle className="text-sm font-medium text-muted-foreground">{c.label}</CardTitle></CardHeader>
                <CardContent><div className="text-2xl font-semibold tabular-nums text-gold-700 dark:text-gold-400">{c.value}</div></CardContent>
              </Card>
            ))}
          </div>
          {q.data?.message ? (
            <p className="text-sm text-muted-foreground">{String(q.data.message)}</p>
          ) : null}
          {summary.gl_utility_cost != null && String(summary.gl_utility_cost) !== "0.00" ? (
            <p className="text-sm text-muted-foreground">
              GL utility-like accounts in period: {formatMoney(summary.gl_utility_cost, currency)}
            </p>
          ) : null}

          {canWrite ? (
            <Card>
              <CardHeader><CardTitle className="text-base">Add meter reading</CardTitle></CardHeader>
              <CardContent className="grid gap-3 sm:grid-cols-5">
                <div>
                  <Label className="text-xs">Date</Label>
                  <Input type="date" value={readingDate} onChange={(e) => setReadingDate(e.target.value)} />
                </div>
                <div>
                  <Label className="text-xs">Meter</Label>
                  <Select value={meterType} onValueChange={(v) => {
                    setMeterType(v);
                    setUnit(v === "electricity" ? "kWh" : v === "water" ? "m³" : v === "gas" ? "m³" : "unit");
                  }}>
                    <SelectTrigger><SelectValue /></SelectTrigger>
                    <SelectContent>
                      <SelectItem value="electricity">Electricity</SelectItem>
                      <SelectItem value="water">Water</SelectItem>
                      <SelectItem value="gas">Gas</SelectItem>
                      <SelectItem value="other">Other</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                <div>
                  <Label className="text-xs">Quantity ({unit})</Label>
                  <Input value={quantity} onChange={(e) => setQuantity(e.target.value)} />
                </div>
                <div>
                  <Label className="text-xs">Cost</Label>
                  <Input value={cost} onChange={(e) => setCost(e.target.value)} />
                </div>
                <div className="flex items-end">
                  <Button
                    className="w-full"
                    disabled={busy || !readingDate || !cost}
                    onClick={async () => {
                      setBusy(true);
                      try {
                        await saveEnergyReading({
                          reading_date: readingDate,
                          meter_type: meterType,
                          quantity: quantity || "0",
                          unit,
                          cost,
                        });
                        setQuantity("");
                        setCost("");
                        await qc.invalidateQueries({ queryKey: ["energy-cpor"] });
                        await qc.invalidateQueries({ queryKey: ["energy-readings"] });
                        showToast({ type: "success", message: "Reading saved" });
                      } catch (err) {
                        showToast({ type: "error", message: err instanceof Error ? err.message : "Failed" });
                      } finally {
                        setBusy(false);
                      }
                    }}
                  >
                    Save
                  </Button>
                </div>
              </CardContent>
            </Card>
          ) : null}

          <Card>
            <CardHeader><CardTitle className="text-base">By meter</CardTitle></CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Meter</TableHead>
                    <TableHead className="text-right">Qty</TableHead>
                    <TableHead className="text-right">Cost</TableHead>
                    <TableHead className="text-right">CPOR</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {byMeter.length === 0 ? (
                    <TableRow><TableCell colSpan={4} className="text-muted-foreground">No readings.</TableCell></TableRow>
                  ) : byMeter.map((r) => (
                    <TableRow key={String(r.meter_type)}>
                      <TableCell className="font-medium capitalize">{String(r.meter_type)}</TableCell>
                      <TableCell className="text-right tabular-nums">{String(r.quantity)} {String(r.unit)}</TableCell>
                      <TableCell className="text-right tabular-nums">{formatMoney(r.cost, currency)}</TableCell>
                      <TableCell className="text-right tabular-nums">
                        {r.cost_per_occupied_room != null ? formatMoney(r.cost_per_occupied_room, currency) : "—"}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>

          <Card>
            <CardHeader><CardTitle className="text-base">Readings in range</CardTitle></CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Date</TableHead>
                    <TableHead>Meter</TableHead>
                    <TableHead className="text-right">Qty</TableHead>
                    <TableHead className="text-right">Cost</TableHead>
                    <TableHead></TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {readings.length === 0 ? (
                    <TableRow><TableCell colSpan={5} className="text-muted-foreground">No readings.</TableCell></TableRow>
                  ) : readings.map((r) => (
                    <TableRow key={String(r.id)}>
                      <TableCell>{String(r.reading_date)}</TableCell>
                      <TableCell className="capitalize">{String(r.meter_type)}</TableCell>
                      <TableCell className="text-right tabular-nums">{String(r.quantity)} {String(r.unit)}</TableCell>
                      <TableCell className="text-right tabular-nums">{formatMoney(r.cost, currency)}</TableCell>
                      <TableCell className="text-right">
                        {canWrite ? (
                          <Button size="sm" variant="ghost" onClick={async () => {
                            await deleteEnergyReading(String(r.id));
                            await qc.invalidateQueries({ queryKey: ["energy-cpor"] });
                            await qc.invalidateQueries({ queryKey: ["energy-readings"] });
                          }}>Delete</Button>
                        ) : null}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
        </div>
      )}
    </ReportPageShell>
  );
}
