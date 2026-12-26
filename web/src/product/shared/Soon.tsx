/** «en 25 min», under the hour of a match that starts within the hour (UX-508). */
import { t } from "@/lib/i18n";
import { useMinute } from "@/lib/useMinute";

const HOUR = 60;

export function Soon({ at }: { at: string }) {
  const minute = useMinute();
  const left = Math.ceil(Date.parse(at) / 60_000 - minute);
  if (!(left > 0 && left <= HOUR)) return null;
  return (
    <span
      className="mt-0.5 block whitespace-nowrap text-micro font-semibold leading-tight text-primary"
      data-testid="kickoff-soon"
    >
      {t("matches.row.soon", { count: left })}
    </span>
  );
}
