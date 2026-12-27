/** The console's menu (AdminShell.tsx): with its icons, it travels with the console and not in the first visit (UX-367). */
import {
  Activity,
  Banknote,
  BarChart3,
  BrainCircuit,
  ClipboardList,
  Cpu,
  Database,
  Flag,
  FlaskConical,
  Gauge,
  Layers,
  LifeBuoy,
  LineChart,
  ListChecks,
  Mail,
  Megaphone,
  Radar,
  ScanSearch,
  ScrollText,
  Settings,
  ShieldCheck,
  TrendingUp,
  Trophy,
  UserRound,
  Users,
  Workflow,
  HardDrive,
} from "lucide-react";
import { isActive, type NavItem } from "./nav";

/** The console's first screen, above the groups (plan maestro UX/UI 2026, decision 12). */
export const adminHome: NavItem = {
  to: "/admin/overview",
  label: "admin.nav.overview",
  icon: Gauge,
};

export interface AdminNavGroup {
  /** Stable: the key the browser remembers a folded group by. */
  key: "customers" | "market" | "intelligence" | "football" | "system";
  label: string;
  items: NavItem[];
}

/**
 * The console's menu in five groups (decision 12): the same destinations as before, less «Clientes» (a view of «Usuarios», AP-A03) - «Resumen» above them - with
 * the same routes and the same permissions. Only where each one is listed changes, and since UX-518 what a few are called: a page is named for what is
 * done there («Pagos», «Correos», «Uso», «Actividad»), and the addresses stay.
 */
export const adminNav: AdminNavGroup[] = [
  {
    key: "customers",
    label: "admin.groups.customers",
    items: [
      { to: "/admin/users", label: "admin.nav.users", icon: UserRound },
      { to: "/admin/payments", label: "admin.nav.payments", icon: Banknote },
      { to: "/admin/support", label: "admin.nav.support", icon: LifeBuoy },
      { to: "/admin/announcements", label: "admin.nav.announcements", icon: Megaphone },
      { to: "/admin/messages", label: "admin.nav.messages", icon: Mail },
      { to: "/admin/product", label: "admin.nav.product", icon: BarChart3 },
    ],
  },
  {
    key: "market",
    label: "admin.groups.market",
    items: [
      { to: "/admin/picks", label: "admin.nav.picks", icon: ListChecks },
      { to: "/admin/performance", label: "admin.nav.performance", icon: LineChart },
      { to: "/admin/odds", label: "admin.nav.odds", icon: TrendingUp },
    ],
  },
  {
    key: "intelligence",
    label: "admin.groups.intelligence",
    items: [
      { to: "/admin/models", label: "admin.nav.models", icon: Cpu },
      { to: "/admin/backtesting", label: "admin.nav.backtesting", icon: FlaskConical },
      { to: "/admin/analytics", label: "admin.nav.analytics", icon: BarChart3 },
      { to: "/admin/operation", label: "admin.nav.operation", icon: Radar },
      { to: "/admin/learning", label: "admin.nav.learning", icon: BrainCircuit },
      { to: "/admin/parlays", label: "admin.nav.parlays", icon: Layers },
    ],
  },
  {
    key: "football",
    label: "admin.groups.football",
    items: [
      { to: "/admin/competitions", label: "admin.nav.competitions", icon: Trophy },
      { to: "/admin/teams", label: "admin.nav.teams", icon: ShieldCheck },
      { to: "/admin/players", label: "admin.nav.players", icon: Users },
      { to: "/admin/referees", label: "admin.nav.referees", icon: Flag },
      { to: "/admin/rankings", label: "admin.nav.rankings", icon: Activity },
    ],
  },
  {
    key: "system",
    label: "admin.groups.system",
    items: [
      { to: "/admin/system", label: "admin.nav.system", icon: ClipboardList },
      { to: "/admin/data-truth", label: "admin.nav.dataTruth", icon: ScanSearch },
      { to: "/admin/data-quality", label: "admin.nav.dataQuality", icon: Database },
      { to: "/admin/storage", label: "admin.nav.storage", icon: HardDrive },
      { to: "/admin/migration", label: "admin.nav.migration", icon: Workflow },
      { to: "/admin/audit", label: "admin.nav.audit", icon: ScrollText },
      { to: "/admin/settings", label: "admin.nav.settings", icon: Settings },
    ],
  },
];

/** Every destination of the console's menu, «Resumen» first: 27. */
export const adminDestinations: NavItem[] = [adminHome, ...adminNav.flatMap((g) => g.items)];

const ADMIN_NAV_KEY = "predigol.admin.nav.folded";

/** The groups this browser folded, by key. Storage can be missing or refuse: then nothing is folded. */
export function readFoldedAdminGroups(store: Pick<Storage, "getItem"> | null): Set<string> {
  try {
    const raw = store?.getItem(ADMIN_NAV_KEY);
    const parsed: unknown = raw ? JSON.parse(raw) : [];
    const known = new Set<string>(adminNav.map((g) => g.key));
    return new Set(
      Array.isArray(parsed)
        ? parsed.filter((k): k is string => typeof k === "string" && known.has(k))
        : [],
    );
  } catch {
    return new Set();
  }
}

export function writeFoldedAdminGroups(
  store: Pick<Storage, "setItem"> | null,
  folded: ReadonlySet<string>,
): void {
  try {
    store?.setItem(ADMIN_NAV_KEY, JSON.stringify([...folded].sort()));
  } catch {
    // a browser that keeps nothing still folds and unfolds: it just forgets on the next visit
  }
}

/** The group a path belongs to: it is shown open whatever the browser remembers, so the current page is never hidden. */
export function adminGroupOf(pathname: string): AdminNavGroup["key"] | null {
  return adminNav.find((g) => g.items.some((i) => isActive(pathname, i.to, i.exact)))?.key ?? null;
}
