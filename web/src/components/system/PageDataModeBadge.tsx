/** Where the page's data come from, in the console's bar (DataSources.tsx says how it is known). */
import { Database, FlaskConical, Layers } from "lucide-react";
import { API_BASE_URL } from "@/lib/api/mode";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { usePageDataLabel, type PageLabel } from "./dataSourcesContext";

const LABELS: Record<
  PageLabel,
  { text: () => string; title: () => string; tone: string; Icon: typeof Database }
> = {
  live: {
    text: () => t("admin.shell.liveData"),
    title: () =>
      t("admin.shell.liveTitle", { url: API_BASE_URL || t("admin.shell.notConfigured") }),
    tone: "border-positive/35 bg-positive-soft text-positive",
    Icon: Database,
  },
  demo: {
    text: () => t("admin.shell.demoData"),
    title: () => t("admin.shell.demoTitle"),
    tone: "border-warning/35 bg-warning-soft text-warning",
    Icon: FlaskConical,
  },
  hybrid: {
    text: () => t("admin.shell.hybrid"),
    title: () => t("admin.shell.hybridTitle"),
    tone: "border-info/35 bg-info-soft text-info",
    Icon: Layers,
  },
};

export function PageDataModeBadge({ className }: { className?: string }) {
  const label = usePageDataLabel();
  const { tone, Icon } = LABELS[label];
  const text = LABELS[label].text();
  const title = LABELS[label].title();
  return (
    <span
      role="status"
      aria-label={t("admin.shell.dataSource", { text })}
      title={title}
      data-testid="data-mode-badge"
      data-mode={label}
      className={cn(
        "inline-flex items-center gap-1.5 rounded border px-1.5 py-0.5 text-caption font-medium uppercase tracking-wider whitespace-nowrap",
        tone,
        className,
      )}
    >
      <Icon aria-hidden className="h-3 w-3" />
      {text}
    </span>
  );
}
