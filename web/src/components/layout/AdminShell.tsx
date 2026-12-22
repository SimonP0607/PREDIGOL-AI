import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useRouterState } from "@tanstack/react-router";
import { ArrowLeft, ChevronDown, ChevronRight, Eye, Menu, Search, X } from "lucide-react";
import { cn } from "@/lib/utils";
import { t } from "@/lib/i18n";
import { useAuth } from "@/lib/auth/AuthProvider";
import { BrandMark } from "@/components/brand/Brand";
import {
  adminGroupOf,
  adminHome,
  adminNav,
  readFoldedAdminGroups,
  writeFoldedAdminGroups,
} from "./adminNav";
import { isActive, type NavItem } from "./nav";
import { AccountMenu, PreviewBanner } from "./HeaderControls";
import { useQuery } from "@tanstack/react-query";
import { StatusBadge } from "@/components/primitives/StatusBadge";
import { DataSourcesProvider } from "@/components/system/DataSources";
import { PageDataModeBadge } from "@/components/system/PageDataModeBadge";
import { DATA_MODE, LIVE_ENABLED } from "@/lib/api/mode";
import { live } from "@/lib/api/v1/queries";
import { formatTime, zoneAbbrev } from "@/lib/time";
import {
  CommandPalette,
  destinationFor,
  searchEmpty,
  useEntitySearch,
} from "@/components/system/CommandPalette";
import { StatusBarSpace } from "@/components/layout/StatusBarSpace";
import { addConsoleWords } from "@/admin/words";

addConsoleWords();

function AdminNavLink({
  item,
  pathname,
  onNavigate,
}: {
  item: NavItem;
  pathname: string;
  onNavigate?: (() => void) | undefined;
}) {
  const active = isActive(pathname, item.to, item.exact);
  const Icon = item.icon;
  return (
    <Link
      to={item.to}
      onClick={onNavigate}
      aria-current={active ? "page" : undefined}
      data-testid={`admin-nav-${item.to.split("/").pop() ?? ""}`}
      className={cn(
        "group flex items-center gap-2 rounded-md px-2 py-1.5 text-sm transition-colors pointer-coarse:min-h-11",
        active
          ? "bg-sidebar-accent text-sidebar-accent-foreground"
          : "text-sidebar-foreground hover:bg-sidebar-accent/60 hover:text-sidebar-accent-foreground",
      )}
    >
      <Icon
        aria-hidden
        className={cn("h-3.5 w-3.5", active ? "text-primary" : "text-subtle-foreground")}
      />
      {t(item.label)}
    </Link>
  );
}

function browserStore(): Storage | null {
  try {
    return typeof window === "undefined" ? null : window.localStorage;
  } catch {
    return null;
  }
}

function SidebarContent({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = useRouterState({ select: (s) => s.location.pathname });
  const current = adminGroupOf(pathname);
  // Folded groups are this browser's own: read after the first paint, so the server's page and the browser's agree.
  const [folded, setFolded] = useState<ReadonlySet<string>>(() => new Set());
  useEffect(() => setFolded(readFoldedAdminGroups(browserStore())), []);
  // Arriving at a page of a folded group opens it: the page on show is never hidden behind a remembered fold.
  useEffect(() => {
    if (!current) return;
    setFolded((prev) => {
      if (!prev.has(current)) return prev;
      const next = new Set(prev);
      next.delete(current);
      writeFoldedAdminGroups(browserStore(), next);
      return next;
    });
  }, [current]);
  const toggle = (key: string) => {
    const next = new Set(folded);
    if (next.has(key)) next.delete(key);
    else next.add(key);
    setFolded(next);
    writeFoldedAdminGroups(browserStore(), next);
  };
  return (
    <div className="flex h-full flex-col">
      <Link
        to="/admin/overview"
        onClick={onNavigate}
        className="flex items-center gap-2.5 border-b border-sidebar-border px-4 py-3.5"
      >
        <BrandMark size={32} />
        <div className="min-w-0">
          <div className="truncate font-display text-sm font-bold">
            Predi<span className="text-gold">Gol</span>
          </div>
          <div className="text-caption text-subtle-foreground">{t("admin.consoleTitle")}</div>
        </div>
      </Link>

      <nav aria-label={t("nav.adminNavigation")} className="flex-1 overflow-y-auto px-2 py-3">
        {/* «Resumen» above the groups, then five groups that fold (plan maestro UX/UI 2026, decision 12). */}
        <ul className="mb-3">
          <li>
            <AdminNavLink item={adminHome} pathname={pathname} onNavigate={onNavigate} />
          </li>
        </ul>
        {adminNav.map((group) => {
          const open = !folded.has(group.key);
          const listId = `admin-nav-group-${group.key}`;
          return (
            <div key={group.key} className="mb-2" data-testid={`admin-nav-group-${group.key}`}>
              <button
                type="button"
                aria-expanded={open}
                aria-controls={listId}
                onClick={() => toggle(group.key)}
                className="tap-y relative flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left text-label text-subtle-foreground transition-colors hover:text-sidebar-accent-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <span className="min-w-0 flex-1 truncate">{t(group.label)}</span>
                {open ? null : (
                  <span className="numeric text-micro font-semibold text-muted-foreground">
                    {group.items.length}
                  </span>
                )}
                {open ? (
                  <ChevronDown aria-hidden className="h-3.5 w-3.5 shrink-0" />
                ) : (
                  <ChevronRight aria-hidden className="h-3.5 w-3.5 shrink-0" />
                )}
              </button>
              <ul id={listId} hidden={!open} className="mt-0.5 space-y-0.5">
                {group.items.map((item) => (
                  <li key={item.to}>
                    <AdminNavLink item={item} pathname={pathname} onNavigate={onNavigate} />
                  </li>
                ))}
              </ul>
            </div>
          );
        })}
      </nav>

      <div className="space-y-2 border-t border-sidebar-border px-3 py-3">
        <Link
          to="/home"
          onClick={onNavigate}
          className="flex items-center gap-2 rounded-md px-2 py-1.5 text-sm text-muted-foreground hover:bg-sidebar-accent/60 hover:text-foreground pointer-coarse:min-h-11"
        >
          <ArrowLeft aria-hidden className="h-3.5 w-3.5" />
          {t("nav.backToApp")}
        </Link>
        <div className="flex items-center justify-between px-2">
          <span className="numeric text-caption text-subtle-foreground">local / {DATA_MODE}</span>
          <StatusBadge tone="brand">{t("admin.shell.shadow")}</StatusBadge>
        </div>
      </div>
    </div>
  );
}

function GlobalSearch({ onOpenPalette }: { onOpenPalette: () => void }) {
  const navigate = useNavigate();
  const [term, setTerm] = useState("");
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  const hits = useEntitySearch(term, 6);

  useEffect(() => {
    function onClick(e: MouseEvent) {
      if (box.current && !box.current.contains(e.target as Node)) setOpen(false);
    }
    document.addEventListener("mousedown", onClick);
    return () => document.removeEventListener("mousedown", onClick);
  }, []);

  return (
    <div ref={box} className="relative hidden min-w-0 flex-1 md:block md:max-w-md">
      <label className="relative flex items-center">
        <span className="sr-only">{t("admin.shell.searchLabel")}</span>
        <Search
          aria-hidden
          className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-subtle-foreground"
        />
        <input
          type="search"
          value={term}
          onChange={(e) => {
            setTerm(e.target.value);
            setOpen(true);
          }}
          onFocus={() => setOpen(true)}
          onKeyDown={(e) => {
            if (e.key === "Escape") setOpen(false);
            if (e.key === "Enter" && hits[0]) {
              const hit = hits[0];
              setOpen(false);
              setTerm("");
              if (hit.fixtureId && destinationFor(hit) === "/matches/$fixtureId") {
                void navigate({ to: "/matches/$fixtureId", params: { fixtureId: hit.fixtureId } });
              } else {
                void navigate({ to: destinationFor(hit) });
              }
            }
          }}
          placeholder={t("common.searchPlaceholder")}
          className="h-8 w-full rounded-md border border-border bg-card pl-8 pr-16 text-sm placeholder:text-subtle-foreground focus:border-border-strong focus:outline-none focus-visible:ring-1 focus-visible:ring-ring pointer-coarse:h-11"
        />
        <button
          type="button"
          onClick={onOpenPalette}
          // what is on the key, then what it does: the name a voice user says is on the screen (WCAG 2.5.3)
          aria-label={`⌘K, ${t("admin.shell.openPalette")}`}
          className="numeric tap absolute right-1.5 inline-flex min-h-6 min-w-6 items-center justify-center rounded border border-border px-1 py-0.5 text-caption text-subtle-foreground hover:text-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
        >
          ⌘K
        </button>
      </label>

      {open && term.trim() ? (
        <div className="absolute left-0 right-0 top-10 z-40 overflow-hidden rounded-md border border-border bg-card shadow-lg">
          {hits.length === 0 ? (
            <p className="px-3 py-3 text-xs text-subtle-foreground">{searchEmpty()}</p>
          ) : (
            <ul>
              {hits.map((h) => (
                <li key={h.id}>
                  <button
                    type="button"
                    onClick={() => {
                      setOpen(false);
                      setTerm("");
                      if (h.fixtureId && destinationFor(h) === "/matches/$fixtureId") {
                        void navigate({
                          to: "/matches/$fixtureId",
                          params: { fixtureId: h.fixtureId },
                        });
                      } else {
                        void navigate({ to: destinationFor(h) });
                      }
                    }}
                    className="flex w-full items-baseline justify-between gap-3 px-3 py-2 text-left text-xs hover:bg-elevated focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
                  >
                    <span className="truncate">{h.label}</span>
                    <span className="shrink-0 text-caption text-subtle-foreground">
                      {h.sublabel}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      ) : null}
    </div>
  );
}

/**
 * The newest payload the system has stored. Shell chrome, not page content:
 * it deliberately uses a plain query so it does not mark every page as live.
 */
function LastSync() {
  const q = useQuery(live.overview);
  const at = q.data?.data.freshness.last_payload_at ?? null;
  const worker = q.data?.data.worker.alive;
  const tone = q.isError
    ? "bg-negative"
    : worker === false
      ? "bg-negative"
      : at
        ? "bg-positive"
        : "bg-subtle-foreground";
  const label = q.isError
    ? t("admin.shell.apiUnreachable")
    : at
      ? t("admin.shell.lastPayload", { time: `${formatTime(at)} ${zoneAbbrev(at)}` })
      : q.isLoading
        ? t("admin.shell.checking")
        : t("admin.shell.noPayload");
  return (
    <span
      className="hidden items-center gap-1.5 text-caption text-muted-foreground lg:flex"
      title={worker === false ? t("admin.shell.workerDownHelp") : undefined}
    >
      <span aria-hidden className={cn("h-1.5 w-1.5 rounded-full", tone)} />
      <span className="numeric">{label}</span>
      {worker === false ? (
        <span className="text-negative">· {t("admin.shell.workerDown")}</span>
      ) : null}
    </span>
  );
}

function Topbar({
  onOpenMenu,
  onOpenPalette,
}: {
  onOpenMenu: () => void;
  onOpenPalette: () => void;
}) {
  return (
    // 56 px of bar, stuck just below the status bar of an installed tablet app (StatusBarSpace, UX-093).
    <header className="sticky top-[env(safe-area-inset-top)] z-30 box-content flex h-14 items-center gap-3 border-b border-border bg-background/85 px-4 backdrop-blur">
      <button
        type="button"
        onClick={onOpenMenu}
        aria-label={t("common.openMenu")}
        className="tap relative rounded-md border border-border p-1.5 text-muted-foreground hover:text-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring pointer-coarse:p-2.5 lg:hidden"
      >
        <Menu className="h-4 w-4" />
      </button>

      <GlobalSearch onOpenPalette={onOpenPalette} />

      <div className="ml-auto flex min-w-0 shrink-0 items-center gap-2 sm:gap-3">
        {/* From sm: on a 320 px phone it pushed the header's controls 37 px off the screen. */}
        <span className="hidden sm:inline-flex">
          <PageDataModeBadge />
        </span>
        <span className="hidden xl:inline-flex">
          <StatusBadge tone="warning">{t("admin.shell.researchMode")}</StatusBadge>
        </span>
        {LIVE_ENABLED ? <LastSync /> : null}
        <button
          type="button"
          onClick={onOpenPalette}
          aria-label={t("common.search")}
          className="tap relative rounded-md p-1.5 text-muted-foreground hover:bg-elevated hover:text-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring pointer-coarse:p-2.5 md:hidden"
        >
          <Search className="h-4 w-4" />
        </button>
        <PreviewButton />
        {/* the language is in the account's menu (plan maestro UX/UI 2026, wave 3) */}
        <AccountMenu language />
      </div>
    </header>
  );
}

function PreviewButton() {
  const auth = useAuth();
  const navigate = useNavigate();
  if (!auth.isSuperAdmin) return null;
  return (
    <button
      type="button"
      data-testid="preview-as-user"
      onClick={() => {
        auth.setPreviewAsUser(true);
        void navigate({ to: "/home" });
      }}
      className="tap-y relative hidden items-center gap-1.5 rounded-md border border-gold/45 px-2 py-1 text-xs font-semibold text-gold hover:bg-gold-soft pointer-coarse:py-2 sm:flex"
    >
      <Eye aria-hidden className="h-3.5 w-3.5" />
      {t("nav.previewAsUser")}
    </button>
  );
}

export function AdminShell({ children }: { children: React.ReactNode }) {
  const [open, setOpen] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);
  return (
    <DataSourcesProvider>
      <div className="min-h-screen bg-background" data-shell="admin">
        {/* The page starts below the installed app's status bar, the preview's notice too (UX-093). */}
        <StatusBarSpace className="lg:left-60" />
        <PreviewBanner />
        <CommandPalette open={paletteOpen} onOpenChange={setPaletteOpen} />
        <aside className="safe-top fixed inset-y-0 left-0 hidden w-60 border-r border-sidebar-border bg-sidebar lg:block">
          <SidebarContent />
        </aside>

        {open ? (
          <div className="fixed inset-0 z-50 lg:hidden">
            <div
              className="absolute inset-0 bg-background/80"
              onClick={() => setOpen(false)}
              aria-hidden
            />
            <div className="safe-top absolute inset-y-0 left-0 w-64 border-r border-sidebar-border bg-sidebar">
              <button
                type="button"
                aria-label={t("common.closeMenu")}
                onClick={() => setOpen(false)}
                className="tap absolute right-2 top-[calc(0.75rem+env(safe-area-inset-top))] rounded-md p-1.5 text-muted-foreground pointer-coarse:p-2.5"
              >
                <X className="h-4 w-4" />
              </button>
              <SidebarContent onNavigate={() => setOpen(false)} />
            </div>
          </div>
        ) : null}

        <div className="lg:pl-60">
          <Topbar onOpenMenu={() => setOpen(true)} onOpenPalette={() => setPaletteOpen(true)} />
          <main className="mx-auto w-full max-w-[1600px] px-4 py-5 sm:px-6">{children}</main>
        </div>
      </div>
    </DataSourcesProvider>
  );
}
