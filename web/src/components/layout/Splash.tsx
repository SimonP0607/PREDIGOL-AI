import { useRef } from "react";
import { BrandLogo, BrandMark } from "@/components/brand/Brand";
import { SlowNote } from "@/components/system/Loading";
import { useSlow } from "@/components/system/slow";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";

const NO_WORDS = "\u00a0";

/** A piece of the silhouette: still. What breathes is the page whole, one layer and not twenty: a phone is busy reading the programs by then. */
function Bone({ className, width }: { className: string; width?: string }) {
  return (
    <div
      className={cn("rounded-lg bg-linear-to-r from-elevated via-popover to-elevated", className)}
      style={width ? { width } : undefined}
    />
  );
}

/**
 * The product's own frame while its programs are on their way (UX-616): the bar with the crest, the silhouette of a page and, on a phone, the
 * bar below. On an ordinary phone the first visit waits three seconds for them, and it was three seconds of a crest on black.
 *
 * The server draws it in every page, hidden: it does not know who is reading. The script at the top of the page (`lib/earlyScript.ts`) does -
 * somebody signed in here before, and the address is one of the product's - and says so on `<html>` before anything is painted. Everyone else
 * sees the crest alone. Its bars measure what the real ones do (UserShell, Bars): when they come, nothing moves.
 */
function FirstFrame() {
  return (
    <div aria-hidden data-testid="first-frame" className="hidden in-data-frame:block">
      <div className="h-[env(safe-area-inset-top)]" />
      <div className="border-b border-foreground/[0.06] bg-background-deep/90">
        <div className="px-safe mx-auto flex h-[var(--app-bar-h)] max-w-6xl items-center gap-3 sm:gap-4 lg:gap-5 min-[1600px]:max-w-7xl">
          {/* the line under the name is there without its words: whose language it is, is not known yet */}
          <BrandLogo
            size={34}
            first
            tagline={NO_WORDS}
            className="max-[319px]:[&_[data-brand-word]]:hidden lg:[&_[data-brand-tagline]]:hidden"
          />
          <div className="hidden flex-1 items-center gap-5 pl-3 lg:flex">
            {[16, 18, 18, 14, 18].map((w, i) => (
              <Bone key={i} className="h-3" width={`${w * 0.25}rem`} />
            ))}
          </div>
          <div className="ml-auto flex items-center gap-3">
            <Bone className="h-6 w-6 rounded-full" />
            <Bone className="h-6 w-6 rounded-full" />
            <Bone className="h-[2.375rem] w-9 rounded-xl" />
          </div>
        </div>
      </div>
      <div className="px-safe mx-auto grid w-full max-w-6xl animate-pulse gap-4 pt-5">
        <div className="grid gap-2.5 pb-1">
          <Bone className="h-3 w-32" />
          <Bone className="h-6 w-48 max-w-full" />
        </div>
        <Bone className="h-44 rounded-2xl" />
        <Bone className="mt-2 h-4 w-40" />
        <Bone className="h-72 rounded-2xl" />
      </div>
      <div className="safe-bottom fixed inset-x-0 bottom-0 border-t border-foreground/[0.07] bg-background-deep/90 lg:hidden">
        <div className="mx-auto grid h-[3.6875rem] max-w-lg grid-cols-5 short:h-11 short:max-w-3xl">
          {[0, 1, 2, 3, 4].map((i) => (
            <div key={i} className="flex flex-col items-center justify-center gap-2 short:flex-row">
              <Bone className="h-5 w-5 rounded-full" />
              <Bone className="h-2 w-10" />
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

/** What the server renders, and what shows until the reader's words are here: the product's frame for whoever has been in, the crest for the rest. */
export function Splash() {
  return (
    <div className="min-h-screen bg-background" aria-busy="true">
      <FirstFrame />
      <div className="flex min-h-screen items-center justify-center in-data-frame:hidden">
        <BrandMark size={72} first className="animate-pulse opacity-90" />
      </div>
    </div>
  );
}

/**
 * The same while the session is checked: past eight seconds it says that it is taking long (UX-443). `whole`: the window's height; without
 * it, a page's, inside the product's frame.
 */
export function Opening({ whole = true }: { whole?: boolean }) {
  const part = useRef<HTMLDivElement>(null);
  const slow = useSlow(part);
  return (
    <div
      ref={part}
      role="status"
      aria-busy={!slow}
      aria-label={t("common.loading")}
      className={cn("relative bg-background", whole ? "min-h-screen" : "min-h-[60vh]")}
    >
      {whole ? <FirstFrame /> : null}
      <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
        <div className="relative">
          <BrandMark
            size={72}
            className={cn("animate-pulse opacity-90", whole && "in-data-frame:hidden")}
          />
          {slow ? <SlowNote className="top-full mt-4" /> : null}
        </div>
      </div>
    </div>
  );
}
