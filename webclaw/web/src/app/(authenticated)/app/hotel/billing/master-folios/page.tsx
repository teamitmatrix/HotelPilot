"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from "@/components/ui/select";
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table";
import { SidebarTrigger } from "@/components/ui/sidebar";
import { Separator } from "@/components/ui/separator";
import { ChatToggleButton } from "@/components/chat-panel";
import { ThemeToggle } from "@/components/theme-toggle";
import { ConnectionStatus } from "@/components/connection-status";
import { HotelOpsHeader } from "@/components/hotel/hotel-ops-header";
import { useAuth } from "@/lib/auth";
import { useHotelPermissions } from "@/lib/rbac";
import { useEntityList } from "@/lib/hooks";
import { useToast } from "@/components/toast-provider";
import { SKILL, type Hotel, formatMoney, hotelCurrency, itemsFrom } from "@/lib/hospitality";
import {
  createMasterFolio, getMasterFolio, listAccounts, listMasterFolios, saveAccount,
  transferChargeToMaster,
} from "@/lib/master-folios-api";
import { ArrowLeft, Loader2, Plus } from "lucide-react";

export default function MasterFoliosPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const { showToast } = useToast();
  const queryClient = useQueryClient();
  const canEdit = perms.canWriteFolios || perms.canManageHotel;

  const hotelsQ = useEntityList(SKILL, "list-hotels", { limit: "20" }, { enabled: perms.canSeeFolios });
  const hotels = itemsFrom<Hotel>(hotelsQ.data, "hotels");
  const hotelId = hotels[0]?.id ?? "";
  const currency = hotelCurrency(hotels[0]?.currency);

  const accountsQ = useQuery({
    queryKey: ["company-accounts", hotelId],
    queryFn: () => listAccounts(hotelId || undefined),
    enabled: perms.canSeeFolios && !!hotelId,
  });
  const foliosQ = useQuery({
    queryKey: ["master-folios", hotelId],
    queryFn: () => listMasterFolios(hotelId || undefined),
    enabled: perms.canSeeFolios && !!hotelId,
  });

  const accounts = useMemo(
    () => (Array.isArray(accountsQ.data?.accounts) ? accountsQ.data.accounts : []),
    [accountsQ.data],
  );
  const folios = useMemo(
    () => (Array.isArray(foliosQ.data?.folios) ? foliosQ.data.folios : []),
    [foliosQ.data],
  );

  const [selectedId, setSelectedId] = useState<string | null>(null);
  const detailQ = useQuery({
    queryKey: ["master-folio", selectedId],
    queryFn: () => getMasterFolio(selectedId!),
    enabled: !!selectedId,
  });
  const detail = detailQ.data?.folio;

  const [accName, setAccName] = useState("");
  const [accType, setAccType] = useState("company");
  const [companyName, setCompanyName] = useState("");
  const [accountId, setAccountId] = useState("");
  const [chargeId, setChargeId] = useState("");

  async function refresh() {
    await queryClient.invalidateQueries({ queryKey: ["company-accounts"] });
    await queryClient.invalidateQueries({ queryKey: ["master-folios"] });
    if (selectedId) await queryClient.invalidateQueries({ queryKey: ["master-folio", selectedId] });
  }

  return (
    <div className="flex flex-1 flex-col">
      <header className="flex h-14 items-center gap-2 border-b border-gold-100 bg-background px-4 dark:border-border">
        <SidebarTrigger />
        <Separator orientation="vertical" className="h-6" />
        <h1 className="text-lg font-semibold">Master folios</h1>
        <div className="ml-auto flex items-center gap-2">
          <ConnectionStatus />
          <ThemeToggle />
          <ChatToggleButton />
        </div>
      </header>
      <div className="flex-1 space-y-6 p-6">
        <HotelOpsHeader
          title="Master / city ledger folios"
          subtitle="Company accounts, master folios, and charge routing from guest folios"
          perms={perms}
          actions={
            <Button asChild variant="outline">
              <Link href="/app/hotel/billing">
                <ArrowLeft className="mr-2 h-4 w-4" />
                Billing
              </Link>
            </Button>
          }
        />

        {!perms.canSeeFolios ? (
          <p className="text-sm text-muted-foreground">Folio access required.</p>
        ) : (
          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader><CardTitle className="text-base">Company / TA accounts</CardTitle></CardHeader>
              <CardContent className="space-y-3">
                {canEdit ? (
                  <div className="flex flex-wrap gap-2">
                    <Input placeholder="Account name" value={accName} onChange={(e) => setAccName(e.target.value)} className="max-w-[180px]" />
                    <Select value={accType} onValueChange={setAccType}>
                      <SelectTrigger className="w-[140px]"><SelectValue /></SelectTrigger>
                      <SelectContent>
                        <SelectItem value="company">Company</SelectItem>
                        <SelectItem value="travel_agent">Travel agent</SelectItem>
                        <SelectItem value="other">Other</SelectItem>
                      </SelectContent>
                    </Select>
                    <Button
                      size="sm"
                      onClick={async () => {
                        try {
                          await saveAccount({ hotel_id: hotelId, name: accName, account_type: accType });
                          setAccName("");
                          await refresh();
                          showToast({ type: "success", message: "Account saved" });
                        } catch (err) {
                          showToast({ type: "error", message: err instanceof Error ? err.message : "Failed" });
                        }
                      }}
                      disabled={!accName}
                    >
                      <Plus className="mr-1 h-3.5 w-3.5" /> Add
                    </Button>
                  </div>
                ) : null}
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Name</TableHead>
                      <TableHead>Type</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {accounts.length === 0 ? (
                      <TableRow><TableCell colSpan={2} className="text-muted-foreground">No accounts yet.</TableCell></TableRow>
                    ) : (
                      accounts.map((a: Record<string, unknown>) => (
                        <TableRow key={String(a.id)}>
                          <TableCell className="font-medium">{String(a.name)}</TableCell>
                          <TableCell className="capitalize">{String(a.account_type).replace(/_/g, " ")}</TableCell>
                        </TableRow>
                      ))
                    )}
                  </TableBody>
                </Table>
              </CardContent>
            </Card>

            <Card>
              <CardHeader><CardTitle className="text-base">Master folios</CardTitle></CardHeader>
              <CardContent className="space-y-3">
                {canEdit ? (
                  <div className="flex flex-wrap gap-2">
                    <Input placeholder="Company name" value={companyName} onChange={(e) => setCompanyName(e.target.value)} className="max-w-[160px]" />
                    <Select value={accountId || "__none__"} onValueChange={(v) => setAccountId(v === "__none__" ? "" : v)}>
                      <SelectTrigger className="w-[160px]"><SelectValue placeholder="Account" /></SelectTrigger>
                      <SelectContent>
                        <SelectItem value="__none__">No account</SelectItem>
                        {accounts.map((a: Record<string, unknown>) => (
                          <SelectItem key={String(a.id)} value={String(a.id)}>{String(a.name)}</SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                    <Button
                      size="sm"
                      onClick={async () => {
                        try {
                          const res = await createMasterFolio({
                            hotel_id: hotelId,
                            company_name: companyName || undefined,
                            account_id: accountId || undefined,
                            folio_kind: "master",
                          });
                          setCompanyName("");
                          await refresh();
                          if (res.folio?.id) setSelectedId(String(res.folio.id));
                          showToast({ type: "success", message: "Master folio created" });
                        } catch (err) {
                          showToast({ type: "error", message: err instanceof Error ? err.message : "Failed" });
                        }
                      }}
                      disabled={!companyName && !accountId}
                    >
                      Create master
                    </Button>
                  </div>
                ) : null}
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Company</TableHead>
                      <TableHead>Kind</TableHead>
                      <TableHead className="text-right">Balance</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {folios.length === 0 ? (
                      <TableRow><TableCell colSpan={3} className="text-muted-foreground">No master folios.</TableCell></TableRow>
                    ) : (
                      folios.map((f: Record<string, unknown>) => (
                        <TableRow
                          key={String(f.id)}
                          className={`cursor-pointer ${selectedId === String(f.id) ? "bg-gold-100 dark:bg-gold-400/15" : ""}`}
                          onClick={() => setSelectedId(String(f.id))}
                        >
                          <TableCell className="font-medium">{String(f.company_name || "—")}</TableCell>
                          <TableCell>
                            <Badge variant="outline" className="border-gold-600/40 bg-gold-100 text-gold-700 dark:bg-gold-400/15 dark:text-gold-400">
                              {String(f.folio_kind)}
                            </Badge>
                          </TableCell>
                          <TableCell className="text-right tabular-nums text-gold-700 dark:text-gold-400">{formatMoney(f.balance, currency)}</TableCell>
                        </TableRow>
                      ))
                    )}
                  </TableBody>
                </Table>
              </CardContent>
            </Card>

            {selectedId ? (
              <Card className="lg:col-span-2">
                <CardHeader>
                  <CardTitle className="text-base">
                    {detail?.company_name || "Master folio"} · {formatMoney(detail?.balance, currency)}
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-4">
                  {detailQ.isLoading ? (
                    <Loader2 className="h-5 w-5 animate-spin" />
                  ) : (
                    <>
                      {canEdit ? (
                        <div className="flex flex-wrap items-end gap-2">
                          <div>
                            <Label className="text-xs">Transfer charge ID from guest folio</Label>
                            <Input className="mt-1 w-[280px]" value={chargeId} onChange={(e) => setChargeId(e.target.value)} placeholder="folio charge uuid" />
                          </div>
                          <Button
                            size="sm"
                            onClick={async () => {
                              try {
                                await transferChargeToMaster(selectedId, chargeId);
                                setChargeId("");
                                await refresh();
                                showToast({ type: "success", message: "Charge transferred" });
                              } catch (err) {
                                showToast({ type: "error", message: err instanceof Error ? err.message : "Failed" });
                              }
                            }}
                            disabled={!chargeId}
                          >
                            Transfer to master
                          </Button>
                        </div>
                      ) : null}
                      <Table>
                        <TableHeader>
                          <TableRow>
                            <TableHead>Posted</TableHead>
                            <TableHead>Description</TableHead>
                            <TableHead>Type</TableHead>
                            <TableHead className="text-right">Amount</TableHead>
                          </TableRow>
                        </TableHeader>
                        <TableBody>
                          {(detail?.charges || []).length === 0 ? (
                            <TableRow><TableCell colSpan={4} className="text-muted-foreground">No charges.</TableCell></TableRow>
                          ) : (
                            (detail?.charges || []).map((c: Record<string, unknown>) => (
                              <TableRow key={String(c.id)}>
                                <TableCell className="text-xs">{String(c.posting_date)}</TableCell>
                                <TableCell>{String(c.description)}</TableCell>
                                <TableCell>{String(c.charge_type)}</TableCell>
                                <TableCell className="text-right tabular-nums">{formatMoney(c.amount, currency)}</TableCell>
                              </TableRow>
                            ))
                          )}
                        </TableBody>
                      </Table>
                      {(detail?.child_folios || []).length > 0 ? (
                        <div>
                          <h3 className="mb-2 text-sm font-medium">Linked guest folios</h3>
                          <ul className="space-y-1 text-sm">
                            {(detail?.child_folios || []).map((c: Record<string, unknown>) => (
                              <li key={String(c.id)}>
                                {String(c.guest_name || c.id)} · {formatMoney(c.balance, currency)}
                              </li>
                            ))}
                          </ul>
                        </div>
                      ) : null}
                    </>
                  )}
                </CardContent>
              </Card>
            ) : null}
          </div>
        )}
      </div>
    </div>
  );
}
