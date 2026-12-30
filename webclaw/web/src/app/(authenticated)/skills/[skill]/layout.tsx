"use client";

import { useEffect, useMemo } from "react";
import { useParams, usePathname, useRouter } from "next/navigation";
import { Separator } from "@/components/ui/separator";
import { SidebarTrigger } from "@/components/ui/sidebar";
import { Badge } from "@/components/ui/badge";
import { ChatToggleButton } from "@/components/chat-panel";
import { ThemeToggle } from "@/components/theme-toggle";
import { ConnectionStatus } from "@/components/connection-status";
import { BreadcrumbNav, type BreadcrumbItem } from "@/components/breadcrumb-nav";
import { skillDisplayName } from "@/lib/api";
import { useUIConfig } from "@/lib/ui-config";
import { useChat } from "@/lib/chat";
import { entityLabel } from "@/lib/entity-routing";
import { isHotelUser, useAuth } from "@/lib/auth";
import { hospitalityclawAppPath } from "@/lib/hotel-route-map";

export default function SkillLayout({ children }: { children: React.ReactNode }) {
  const params = useParams();
  const pathname = usePathname();
  const router = useRouter();
  const { user, loading } = useAuth();
  const skill = params.skill as string;
  const displayName = skillDisplayName(skill);
  const { config: uiConfig } = useUIConfig(skill);
  const { setPageContext } = useChat();

  // Hotel staff land on /app/hotel/* — never the raw hospitalityclaw skill UI.
  useEffect(() => {
    if (loading || !user || !isHotelUser(user)) return;
    if (skill !== "hospitalityclaw") return;
    const target = hospitalityclawAppPath(pathname);
    if (target) router.replace(target);
  }, [loading, user, skill, pathname, router]);

  useEffect(() => {
    setPageContext({ skill, view: "dashboard" });
  }, [skill, setPageContext]);

  const breadcrumbItems = useMemo((): BreadcrumbItem[] => {
    const items: BreadcrumbItem[] = [];
    const entitySlug = params.entity as string | undefined;
    const entityId = params.id as string | undefined;

    if (entitySlug) {
      items.push({ label: displayName, href: `/skills/${skill}` });
      const eLabel = entityLabel(entitySlug, uiConfig);
      if (entityId) {
        items.push({ label: eLabel, href: `/skills/${skill}/${entitySlug}` });
        if (pathname.endsWith("/edit")) {
          items.push({ label: "Edit" });
        } else if (pathname.endsWith("/new")) {
          items.push({ label: "New" });
        } else {
          items.push({ label: entityId.length > 12 ? entityId.slice(0, 8) + "…" : entityId });
        }
      } else if (pathname.endsWith("/new")) {
        items.push({ label: eLabel, href: `/skills/${skill}/${entitySlug}` });
        items.push({ label: "New" });
      } else {
        items.push({ label: eLabel });
      }
    } else if (pathname.endsWith("/actions")) {
      items.push({ label: displayName, href: `/skills/${skill}` });
      items.push({ label: "Action Runner" });
    } else {
      items.push({ label: displayName });
    }
    return items;
  }, [displayName, skill, params.entity, params.id, pathname, uiConfig]);

  if (!loading && user && isHotelUser(user) && skill === "hospitalityclaw") {
    return (
      <div className="flex min-h-[40vh] items-center justify-center text-sm text-muted-foreground">
        Opening hotel workspace…
      </div>
    );
  }

  return (
    <div className="flex flex-col h-full">
      <header className="flex h-14 items-center gap-4 border-b border-gold-100 bg-background px-6 shrink-0 dark:border-border">
        <SidebarTrigger />
        <Separator orientation="vertical" className="h-6" />
        <BreadcrumbNav items={breadcrumbItems} />
        <div className="ml-auto flex items-center gap-2">
          <ConnectionStatus />
          {uiConfig && (
            <Badge variant="secondary" className="text-[10px] gap-1">
              <span className="h-1.5 w-1.5 rounded-full bg-gold-600 dark:bg-gold-400 inline-block" />
              UI
            </Badge>
          )}
          <ThemeToggle />
          <ChatToggleButton />
        </div>
      </header>
      <div className="flex-1 overflow-auto">
        {children}
      </div>
    </div>
  );
}
