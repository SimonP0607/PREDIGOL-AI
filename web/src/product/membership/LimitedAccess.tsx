/**
 * What a limited account sees instead of a page of the product (plan UX, A8; UX-515): its membership ended - after the 3 days
 * of grace -, its free trial did, the owner suspended it, or it registered when that gave no trial and has no period yet. First why and the
 * way back, step by step; then what stays open: the saved picks to read, the profile, the copy of its data, the help and the
 * legal texts. The server refuses the rest (403).
 */
import type { ReactNode } from "react";
import { Link } from "@tanstack/react-router";
import {
  ChevronRight,
  Download,
  FileText,
  LifeBuoy,
  ListChecks,
  UserRound,
  type LucideIcon,
} from "lucide-react";
import type { MembershipSummary } from "@/lib/api/v1/types_membership";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { FOCUS } from "@/product/profile/Block";
import { Card } from "@/product/shared/States";
import { onTrial } from "./membership";
import { PaymentRequestPanel } from "./PaymentRequestPanel";
import { Part } from "./pieces";
import { RenewOptions } from "./RenewOptions";

const ROW = cn(
  "flex min-h-12 items-center gap-3 px-4 py-2 text-sm font-medium hover:bg-elevated/40",
  FOCUS,
);

function Line({ icon: Icon, children }: { icon: LucideIcon; children: ReactNode }) {
  return (
    <>
      <Icon aria-hidden className="h-[1.125rem] w-[1.125rem] shrink-0 text-primary" />
      <span className="min-w-0 flex-1">{children}</span>
      <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-subtle-foreground" />
    </>
  );
}

export function LimitedAccess({ membership }: { membership: MembershipSummary }) {
  const kind =
    ({ suspended: "suspended", none: "none" } as Record<string, string>)[membership.state] ??
    (onTrial(membership) ? "trial" : "expired");
  return (
    <div
      className="mx-auto max-w-xl space-y-6"
      data-testid="limited-access"
      data-state={membership.state}
    >
      {/* the gold card of the membership (sheet U07), then how to come back, step by step */}
      <Card premium className="space-y-2 p-5">
        <h1 className="text-balance font-display text-xl font-semibold">
          {t(`profile.membership.limited.${kind}Title`)}
        </h1>
        <p className="text-sm text-foreground-soft">
          {t(`profile.membership.limited.${kind}Body`)}
        </p>
        {/* a suspended account pays nothing: it asks */}
        {kind === "suspended" ? <RenewOptions contact={{ whatsapp: null, email: null }} /> : null}
      </Card>
      {kind === "suspended" ? null : <PaymentRequestPanel membership={membership} />}
      <Part title={t("profile.membership.limited.meanwhile")}>
        <Card as="div" className="overflow-hidden p-0">
          <nav aria-label={t("profile.membership.limited.meanwhile")}>
            <ul className="divide-y divide-border">
              <li>
                <Link to="/my-picks" className={ROW} data-testid="limited-my-picks">
                  <Line icon={ListChecks}>{t("profile.membership.limited.myPicks")}</Line>
                </Link>
              </li>
              <li>
                <Link to="/profile" className={ROW} data-testid="limited-profile">
                  <Line icon={UserRound}>{t("profile.membership.limited.profile")}</Line>
                </Link>
              </li>
              <li>
                <Link to="/profile" hash="privacy" className={ROW} data-testid="limited-export">
                  <Line icon={Download}>{t("profile.membership.limited.export")}</Line>
                </Link>
              </li>
              <li>
                <Link to="/help" className={ROW} data-testid="limited-help">
                  <Line icon={LifeBuoy}>{t("profile.membership.limited.help")}</Line>
                </Link>
              </li>
              <li>
                <Link to="/legal/$doc" params={{ doc: "terms" }} className={ROW}>
                  <Line icon={FileText}>{t("profile.membership.limited.legal")}</Line>
                </Link>
              </li>
            </ul>
          </nav>
        </Card>
      </Part>
    </div>
  );
}
