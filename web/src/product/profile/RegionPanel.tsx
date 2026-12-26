/**
 * «Idioma, hora y cuotas» (UX-515; sheet U03): how PrediGol is read. Each control saves on its own (PATCH /auth/me/preferences)
 * and changes only what it says: a price is still stored, computed and sent in decimal, an hour is still the same hour.
 */
import { useMemo, useState } from "react";
import { Check, Loader2, MapPin } from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import { fieldVariants } from "@/components/ui/field";
import { Segmented } from "@/components/ui/segmented";
import { Switch } from "@/components/ui/switch";
import type { PreferencesIn } from "@/lib/api/v1/types_auth";
import { useAuth, useNoPrices } from "@/lib/auth/AuthProvider";
import { DEFAULT_DISPLAY, type Display } from "@/lib/display";
import { LOCALES, t, useI18n, type Locale } from "@/lib/i18n";
import { LOCALE_NAMES } from "@/lib/i18n/catalogs";
import { formatOdds } from "@/lib/i18n/format";
import { detectTimeZone, formatTime, listTimeZones, zoneName } from "@/lib/time";
import { cityOf, findTimeZones } from "@/lib/timeZones";
import { cn } from "@/lib/utils";
import { errorMessage } from "@/product/shared/States";
import { Group } from "./Block";
import { RadioCards } from "./RadioCards";

/** The zones a search shows at once: whoever types a city finds it among the first. */
const FOUND = 8;

/** The zone in words and what time it is there; the search, only when it is asked for (sixty zones were a list nobody reads). */
function TimeZonePicker() {
  const auth = useAuth();
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const zones = useMemo(listTimeZones, []);
  const device = detectTimeZone();
  const current = auth.timeZone;
  const typed = query.trim().length >= 2;
  const matches = useMemo(
    () => (typed ? findTimeZones(zones, query).slice(0, FOUND) : []),
    [typed, query, zones],
  );

  async function choose(zone: string) {
    setBusy(zone);
    setError(null);
    try {
      await auth.updatePreferences({ timezone: zone });
      setOpen(false);
      setQuery("");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
        <p
          className="min-w-0 flex-1 basis-48 text-sm"
          data-testid="current-timezone"
          data-zone={current}
        >
          <span className="block font-medium">{t("profile.timezone")}</span>
          <span className="block text-xs text-muted-foreground">
            <span data-testid="current-timezone-name">{zoneName(current)}</span>
            {" · "}
            {t("profile.currentTime", { time: formatTime(Date.now(), current) })}
          </span>
        </p>
        <button
          type="button"
          aria-expanded={open}
          onClick={() => setOpen((v) => !v)}
          data-testid="timezone-change"
          className={buttonVariants({ variant: "secondary", size: "sm" })}
        >
          {t(open ? "common.close" : "profile.change")}
        </button>
      </div>
      {device !== current ? (
        <button
          type="button"
          onClick={() => void choose(device)}
          disabled={busy !== null}
          data-testid="timezone-device"
          className={buttonVariants({ variant: "secondary", size: "sm", wrap: true })}
        >
          <MapPin aria-hidden className="h-4 w-4" />
          {t("profile.detect", { zone: zoneName(device) })}
        </button>
      ) : null}
      {open ? (
        <div className="space-y-2">
          <input
            type="search"
            autoFocus
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={t("profile.searchZoneHint")}
            aria-label={t("profile.searchZone")}
            data-testid="timezone-search"
            className={fieldVariants()}
          />
          {typed && matches.length === 0 ? (
            <p role="status" className="text-sm text-muted-foreground" data-testid="timezone-none">
              {t("common.searchEmpty")}
            </p>
          ) : null}
          {matches.length > 0 ? (
            <ul
              className="divide-y divide-border overflow-hidden rounded-control border border-border"
              role="listbox"
              aria-label={t("profile.timezone")}
            >
              {matches.map((z) => (
                // the item is only a wrapper: the option is the button, so the listbox owns its options (axe: aria-required-children)
                <li key={z} role="presentation">
                  <button
                    type="button"
                    role="option"
                    aria-selected={z === current}
                    data-testid={`tz-${z}`}
                    onClick={() => void choose(z)}
                    disabled={busy !== null}
                    className={cn(
                      "flex min-h-11 w-full items-center justify-between gap-3 px-3.5 py-2 text-left hover:bg-elevated",
                      z === current && "bg-elevated",
                    )}
                  >
                    <span className="min-w-0">
                      <span className="block text-sm font-medium">{cityOf(z)}</span>
                      <span className="block text-xs text-muted-foreground">{zoneName(z)}</span>
                    </span>
                    <span className="numeric flex shrink-0 items-center gap-2 text-xs text-muted-foreground">
                      {formatTime(Date.now(), z)}
                      {busy === z ? (
                        <Loader2 aria-hidden className="h-3.5 w-3.5 animate-spin" />
                      ) : z === current ? (
                        <Check aria-hidden className="h-3.5 w-3.5 text-primary" />
                      ) : null}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          ) : null}
        </div>
      ) : null}
      {error ? (
        <p role="alert" className="text-xs text-negative">
          {error}
        </p>
      ) : null}
    </div>
  );
}

export function RegionPanel() {
  const auth = useAuth();
  const noPrices = useNoPrices();
  const { locale } = useI18n();
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const shown: Display = { ...DEFAULT_DISPLAY, ...(auth.user?.display ?? {}) };

  async function save(prefs: PreferencesIn) {
    if (busy) return;
    setBusy(true);
    setFailed(false);
    try {
      await auth.updatePreferences(prefs);
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-5" data-testid="region-panel" aria-busy={busy}>
      <Group id="language" title={t("profile.language")}>
        <Segmented<Locale>
          value={locale}
          onChange={(l) => void auth.setLocale(l)}
          label={t("profile.language")}
          size="lg"
          full
          testId="profile-lang"
          options={LOCALES.map((l) => ({
            value: l,
            label: <span lang={l}>{LOCALE_NAMES[l]}</span>,
          }))}
        />
      </Group>
      <Group id="timezone" title={t("profile.time")}>
        <Segmented<Display["time_format"]>
          value={shown.time_format}
          onChange={(v) => void save({ time_format: v })}
          label={t("profile.display.time")}
          size="lg"
          full
          testId="display-time"
          options={[
            { value: "12h", label: "6:30 pm", name: t("profile.display.time12") },
            { value: "24h", label: "18:30", name: t("profile.display.time24") },
          ]}
        />
        <TimeZonePicker />
      </Group>
      {/* «solo fútbol» or a pause (PM-14-07): no price is written, so there is no way of writing it to choose */}
      {noPrices ? null : (
        <Group title={t("profile.display.odds")} note={t("profile.display.oddsHelp")} bare>
          <RadioCards<Display["odds_format"]>
            value={shown.odds_format}
            onChange={(v) => void save({ odds_format: v })}
            label={t("profile.display.odds")}
            testId="display-odds"
            options={(["decimal", "american", "fractional"] as const).map((f) => ({
              value: f,
              title: t(`profile.display.odds${f[0]!.toUpperCase()}${f.slice(1)}`),
              example: <span data-testid={`display-odds-example-${f}`}>{formatOdds(2.05, f)}</span>,
            }))}
          />
        </Group>
      )}
      <Group title={t("profile.display.motionTitle")} className="py-1.5">
        <label className="flex min-h-11 items-center justify-between gap-4 py-2.5">
          <span className="min-w-0">
            <span className="block text-sm font-medium">{t("profile.display.motion")}</span>
            <span className="mt-0.5 block text-xs text-muted-foreground">
              {t("profile.display.motionHelp")}
            </span>
          </span>
          <Switch
            checked={shown.reduce_motion}
            onCheckedChange={(v) => void save({ reduce_motion: v })}
            data-testid="display-motion"
          />
        </label>
      </Group>
      {failed ? (
        <p role="alert" className="text-sm text-negative" data-testid="display-error">
          {t("profile.display.failed")}
        </p>
      ) : null}
    </div>
  );
}
