"use client";

import { useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  ReportExportButtons,
  ReportPageShell,
} from "@/components/hotel/report-page-shell";
import { useAuth } from "@/lib/auth";
import { useHotelPermissions } from "@/lib/rbac";
import { getHkByFloor } from "@/lib/p1-reports-api";
import type { ReportExportDoc } from "@/lib/report-export";
import { Loader2 } from "lucide-react";

export default function HkByFloorReportPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const canView = perms.canGenerateReports || perms.canToggleRoomStatus;

  const q = useQuery({
    queryKey: ["hk-by-floor"],
    queryFn: () => getHkByFloor(),
    enabled: canView,
    refetchInterval: 15_000,
  });

  const floors = useMemo(
    () => (Array.isArray(q.data?.floors) ? q.data.floors : []),
    [q.data],
  );
  const summary = q.data?.summary || {};
  const ready = canView && !!q.data && !q.isLoading && !q.isError;

  function buildExportDoc(): ReportExportDoc | null {
    if (!ready) return null;
    return {
      title: "Housekeeping status by floor",
      subtitle: "Current snapshot",
      kpis: [
        { label: "Clean", value: summary.vacant ?? 0 },
        { label: "Dirty", value: summary.dirty ?? 0 },
        { label: "Occupied", value: summary.occupied ?? 0 },
        { label: "OOO", value: summary.out_of_order ?? 0 },
      ],
      sheets: [
        {
          name: "By floor",
          headers: ["Floor", "Clean", "Dirty", "Occupied", "OOO", "Assigned", "Total"],
          rows: floors.map((f: Record<string, unknown>) => [
            f.floor, f.vacant, f.dirty, f.occupied, f.out_of_order, f.assigned, f.total,
          ]),
        },
      ],
    };
  }

  return (
    <ReportPageShell
      title="Housekeeping status by floor"
      subtitle="Live clean / dirty / occupied / OOO counts per floor"
      actions={
        <ReportExportButtons disabled={!ready} filename="hk-by-floor" buildDoc={buildExportDoc} />
      }
    >
      {!canView ? (
        <p className="text-sm text-muted-foreground">Report access required.</p>
      ) : q.isLoading ? (
        <div className="flex h-48 items-center justify-center">
          <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
        </div>
      ) : q.isError ? (
        <Card>
          <CardContent className="p-6 text-sm text-destructive">Could not load HK by floor.</CardContent>
        </Card>
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
            {[
              { label: "Clean", value: String(summary.vacant ?? 0) },
              { label: "Dirty", value: String(summary.dirty ?? 0) },
              { label: "Occupied", value: String(summary.occupied ?? 0) },
              { label: "OOO", value: String(summary.out_of_order ?? 0) },
              { label: "Assigned", value: String(summary.assigned ?? 0) },
            ].map((c) => (
              <Card key={c.label}>
                <CardHeader className="pb-2">
                  <CardTitle className="text-sm font-medium text-muted-foreground">{c.label}</CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="text-2xl font-semibold tabular-nums text-gold-700 dark:text-gold-400">{c.value}</div>
                </CardContent>
              </Card>
            ))}
          </div>
          <Card>
            <CardHeader>
              <CardTitle className="text-base">By floor</CardTitle>
            </CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Floor</TableHead>
                    <TableHead className="text-right">Clean</TableHead>
                    <TableHead className="text-right">Dirty</TableHead>
                    <TableHead className="text-right">Occupied</TableHead>
                    <TableHead className="text-right">OOO</TableHead>
                    <TableHead className="text-right">Assigned</TableHead>
                    <TableHead className="text-right">Total</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {floors.length === 0 ? (
                    <TableRow>
                      <TableCell colSpan={7} className="text-muted-foreground">No rooms.</TableCell>
                    </TableRow>
                  ) : (
                    floors.map((f: Record<string, unknown>) => (
                      <TableRow key={String(f.floor)}>
                        <TableCell className="font-medium">{String(f.floor)}</TableCell>
                        <TableCell className="text-right tabular-nums">{String(f.vacant)}</TableCell>
                        <TableCell className="text-right tabular-nums">{String(f.dirty)}</TableCell>
                        <TableCell className="text-right tabular-nums">{String(f.occupied)}</TableCell>
                        <TableCell className="text-right tabular-nums">{String(f.out_of_order)}</TableCell>
                        <TableCell className="text-right tabular-nums">{String(f.assigned)}</TableCell>
                        <TableCell className="text-right tabular-nums">{String(f.total)}</TableCell>
                      </TableRow>
                    ))
                  )}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
        </div>
      )}
    </ReportPageShell>
  );
}
