"use client";

import { useEffect, useMemo, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ReportExportButtons, ReportPageShell, todayIso, monthStartIso,
} from "@/components/hotel/report-page-shell";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from "@/components/ui/select";
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table";
import { useAuth } from "@/lib/auth";
import { useHotelPermissions } from "@/lib/rbac";
import { useToast } from "@/components/toast-provider";
import {
  deleteReportSchedule, deleteSavedReport, listReportDatasets, listReportSchedules,
  listSavedReports, runCustomReport, runReportScheduleNow, saveCustomReport, saveReportSchedule,
} from "@/lib/p3-api";
import type { ReportCell, ReportExportDoc } from "@/lib/report-export";
import { Loader2 } from "lucide-react";

export default function ReportBuilderPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const { showToast } = useToast();
  const qc = useQueryClient();
  const canView = perms.canGenerateReports;

  const [dataset, setDataset] = useState("reservations");
  const [columns, setColumns] = useState<string[]>([]);
  const [fromDate, setFromDate] = useState(monthStartIso());
  const [toDate, setToDate] = useState(todayIso());
  const [name, setName] = useState("");
  const [result, setResult] = useState<Record<string, unknown> | null>(null);
  const [busy, setBusy] = useState(false);
  const [schedReportId, setSchedReportId] = useState("");
  const [schedPreset, setSchedPreset] = useState("daily");
  const [schedHour, setSchedHour] = useState("7");
  const [schedEmails, setSchedEmails] = useState("");

  const datasetsQ = useQuery({
    queryKey: ["report-datasets"],
    queryFn: listReportDatasets,
    enabled: canView,
  });
  const datasets = useMemo(
    () => (Array.isArray(datasetsQ.data?.datasets) ? datasetsQ.data.datasets : []),
    [datasetsQ.data],
  );
  const activeDataset = datasets.find((d: { key: string }) => d.key === dataset) as
    | { key: string; columns?: string[] }
    | undefined;
  const availableCols: string[] = Array.isArray(activeDataset?.columns) ? activeDataset.columns : [];
  const availableColsKey = availableCols.join("|");

  useEffect(() => {
    if (availableCols.length) setColumns(availableCols);
    // Reset column selection when dataset definition changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [dataset, availableColsKey]);

  const savedQ = useQuery({
    queryKey: ["saved-reports"],
    queryFn: listSavedReports,
    enabled: canView,
  });
  const saved = useMemo(
    () => (Array.isArray(savedQ.data?.reports) ? savedQ.data.reports : []),
    [savedQ.data],
  );
  const schedQ = useQuery({
    queryKey: ["report-schedules"],
    queryFn: listReportSchedules,
    enabled: canView,
  });
  const schedules = useMemo(
    () => (Array.isArray(schedQ.data?.schedules) ? schedQ.data.schedules : []),
    [schedQ.data],
  );

  function moveColumn(col: string, dir: -1 | 1) {
    setColumns((prev) => {
      const i = prev.indexOf(col);
      if (i < 0) return prev;
      const j = i + dir;
      if (j < 0 || j >= prev.length) return prev;
      const next = [...prev];
      [next[i], next[j]] = [next[j], next[i]];
      return next;
    });
  }

  const rows = useMemo(
    () => (Array.isArray(result?.rows) ? result.rows as Record<string, unknown>[] : []),
    [result],
  );
  const resultCols = useMemo(
    () => (Array.isArray(result?.columns) ? result.columns as string[] : columns),
    [result, columns],
  );
  const ready = !!result && rows.length >= 0;

  function buildExportDoc(): ReportExportDoc | null {
    if (!result) return null;
    const rowCount = typeof result.row_count === "number" ? result.row_count : rows.length;
    return {
      title: String(result.label || "Custom report"),
      subtitle: `${fromDate} → ${toDate}`,
      kpis: [{ label: "Rows", value: rowCount }],
      sheets: [{
        name: "Data",
        headers: resultCols,
        rows: rows.map((r) =>
          resultCols.map((c) => r[c] as ReportCell),
        ),
      }],
    };
  }

  async function run() {
    setBusy(true);
    try {
      const res = await runCustomReport({
        dataset,
        columns,
        from_date: fromDate,
        to_date: toDate,
      });
      setResult(res);
    } catch (err) {
      showToast({ type: "error", message: err instanceof Error ? err.message : "Run failed" });
    } finally {
      setBusy(false);
    }
  }

  return (
    <ReportPageShell
      title="Custom report builder"
      subtitle="Pick columns (reorder), run/save, and schedule emailed CSV delivery"
      actions={
        <ReportExportButtons disabled={!ready} filename={`custom-report-${dataset}`} buildDoc={buildExportDoc} />
      }
    >
      {!canView ? (
        <p className="text-sm text-muted-foreground">Report access required.</p>
      ) : (
        <div className="grid gap-6 lg:grid-cols-[320px_1fr]">
          <div className="space-y-4">
            <Card>
              <CardHeader><CardTitle className="text-base">Definition</CardTitle></CardHeader>
              <CardContent className="space-y-3">
                <div>
                  <Label className="text-xs">Dataset</Label>
                  <Select value={dataset} onValueChange={setDataset}>
                    <SelectTrigger><SelectValue /></SelectTrigger>
                    <SelectContent>
                      {datasets.map((d: { key: string; label: string }) => (
                        <SelectItem key={d.key} value={d.key}>{d.label}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <Label className="text-xs">From</Label>
                    <Input type="date" value={fromDate} onChange={(e) => setFromDate(e.target.value)} />
                  </div>
                  <div>
                    <Label className="text-xs">To</Label>
                    <Input type="date" value={toDate} onChange={(e) => setToDate(e.target.value)} />
                  </div>
                </div>
                <div className="space-y-2">
                  <Label className="text-xs">Columns</Label>
                  {availableCols.map((c) => (
                    <div key={c} className="flex items-center gap-2 text-sm">
                      <input
                        type="checkbox"
                        className="h-4 w-4 rounded border"
                        checked={columns.includes(c)}
                        onChange={(e) => {
                          const checked = e.target.checked;
                          setColumns((prev) =>
                            checked ? [...prev, c] : prev.filter((x) => x !== c),
                          );
                        }}
                      />
                      <span className="flex-1">{c}</span>
                      {columns.includes(c) ? (
                        <span className="flex gap-1">
                          <Button type="button" size="sm" variant="ghost" className="h-6 px-1" onClick={() => moveColumn(c, -1)}>↑</Button>
                          <Button type="button" size="sm" variant="ghost" className="h-6 px-1" onClick={() => moveColumn(c, 1)}>↓</Button>
                        </span>
                      ) : null}
                    </div>
                  ))}
                </div>
                <Button className="w-full" disabled={busy || columns.length === 0} onClick={run}>
                  {busy ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : null}
                  Run report
                </Button>
                <div className="flex gap-2">
                  <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="Save as…" />
                  <Button
                    variant="outline"
                    disabled={!name.trim() || columns.length === 0}
                    onClick={async () => {
                      try {
                        await saveCustomReport({
                          name: name.trim(),
                          dataset,
                          columns,
                          from_date: fromDate,
                          to_date: toDate,
                        });
                        setName("");
                        await qc.invalidateQueries({ queryKey: ["saved-reports"] });
                        showToast({ type: "success", message: "Saved" });
                      } catch (err) {
                        showToast({ type: "error", message: err instanceof Error ? err.message : "Failed" });
                      }
                    }}
                  >
                    Save
                  </Button>
                </div>
              </CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle className="text-base">Saved</CardTitle></CardHeader>
              <CardContent className="space-y-2">
                {saved.length === 0 ? (
                  <p className="text-sm text-muted-foreground">No saved reports.</p>
                ) : saved.map((r: Record<string, unknown>) => (
                  <div key={String(r.id)} className="flex flex-col gap-1 rounded-md border px-2 py-1.5 text-sm">
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        className="flex-1 truncate text-left font-medium hover:underline"
                        onClick={() => {
                          const def = (r.definition || {}) as { columns?: string[]; from_date?: string; to_date?: string };
                          setDataset(String(r.dataset));
                          setName(String(r.name));
                          if (Array.isArray(def.columns)) setColumns(def.columns);
                          if (def.from_date) setFromDate(String(def.from_date));
                          if (def.to_date) setToDate(String(def.to_date));
                          setSchedReportId(String(r.id));
                        }}
                      >
                        {String(r.name)}
                      </button>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={async () => {
                          setBusy(true);
                          try {
                            const res = await runCustomReport({ report_id: r.id, from_date: fromDate, to_date: toDate });
                            setResult(res);
                          } catch (err) {
                            showToast({ type: "error", message: err instanceof Error ? err.message : "Failed" });
                          } finally {
                            setBusy(false);
                          }
                        }}
                      >
                        Run
                      </Button>
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={async () => {
                          await deleteSavedReport(String(r.id));
                          await qc.invalidateQueries({ queryKey: ["saved-reports"] });
                        }}
                      >
                        Delete
                      </Button>
                    </div>
                  </div>
                ))}
              </CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle className="text-base">Schedule</CardTitle></CardHeader>
              <CardContent className="space-y-3">
                <div>
                  <Label className="text-xs">Saved report</Label>
                  <Select value={schedReportId || "__none"} onValueChange={(v) => setSchedReportId(v === "__none" ? "" : v)}>
                    <SelectTrigger><SelectValue placeholder="Select saved report" /></SelectTrigger>
                    <SelectContent>
                      <SelectItem value="__none">Select…</SelectItem>
                      {saved.map((r: Record<string, unknown>) => (
                        <SelectItem key={String(r.id)} value={String(r.id)}>{String(r.name)}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <Label className="text-xs">Frequency</Label>
                    <Select value={schedPreset} onValueChange={setSchedPreset}>
                      <SelectTrigger><SelectValue /></SelectTrigger>
                      <SelectContent>
                        <SelectItem value="daily">Daily</SelectItem>
                        <SelectItem value="weekly">Weekly</SelectItem>
                        <SelectItem value="monthly">Monthly</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                  <div>
                    <Label className="text-xs">Hour (local)</Label>
                    <Input value={schedHour} onChange={(e) => setSchedHour(e.target.value)} />
                  </div>
                </div>
                <div>
                  <Label className="text-xs">Emails (comma-separated)</Label>
                  <Input value={schedEmails} onChange={(e) => setSchedEmails(e.target.value)} placeholder="gm@hotel.com" />
                </div>
                <Button
                  className="w-full"
                  disabled={!schedReportId || busy}
                  onClick={async () => {
                    try {
                      await saveReportSchedule({
                        saved_report_id: schedReportId,
                        cron_preset: schedPreset,
                        hour: Number(schedHour) || 7,
                        recipients: schedEmails.split(",").map((e) => e.trim()).filter(Boolean),
                        is_active: true,
                      });
                      await qc.invalidateQueries({ queryKey: ["report-schedules"] });
                      showToast({ type: "success", message: "Schedule saved" });
                    } catch (err) {
                      showToast({ type: "error", message: err instanceof Error ? err.message : "Failed" });
                    }
                  }}
                >
                  Save schedule
                </Button>
                <div className="space-y-2">
                  {schedules.length === 0 ? (
                    <p className="text-sm text-muted-foreground">No schedules yet.</p>
                  ) : schedules.map((s: Record<string, unknown>) => (
                    <div key={String(s.id)} className="flex items-center gap-2 rounded-md border px-2 py-1.5 text-xs">
                      <div className="flex-1 truncate">
                        <div className="font-medium">{String(s.report_name)}</div>
                        <div className="text-muted-foreground">
                          {String(s.cron_preset)} @ {String(s.hour)}:00 · last {String(s.last_status || "—")}
                        </div>
                      </div>
                      <Button size="sm" variant="outline" onClick={async () => {
                        try {
                          await runReportScheduleNow(String(s.id));
                          showToast({ type: "success", message: "Ran now" });
                          await qc.invalidateQueries({ queryKey: ["report-schedules"] });
                        } catch (err) {
                          showToast({ type: "error", message: err instanceof Error ? err.message : "Failed" });
                        }
                      }}>Run</Button>
                      <Button size="sm" variant="ghost" onClick={async () => {
                        await deleteReportSchedule(String(s.id));
                        await qc.invalidateQueries({ queryKey: ["report-schedules"] });
                      }}>Delete</Button>
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>
          </div>
          <Card>
            <CardHeader>
              <CardTitle className="text-base">
                Results {result ? `(${String(result.row_count ?? 0)})` : ""}
              </CardTitle>
            </CardHeader>
            <CardContent>
              {!result ? (
                <p className="text-sm text-muted-foreground">Run a report to see rows.</p>
              ) : (
                <div className="overflow-auto">
                  <Table>
                    <TableHeader>
                      <TableRow>
                        {resultCols.map((c) => <TableHead key={c}>{c}</TableHead>)}
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {rows.length === 0 ? (
                        <TableRow><TableCell colSpan={resultCols.length} className="text-muted-foreground">No rows.</TableCell></TableRow>
                      ) : rows.map((r, i) => (
                        <TableRow key={i}>
                          {resultCols.map((c) => (
                            <TableCell key={c} className="text-sm">{String(r[c] ?? "—")}</TableCell>
                          ))}
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      )}
    </ReportPageShell>
  );
}
