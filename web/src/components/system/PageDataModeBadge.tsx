/**
 * Whether a page of the console shows something that is not real data (DataSources.tsx says how it is known). Real data goes without a mark
 * (UX-518): «Datos reales» was on every page, every day, and a mark that is always there says nothing the day it changes.
 */
import { FlaskConical, Layers } from "lucide-react";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { usePageDataLabel, type PageLabel } from "./dataSourcesContext";

const LABELS: Record<
  Exclude<PageLabel, "live">,
  { text: () => string; title: () => string; tone: string; Icon: typeof Layers }
> = {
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
  if (label === "live") return null;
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
