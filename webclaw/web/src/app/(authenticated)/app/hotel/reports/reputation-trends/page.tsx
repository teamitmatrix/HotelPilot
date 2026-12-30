"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table";
import {
  ReportDateRange, ReportExportButtons, ReportPageShell, monthStartIso, todayIso,
} from "@/components/hotel/report-page-shell";
import { useAuth } from "@/lib/auth";
import { useHotelPermissions } from "@/lib/rbac";
import { getReputationTrends } from "@/lib/p3-api";
import type { ReportCell, ReportExportDoc } from "@/lib/report-export";
import { Loader2 } from "lucide-react";

export default function ReputationTrendsPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const canView = perms.canGenerateReports;
  const [fromDate, setFromDate] = useState(monthStartIso);
  const [toDate, setToDate] = useState(todayIso);

  const q = useQuery({
    queryKey: ["reputation-trends", fromDate, toDate],
    queryFn: () => getReputationTrends(fromDate, toDate),
    enabled: canView,
  });

  const summary = (q.data?.summary || {}) as Record<string, ReportCell>;
  const byDate = useMemo(
    () => (Array.isArray(q.data?.by_date) ? (q.data.by_date as Record<string, unknown>[]) : []),
    [q.data],
  );
  const byProvider = useMemo(
    () => (Array.isArray(q.data?.by_provider) ? (q.data.by_provider as Record<string, unknown>[]) : []),
    [q.data],
  );
  const ready = canView && !!q.data && !q.isLoading && !q.isError;

  function buildExportDoc(): ReportExportDoc | null {
    if (!ready) return null;
    return {
      title: "Reputation / review score trends",
      subtitle: `${fromDate} → ${toDate}`,
      kpis: [
        { label: "Reviews", value: summary.review_count ?? 0 },
        { label: "Avg rating", value: summary.avg_rating ?? "0" },
        { label: "Response rate %", value: summary.response_rate ?? 0 },
      ],
      sheets: [
        {
          name: "By date",
          headers: ["Date", "Reviews", "Avg rating", "Responded", "Response %"],
          rows: byDate.map((r) => [
            r.date, r.review_count, r.avg_rating, r.responded_count, r.response_rate,
          ] as ReportCell[]),
        },
        {
          name: "By provider",
          headers: ["Provider", "Reviews", "Avg rating", "Responded", "Response %"],
          rows: byProvider.map((r) => [
            r.provider, r.review_count, r.avg_rating, r.responded_count, r.response_rate,
          ] as ReportCell[]),
        },
      ],
    };
  }

  return (
    <ReportPageShell
      title="Reputation / review score trends"
      subtitle="Average score, volume, and response rate by day and provider"
      actions={
        <div className="flex flex-col items-end gap-2">
          <Button asChild variant="outline" size="sm">
            <Link href="/app/hotel/reputation">Manage reviews</Link>
          </Button>
          <div className="flex flex-wrap items-end gap-3">
            <ReportDateRange fromDate={fromDate} toDate={toDate} onFromChange={setFromDate} onToChange={setToDate} />
            <ReportExportButtons disabled={!ready} filename={`reputation-trends-${fromDate}`} buildDoc={buildExportDoc} />
          </div>
        </div>
      }
    >
      {!canView ? (
        <p className="text-sm text-muted-foreground">Report access required.</p>
      ) : q.isLoading ? (
        <div className="flex h-48 items-center justify-center"><Loader2 className="h-6 w-6 animate-spin text-muted-foreground" /></div>
      ) : q.isError ? (
        <Card><CardContent className="p-6 text-sm text-destructive">Could not load trends.</CardContent></Card>
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-4">
            {[
              { label: "Reviews", value: String(summary.review_count ?? 0) },
              { label: "Avg rating", value: String(summary.avg_rating ?? "—") },
              { label: "Responded", value: String(summary.responded_count ?? 0) },
              { label: "Response rate", value: `${String(summary.response_rate ?? 0)}%` },
            ].map((c) => (
              <Card key={c.label}>
                <CardHeader className="pb-2"><CardTitle className="text-sm font-medium text-muted-foreground">{c.label}</CardTitle></CardHeader>
                <CardContent><div className="text-2xl font-semibold tabular-nums text-gold-700 dark:text-gold-400">{c.value}</div></CardContent>
              </Card>
            ))}
          </div>
          <Card>
            <CardHeader><CardTitle className="text-base">By date</CardTitle></CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Date</TableHead>
                    <TableHead className="text-right">Reviews</TableHead>
                    <TableHead className="text-right">Avg</TableHead>
                    <TableHead className="text-right">Response %</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {byDate.length === 0 ? (
                    <TableRow><TableCell colSpan={4} className="text-muted-foreground">No reviews in range. Add reviews under Reputation.</TableCell></TableRow>
                  ) : byDate.map((r) => (
                    <TableRow key={String(r.date)}>
                      <TableCell>{String(r.date)}</TableCell>
                      <TableCell className="text-right tabular-nums">{String(r.review_count)}</TableCell>
                      <TableCell className="text-right tabular-nums">{String(r.avg_rating)}</TableCell>
                      <TableCell className="text-right tabular-nums">{String(r.response_rate)}%</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle className="text-base">By provider</CardTitle></CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Provider</TableHead>
                    <TableHead className="text-right">Reviews</TableHead>
                    <TableHead className="text-right">Avg</TableHead>
                    <TableHead className="text-right">Response %</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {byProvider.length === 0 ? (
                    <TableRow><TableCell colSpan={4} className="text-muted-foreground">No providers.</TableCell></TableRow>
                  ) : byProvider.map((r) => (
                    <TableRow key={String(r.provider)}>
                      <TableCell className="font-medium">{String(r.provider)}</TableCell>
                      <TableCell className="text-right tabular-nums">{String(r.review_count)}</TableCell>
                      <TableCell className="text-right tabular-nums">{String(r.avg_rating)}</TableCell>
                      <TableCell className="text-right tabular-nums">{String(r.response_rate)}%</TableCell>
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
