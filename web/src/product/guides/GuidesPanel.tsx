/**
 * Ayuda > «Recorridos» (plan UX-051; UX-516): one row of its list that opens every guide the reader can be shown, to see it or see
 * it again; and the reader's own switch for the guide of each screen on the first visit. It shows nothing outside the provider,
 * with the guides off (FBI_GUIDES=0) or for the owner's account (guides are for readers).
 */
import { useId, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { ChevronRight, Route } from "lucide-react";
import { Switch } from "@/components/ui/switch";
import { v1 } from "@/lib/api/v1/client";
import type { Me } from "@/lib/api/v1/types_auth";
import { useAuth } from "@/lib/auth/AuthProvider";
import { t } from "@/lib/i18n";
import { useGuides } from "./context";
import { GUIDE_LIST, launchable } from "./registry";

export function GuidesPanel() {
  const guides = useGuides();
  const user = useAuth().user;
  const qc = useQueryClient();
  const labelId = useId();
  const [failed, setFailed] = useState(false);
  if (!guides.available || !user || user.role !== "USER" || user.guides_on === false) return null;
  // every guide, Inicio's own too (UX-070): the general tour covers it only for what comes up by itself
  const list = GUIDE_LIST.filter(launchable);
  if (list.length === 0) return null;
  // the switch only means something when there is a guide of a screen to show by itself
  const hasScreenGuides = list.some((g) => g.key !== "general" && !g.mandatory);
  const auto = user.guides_auto !== false;

  async function change(value: boolean) {
    setFailed(false);
    const before = qc.getQueryData<Me | null>(["auth", "me"]);
    qc.setQueryData<Me | null>(["auth", "me"], (me) => (me ? { ...me, guides_auto: value } : me));
    try {
      await v1.updatePreferences({ guides_auto: value });
    } catch {
      qc.setQueryData<Me | null>(["auth", "me"], before ?? null);
      setFailed(true);
    }
  }

  return (
    <details id="guides" className="group" data-testid="guides-panel">
      <summary className="flex min-h-14 cursor-pointer list-none items-center gap-3.5 px-4 py-3 transition-colors hover:bg-elevated/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring [&::-webkit-details-marker]:hidden">
        <Route aria-hidden className="h-5 w-5 shrink-0 text-primary" />
        <span className="min-w-0 flex-1">
          <span className="block text-sm font-semibold">{t("guides.panel.title")}</span>
          <span className="block text-caption text-muted-foreground">
            {t("guides.panel.intro")}
          </span>
        </span>
        <ChevronRight
          aria-hidden
          className="h-4 w-4 shrink-0 text-subtle-foreground transition-transform group-open:rotate-90"
        />
      </summary>
      <ul className="divide-y divide-border border-t border-border bg-elevated/30 pl-[3.125rem]">
        {list.map((def) => {
          const state = guides.seen(def.key)?.status ?? "pending";
          const done = state === "completed" || state === "skipped";
          const nameId = `${labelId}-${def.key}`;
          const openId = `${nameId}-open`;
          return (
            <li
              key={def.key}
              className="flex items-center justify-between gap-3 pr-2"
              data-testid={`guide-row-${def.key}`}
              data-state={state}
            >
              <span id={nameId} className="min-w-0 py-1.5 text-sm">
                {t(`guides.names.${def.key}`)}
              </span>
              <button
                type="button"
                id={openId}
                onClick={() => guides.request(def.key, 0)}
                data-testid={`guide-open-${def.key}`}
                aria-labelledby={`${openId} ${nameId}`}
                className="inline-flex min-h-11 shrink-0 items-center rounded-control px-3 text-sm font-semibold text-primary hover:underline focus-visible:outline-2 focus-visible:outline-primary"
              >
                {done ? t("guides.panel.repeat") : t("guides.panel.view")}
              </button>
            </li>
          );
        })}
        {hasScreenGuides ? (
          <li className="flex min-h-14 items-center justify-between gap-3 py-2 pr-4">
            <span id={labelId} className="text-sm">
              {t("guides.panel.auto")}
            </span>
            <Switch
              checked={auto}
              onCheckedChange={(value) => void change(value)}
              aria-labelledby={labelId}
              data-testid="guides-auto"
            />
          </li>
        ) : null}
      </ul>
      {failed ? (
        <p
          role="alert"
          className="px-4 pb-3 text-caption text-destructive"
          data-testid="guides-auto-failed"
        >
          {t("guides.panel.autoFailed")}
        </p>
      ) : null}
    </details>
  );
}
