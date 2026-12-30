"use client";

import { useMemo, useState } from "react";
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
import { useAuth } from "@/lib/auth";
import { useHotelPermissions } from "@/lib/rbac";
import { useToast } from "@/components/toast-provider";
import {
  createInboxThread, getInboxThread, listInboxThreads,
  patchInboxThread, replyInboxThread,
} from "@/lib/guest-messaging-api";
import { Loader2 } from "lucide-react";

export default function GuestInboxPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const { showToast } = useToast();
  const qc = useQueryClient();
  const canView = perms.canSeeFrontDesk || perms.canSeeFolios || perms.canManageHotel;
  const canWrite = perms.canWriteBookings || perms.canManageHotel;

  const [statusFilter, setStatusFilter] = useState("open");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [reply, setReply] = useState("");
  const [newFrom, setNewFrom] = useState("");
  const [newBody, setNewBody] = useState("");
  const [newChannel, setNewChannel] = useState("email");
  const [busy, setBusy] = useState(false);

  const listQ = useQuery({
    queryKey: ["inbox-threads", statusFilter],
    queryFn: () => listInboxThreads({
      status: statusFilter === "all" ? undefined : statusFilter,
      limit: 80,
    }),
    enabled: canView,
    refetchInterval: 20_000,
  });
  const threads = useMemo(
    () => (Array.isArray(listQ.data?.threads) ? listQ.data.threads : []),
    [listQ.data],
  );

  const detailQ = useQuery({
    queryKey: ["inbox-thread", selectedId],
    queryFn: () => getInboxThread(selectedId!),
    enabled: !!selectedId,
  });
  const messages = useMemo(
    () => (Array.isArray(detailQ.data?.messages) ? detailQ.data.messages : []),
    [detailQ.data],
  );

  async function sendReply() {
    if (!selectedId || !reply.trim()) return;
    setBusy(true);
    try {
      await replyInboxThread(selectedId, reply.trim(), true);
      setReply("");
      showToast({ type: "success", message: "Reply sent" });
      await qc.invalidateQueries({ queryKey: ["inbox-thread", selectedId] });
      await qc.invalidateQueries({ queryKey: ["inbox-threads"] });
    } catch (err) {
      showToast({ type: "error", message: err instanceof Error ? err.message : "Reply failed" });
    } finally {
      setBusy(false);
    }
  }

  async function logInquiry() {
    if (!newBody.trim()) return;
    setBusy(true);
    try {
      const res = await createInboxThread({
        channel: newChannel,
        external_address: newFrom || undefined,
        body: newBody.trim(),
        subject: "Guest inquiry",
      });
      setNewBody("");
      setNewFrom("");
      setSelectedId(String(res.thread?.id || ""));
      showToast({ type: "success", message: "Inquiry logged" });
      await qc.invalidateQueries({ queryKey: ["inbox-threads"] });
    } catch (err) {
      showToast({ type: "error", message: err instanceof Error ? err.message : "Could not create" });
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex flex-1 flex-col">
      <header className="flex h-14 items-center gap-2 border-b border-gold-100 bg-background px-4 dark:border-border">
        <SidebarTrigger />
        <Separator orientation="vertical" className="h-6" />
        <h1 className="text-lg font-semibold">Guest inbox</h1>
        <div className="ml-auto flex items-center gap-2">
          <ConnectionStatus />
          <ThemeToggle />
          <ChatToggleButton />
        </div>
      </header>
      <div className="flex-1 space-y-6 p-4 sm:p-6">
        <HotelOpsHeader
          title="Guest messaging inbox"
          subtitle="Email / WhatsApp inquiries and staff replies"
          perms={perms}
        />
        {!canView ? (
          <p className="text-sm text-muted-foreground">Inbox access required.</p>
        ) : (
          <div className="grid gap-6 lg:grid-cols-[1fr_1.2fr]">
            <div className="space-y-4">
              <Card>
                <CardHeader className="flex flex-row items-center justify-between space-y-0">
                  <CardTitle className="text-base">Threads</CardTitle>
                  <Select value={statusFilter} onValueChange={setStatusFilter}>
                    <SelectTrigger className="w-[130px]"><SelectValue /></SelectTrigger>
                    <SelectContent>
                      <SelectItem value="open">Open</SelectItem>
                      <SelectItem value="pending">Pending</SelectItem>
                      <SelectItem value="closed">Closed</SelectItem>
                      <SelectItem value="all">All</SelectItem>
                    </SelectContent>
                  </Select>
                </CardHeader>
                <CardContent className="space-y-2 max-h-[420px] overflow-auto">
                  {listQ.isLoading ? (
                    <Loader2 className="h-5 w-5 animate-spin" />
                  ) : threads.length === 0 ? (
                    <p className="text-sm text-muted-foreground">No threads.</p>
                  ) : threads.map((t: Record<string, unknown>) => (
                    <button
                      key={String(t.id)}
                      type="button"
                      onClick={() => setSelectedId(String(t.id))}
                      className={`w-full rounded-md border px-3 py-2 text-left text-sm hover:bg-gold-100/60 dark:hover:bg-gold-400/10 ${
                        selectedId === t.id
                          ? "border-gold-600 bg-gold-100 dark:border-gold-400 dark:bg-gold-400/15"
                          : ""
                      }`}
                    >
                      <div className="flex items-center gap-2">
                        <Badge
                          variant="outline"
                          className="border-gold-600/40 bg-gold-100 text-gold-700 dark:bg-gold-400/15 dark:text-gold-400"
                        >
                          {String(t.channel)}
                        </Badge>
                        <Badge
                          variant="outline"
                          className={
                            String(t.status) === "closed"
                              ? "border-forest-700/40 bg-forest-50 text-forest-800 dark:bg-forest-800 dark:text-ivory"
                              : "border-gold-600/40 bg-gold-100 text-gold-700 dark:bg-gold-400/15 dark:text-gold-400"
                          }
                        >
                          {String(t.status)}
                        </Badge>
                        <span className="truncate font-medium">
                          {String(t.guest_name || t.external_address || "Guest")}
                        </span>
                      </div>
                      <div className="mt-1 truncate text-xs text-muted-foreground">
                        {String(t.subject || "")} · {String(t.last_message_at || t.created_at || "")}
                      </div>
                    </button>
                  ))}
                </CardContent>
              </Card>
              {canWrite ? (
                <Card>
                  <CardHeader><CardTitle className="text-base">Log inquiry</CardTitle></CardHeader>
                  <CardContent className="space-y-3">
                    <div className="grid gap-3 sm:grid-cols-2">
                      <div>
                        <Label className="text-xs">Channel</Label>
                        <Select value={newChannel} onValueChange={setNewChannel}>
                          <SelectTrigger><SelectValue /></SelectTrigger>
                          <SelectContent>
                            <SelectItem value="email">Email</SelectItem>
                            <SelectItem value="whatsapp">WhatsApp</SelectItem>
                            <SelectItem value="sms">SMS</SelectItem>
                            <SelectItem value="phone">Phone</SelectItem>
                            <SelectItem value="other">Other</SelectItem>
                          </SelectContent>
                        </Select>
                      </div>
                      <div>
                        <Label className="text-xs">From</Label>
                        <Input value={newFrom} onChange={(e) => setNewFrom(e.target.value)} placeholder="email or phone" />
                      </div>
                    </div>
                    <Textarea value={newBody} onChange={(e) => setNewBody(e.target.value)} rows={3} placeholder="Guest message…" />
                    <Button disabled={busy || !newBody.trim()} onClick={logInquiry}>Log inquiry</Button>
                  </CardContent>
                </Card>
              ) : null}
            </div>
            <Card>
              <CardHeader className="flex flex-row items-center justify-between">
                <CardTitle className="text-base">Conversation</CardTitle>
                {selectedId && canWrite ? (
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={async () => {
                      await patchInboxThread(selectedId, "closed");
                      await qc.invalidateQueries({ queryKey: ["inbox-threads"] });
                      showToast({ type: "success", message: "Thread closed" });
                    }}
                  >
                    Close
                  </Button>
                ) : null}
              </CardHeader>
              <CardContent className="space-y-4">
                {!selectedId ? (
                  <p className="text-sm text-muted-foreground">Select a thread.</p>
                ) : detailQ.isLoading ? (
                  <Loader2 className="h-5 w-5 animate-spin" />
                ) : (
                  <>
                    <div className="max-h-[360px] space-y-2 overflow-auto rounded-md border p-3">
                      {messages.length === 0 ? (
                        <p className="text-sm text-muted-foreground">No messages yet.</p>
                      ) : messages.map((m: Record<string, unknown>) => (
                        <div
                          key={String(m.id)}
                          className={`rounded-md px-3 py-2 text-sm ${
                            m.direction === "outbound"
                              ? "ml-6 bg-gold-100 text-forest-800 dark:bg-gold-400/15 dark:text-ivory"
                              : "mr-6 bg-muted"
                          }`}
                        >
                          <div className="mb-1 text-[10px] uppercase tracking-wide text-muted-foreground">
                            {String(m.direction)} · {String(m.created_at || "")}
                          </div>
                          <div className="whitespace-pre-wrap">{String(m.body)}</div>
                        </div>
                      ))}
                    </div>
                    {canWrite ? (
                      <div className="space-y-2">
                        <Textarea
                          value={reply}
                          onChange={(e) => setReply(e.target.value)}
                          rows={3}
                          placeholder="Write a reply…"
                        />
                        <Button disabled={busy || !reply.trim()} onClick={sendReply}>
                          {busy ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : null}
                          Send reply
                        </Button>
                      </div>
                    ) : null}
                  </>
                )}
              </CardContent>
            </Card>
          </div>
        )}
      </div>
    </div>
  );
}
