/**
 * What stands where a page was when drawing it failed (plan UX, A2). The router puts it in the place of that page alone
 * (`defaultErrorComponent`, src/router.tsx): the header and the menu stay, so one page that fails does not take the way to the
 * others (UX-472). When what failed is the frame itself, the root route puts `RootError` in the whole window.
 */
import { useEffect } from "react";
import { useRouter, type ErrorComponentProps } from "@tanstack/react-router";
import { Opening } from "@/components/layout/Splash";
import { buttonVariants } from "@/components/ui/button";
import { markTrouble } from "@/lib/feedback/session";
import { t } from "@/lib/i18n";
import { reportLovableError } from "@/lib/lovable-error-reporting";
import { reportError } from "@/lib/observability";
import { isReloading, isStaleModuleError } from "@/lib/staleModule";

// Since the R02 upgrade (router-core 1.171.35) the router types what a boundary catches as `unknown`: a loader may
// throw a Response or any value. Both uses below already take unknown.
function Failed({ error, reset, where }: ErrorComponentProps & { where: "root" | "page" }) {
  console.error(error);
  const router = useRouter();
  // after a deploy: the page holds the old version's file names, and only a reload mends it (closing plan 5.3)
  const stale = isStaleModuleError(error);
  useEffect(() => {
    reportLovableError(error, { boundary: `tanstack_${where}_error_component` });
    reportError(error, where); // to Sentry, when the server switched it on (plan UX, A2)
    markTrouble(); // and no monthly survey for the rest of the visit (B6)
  }, [error, where]);
  return (
    <div
      role="alert"
      data-testid="page-error"
      data-where={where}
      className="flex min-h-[60vh] items-center justify-center px-4"
    >
      <div className="max-w-md text-center">
        <h1 className="text-xl font-semibold tracking-tight text-foreground">
          {t("errors.pageCrashed")}
        </h1>
        <p className="mt-2 text-sm text-muted-foreground">{t("errors.pageCrashedBody")}</p>
        <div className="mt-6 flex flex-wrap justify-center gap-2">
          <button
            type="button"
            onClick={() => {
              if (stale) {
                window.location.reload();
                return;
              }
              void router.invalidate();
              reset();
            }}
            className={buttonVariants({ variant: "primary" })}
          >
            {stale ? t("errors.staleReload") : t("common.retry")}
          </button>
          <a href="/home" className={buttonVariants({ variant: "secondary" })}>
            {t("auth.goHome")}
          </a>
        </div>
      </div>
    </div>
  );
}

/**
 * After a deploy, a page whose code the server no longer has is loaded again by itself (src/lib/pwa.ts). Until the new one arrives there is
 * nothing to tell the reader nor to report (UX-604): it said «No pudimos mostrar esta página» for as long as that took.
 */
const orComing = (where: "root" | "page") => (props: ErrorComponentProps) =>
  isReloading() ? <Opening whole={where === "root"} /> : <Failed {...props} where={where} />;

export const PageError = orComing("page");
export const RootError = orComing("root");
