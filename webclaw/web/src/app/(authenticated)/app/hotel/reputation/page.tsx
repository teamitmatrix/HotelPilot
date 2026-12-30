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
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from "@/components/ui/select";
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table";
import { useAuth } from "@/lib/auth";
import { useHotelPermissions } from "@/lib/rbac";
import { useToast } from "@/components/toast-provider";
import { monthStartIso, todayIso } from "@/components/hotel/report-page-shell";
import {
  listReputationConnections, listReviews, respondToReview, saveReputationConnection,
  saveReview, syncReviews,
} from "@/lib/p3-api";
import { Loader2 } from "lucide-react";

export default function ReputationPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const { showToast } = useToast();
  const qc = useQueryClient();
  const canView = perms.canSeeFrontDesk || perms.canGenerateReports || perms.canManageHotel;
  const canWrite = perms.canWriteBookings || perms.canManageHotel;

  const [provider, setProvider] = useState("stub");
  const [rating, setRating] = useState("5");
  const [author, setAuthor] = useState("");
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [responseDrafts, setResponseDrafts] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);

  const connQ = useQuery({
    queryKey: ["reputation-connections"],
    queryFn: listReputationConnections,
    enabled: canView,
  });
  const connections = useMemo(
    () => (Array.isArray(connQ.data?.connections) ? connQ.data.connections : []),
    [connQ.data],
  );

  const reviewsQ = useQuery({
    queryKey: ["reputation-reviews"],
    queryFn: () => listReviews({ from_date: monthStartIso(), to_date: todayIso() }),
    enabled: canView,
  });
  const reviews = useMemo(
    () => (Array.isArray(reviewsQ.data?.reviews) ? reviewsQ.data.reviews : []),
    [reviewsQ.data],
  );
  const summary = (reviewsQ.data?.summary || {}) as Record<string, unknown>;

  return (
    <div className="flex flex-1 flex-col">
      <header className="flex h-14 items-center gap-2 border-b border-gold-100 bg-background px-4 dark:border-border">
        <SidebarTrigger />
        <Separator orientation="vertical" className="h-6" />
        <h1 className="text-lg font-semibold">Reputation</h1>
        <div className="ml-auto flex items-center gap-2">
          <ConnectionStatus />
          <ThemeToggle />
          <ChatToggleButton />
        </div>
      </header>
      <div className="flex-1 space-y-6 p-6">
        <HotelOpsHeader
          title="Reputation & reviews"
          subtitle="Connect review sources, capture guest feedback, and respond"
          perms={perms}
          actions={
            <Button asChild variant="outline" size="sm">
              <Link href="/app/hotel/reports/reputation-trends">Trends report</Link>
            </Button>
          }
        />
        {!canView ? (
          <p className="text-sm text-muted-foreground">Access required.</p>
        ) : (
          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader><CardTitle className="text-base">Connections</CardTitle></CardHeader>
              <CardContent className="space-y-4">
                {canWrite ? (
                  <div className="flex flex-wrap gap-2">
                    <Select value={provider} onValueChange={setProvider}>
                      <SelectTrigger className="w-[180px]"><SelectValue /></SelectTrigger>
                      <SelectContent>
                        <SelectItem value="stub">Stub (sample sync)</SelectItem>
                        <SelectItem value="manual">Manual only</SelectItem>
                        <SelectItem value="google">Google</SelectItem>
                        <SelectItem value="booking_com">Booking.com</SelectItem>
                        <SelectItem value="tripadvisor">Tripadvisor</SelectItem>
                      </SelectContent>
                    </Select>
                    <Button
                      disabled={busy}
                      onClick={async () => {
                        setBusy(true);
                        try {
                          await saveReputationConnection({ provider, status: "connected" });
                          await qc.invalidateQueries({ queryKey: ["reputation-connections"] });
                          showToast({ type: "success", message: "Connection saved" });
                        } catch (err) {
                          showToast({ type: "error", message: err instanceof Error ? err.message : "Failed" });
                        } finally {
                          setBusy(false);
                        }
                      }}
                    >
                      Save connection
                    </Button>
                    <Button
                      variant="outline"
                      disabled={busy}
                      onClick={async () => {
                        setBusy(true);
                        try {
                          const res = await syncReviews();
                          await qc.invalidateQueries({ queryKey: ["reputation-reviews"] });
                          await qc.invalidateQueries({ queryKey: ["reputation-connections"] });
                          showToast({
                            type: "success",
                            message: String(res.message || `Synced (${res.inserted_reviews || 0} new)`),
                          });
                        } catch (err) {
                          showToast({ type: "error", message: err instanceof Error ? err.message : "Failed" });
                        } finally {
                          setBusy(false);
                        }
                      }}
                    >
                      Run stub sync
                    </Button>
                  </div>
                ) : null}
                <div className="space-y-2">
                  {connections.length === 0 ? (
                    <p className="text-sm text-muted-foreground">No connections yet.</p>
                  ) : connections.map((c: Record<string, unknown>) => (
                    <div key={String(c.id)} className="flex items-center justify-between rounded-md border px-3 py-2 text-sm">
                      <span className="font-medium">{String(c.provider)}</span>
                      <Badge
                        variant="outline"
                        className={
                          c.status === "connected"
                            ? "border-forest-700/40 bg-forest-50 text-forest-800 dark:bg-forest-800 dark:text-ivory"
                            : "border-gold-600/40 bg-gold-100 text-gold-700 dark:bg-gold-400/15 dark:text-gold-400"
                        }
                      >
                        {String(c.status)}
                      </Badge>
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader><CardTitle className="text-base">Add manual review</CardTitle></CardHeader>
              <CardContent className="space-y-3">
                {!canWrite ? (
                  <p className="text-sm text-muted-foreground">Write access required.</p>
                ) : (
                  <>
                    <div className="grid grid-cols-2 gap-2">
                      <div>
                        <Label className="text-xs">Rating</Label>
                        <Input value={rating} onChange={(e) => setRating(e.target.value)} />
                      </div>
                      <div>
                        <Label className="text-xs">Author</Label>
                        <Input value={author} onChange={(e) => setAuthor(e.target.value)} />
                      </div>
                    </div>
                    <div>
                      <Label className="text-xs">Title</Label>
                      <Input value={title} onChange={(e) => setTitle(e.target.value)} />
                    </div>
                    <div>
                      <Label className="text-xs">Body</Label>
                      <Textarea value={body} onChange={(e) => setBody(e.target.value)} rows={3} />
                    </div>
                    <Button
                      disabled={busy || !rating}
                      onClick={async () => {
                        setBusy(true);
                        try {
                          await saveReview({
                            provider: "manual",
                            rating,
                            author_name: author || undefined,
                            title: title || undefined,
                            body: body || undefined,
                            reviewed_at: todayIso(),
                          });
                          setAuthor(""); setTitle(""); setBody(""); setRating("5");
                          await qc.invalidateQueries({ queryKey: ["reputation-reviews"] });
                          showToast({ type: "success", message: "Review saved" });
                        } catch (err) {
                          showToast({ type: "error", message: err instanceof Error ? err.message : "Failed" });
                        } finally {
                          setBusy(false);
                        }
                      }}
                    >
                      Save review
                    </Button>
                  </>
                )}
              </CardContent>
            </Card>

            <Card className="lg:col-span-2">
              <CardHeader>
                <CardTitle className="text-base">
                  Inbox · avg {String(summary.avg_rating ?? "—")} · {String(summary.review_count ?? 0)} reviews
                </CardTitle>
              </CardHeader>
              <CardContent>
                {reviewsQ.isLoading ? <Loader2 className="h-5 w-5 animate-spin" /> : (
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>When</TableHead>
                        <TableHead>Provider</TableHead>
                        <TableHead>Rating</TableHead>
                        <TableHead>Guest</TableHead>
                        <TableHead>Review</TableHead>
                        <TableHead>Status</TableHead>
                        <TableHead></TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {reviews.length === 0 ? (
                        <TableRow><TableCell colSpan={7} className="text-muted-foreground">No reviews this month.</TableCell></TableRow>
                      ) : reviews.map((r: Record<string, unknown>) => (
                        <TableRow key={String(r.id)}>
                          <TableCell className="whitespace-nowrap text-sm">{String(r.reviewed_at || "").slice(0, 10)}</TableCell>
                          <TableCell>{String(r.provider)}</TableCell>
                          <TableCell className="tabular-nums font-medium text-gold-700 dark:text-gold-400">{String(r.rating)}</TableCell>
                          <TableCell>{String(r.author_name || "—")}</TableCell>
                          <TableCell className="max-w-[240px]">
                            <div className="truncate font-medium text-sm">{String(r.title || "")}</div>
                            <div className="truncate text-xs text-muted-foreground">{String(r.body || "")}</div>
                          </TableCell>
                          <TableCell>
                            <Badge
                              variant="outline"
                              className={
                                String(r.status) === "responded" || String(r.status) === "closed"
                                  ? "border-forest-700/40 bg-forest-50 text-forest-800 dark:bg-forest-800 dark:text-ivory"
                                  : "border-gold-600/40 bg-gold-100 text-gold-700 dark:bg-gold-400/15 dark:text-gold-400"
                              }
                            >
                              {String(r.status)}
                            </Badge>
                          </TableCell>
                          <TableCell>
                            {canWrite && r.status === "open" ? (
                              <div className="flex min-w-[200px] flex-col gap-1">
                                <Input
                                  placeholder="Response…"
                                  value={responseDrafts[String(r.id)] || ""}
                                  onChange={(e) =>
                                    setResponseDrafts((prev) => ({ ...prev, [String(r.id)]: e.target.value }))
                                  }
                                />
                                <Button
                                  size="sm"
                                  disabled={busy || !(responseDrafts[String(r.id)] || "").trim()}
                                  onClick={async () => {
                                    setBusy(true);
                                    try {
                                      await respondToReview(String(r.id), responseDrafts[String(r.id)] || "");
                                      await qc.invalidateQueries({ queryKey: ["reputation-reviews"] });
                                      showToast({ type: "success", message: "Response saved" });
                                    } catch (err) {
                                      showToast({ type: "error", message: err instanceof Error ? err.message : "Failed" });
                                    } finally {
                                      setBusy(false);
                                    }
                                  }}
                                >
                                  Respond
                                </Button>
                              </div>
                            ) : r.response_body ? (
                              <span className="text-xs text-muted-foreground line-clamp-2">{String(r.response_body)}</span>
                            ) : null}
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                )}
              </CardContent>
            </Card>
          </div>
        )}
      </div>
    </div>
  );
}
