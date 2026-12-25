import { useRef } from "react";
import { BrandMark } from "@/components/brand/Brand";
import { SlowNote } from "@/components/system/Loading";
import { useSlow } from "@/components/system/slow";
import { t } from "@/lib/i18n";

/** Logo on the background: what the server renders, and what shows until the reader's words are here. */
export function Splash() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-background" aria-busy="true">
      <BrandMark size={72} className="animate-pulse opacity-90" />
    </div>
  );
}

/** The same logo while the session is checked: past eight seconds it says that it is taking long (UX-443). */
export function Opening() {
  const part = useRef<HTMLDivElement>(null);
  const slow = useSlow(part);
  return (
    <div
      ref={part}
      role="status"
      aria-busy={!slow}
      aria-label={t("common.loading")}
      className="flex min-h-screen items-center justify-center bg-background"
    >
      <div className="relative">
        <BrandMark size={72} className="animate-pulse opacity-90" />
        {slow ? <SlowNote className="top-full mt-4" /> : null}
      </div>
    </div>
  );
}
