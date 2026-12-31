/**
 * «Escríbenos» (plan UX, A14; section 32; UX-516): one sheet, reachable from Ayuda, from every error a page shows and from a match
 * («¿Ves un dato incorrecto?»). Two steps in it: what it is about, from big options that say when we answer - a sheet from the
 * bottom on a phone, from the side on a desk -, and then up to 2,000 characters, with what helps to answer that kind of message.
 * It says what goes with it (the screen, the version, the device, the last error's reference; never a password or another form's
 * contents) and gives the ticket's number and when it will be answered. A question about one's own data goes to «Privacidad y
 * datos», with its legal deadline. Nothing here changes a pick, a probability or anything PrediGol publishes: it only writes to
 * the reader's own messages.
 */
import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";
import { useAuth } from "@/lib/auth/AuthProvider";
import { t } from "@/lib/i18n";
import { bringAhead, onDemand, whenIdle } from "@/lib/onDemand";
import { cn } from "@/lib/utils";
import { Sheet, SheetContent, SheetTitle } from "@/components/ui/sheet";
import { Loading } from "@/components/system/Loading";
import { SkeletonBlock } from "@/product/shared/States";
import { ReportContext, type ReportOptions, type ReportValue } from "./report";

function Waiting() {
  return (
    <>
      <SheetTitle className="sr-only">{t("support.report.title")}</SheetTitle>
      <Loading className="mt-6 grid gap-2">
        {[0, 1, 2, 3].map((i) => (
          <SkeletonBlock key={i} className="h-14" />
        ))}
      </Loading>
    </>
  );
}

/** The form comes when the page is at rest, and at the latest with the sheet: nobody writes to us before the page is drawn (UX-620). */
const ReportForm = onDemand(() => import("./ReportForm").then((m) => m.ReportForm), <Waiting />);

/** A finger, or a screen too narrow for a side panel: the sheet comes up from the bottom. */
const SHEET_QUERY = "(pointer: coarse), (max-width: 639px)";

function fromBottom(): boolean {
  return typeof window !== "undefined" && !!window.matchMedia?.(SHEET_QUERY).matches;
}

export function ReportProblemProvider({ children }: { children: ReactNode }) {
  const auth = useAuth();
  const [options, setOptions] = useState<ReportOptions | null>(null);
  const [side, setSide] = useState<"bottom" | "right">("bottom");
  const user = auth.user;
  const available =
    auth.status === "signed-in" &&
    Boolean(user?.support) &&
    (user?.role !== "SUPER_ADMIN" || auth.previewAsUser);
  const open = useCallback((next: ReportOptions = {}) => {
    setSide(fromBottom() ? "bottom" : "right");
    setOptions(next);
  }, []);
  const value = useMemo<ReportValue>(() => ({ available, open }), [available, open]);
  useEffect(() => (available ? whenIdle(() => bringAhead(ReportForm)) : undefined), [available]);
  return (
    <ReportContext.Provider value={value}>
      {children}
      {available ? (
        <Sheet open={options !== null} onOpenChange={(next) => (next ? null : setOptions(null))}>
          <SheetContent
            side={side}
            closeLabel={t("support.report.close")}
            data-testid="report-sheet"
            className={cn(
              "overflow-y-auto",
              side === "bottom"
                ? "max-h-[92dvh] px-4 pb-[calc(1.25rem+env(safe-area-inset-bottom))] pt-5"
                : "w-full px-5 py-5 sm:max-w-md",
            )}
          >
            {options !== null ? (
              <ReportForm
                key={JSON.stringify(options)}
                options={options}
                onClose={() => setOptions(null)}
              />
            ) : null}
          </SheetContent>
        </Sheet>
      ) : null}
    </ReportContext.Provider>
  );
}
