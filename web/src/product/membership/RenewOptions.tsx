/**
 * Whom to ask about a payment (UX-515; plan UX, A8): WhatsApp (P7 of the plan) and an e-mail, when the owner has given them, and
 * always a message from PrediGol itself - it was «answer any of our e-mails, or ask whoever invited you».
 */
import { Mail, MessageCircle, MessageSquareText } from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import type { RenewContact } from "@/lib/api/v1/types_membership";
import { t } from "@/lib/i18n";
import { useReportProblem } from "@/product/support/report";
import { WhatsappLink } from "@/product/support/WhatsappLink";

const link = buttonVariants({ variant: "secondary", size: "sm" });

export function RenewOptions({ contact }: { contact: RenewContact }) {
  const report = useReportProblem();
  if (!contact.whatsapp && !contact.email && !report.available) {
    return (
      <p className="text-sm text-muted-foreground" data-testid="renew-none">
        {t("profile.membership.renewNone")}
      </p>
    );
  }
  return (
    <div className="flex flex-wrap gap-2" data-testid="renew-options">
      {contact.whatsapp ? (
        <WhatsappLink
          digits={contact.whatsapp}
          text={t("profile.membership.whatsappText")}
          className={link}
          testId="renew-whatsapp"
        >
          <MessageCircle aria-hidden className="h-4 w-4" />
          {t("profile.membership.renewWhatsapp")}
        </WhatsappLink>
      ) : null}
      {report.available ? (
        <button
          type="button"
          onClick={() => report.open({ category: "account" })}
          className={link}
          data-testid="renew-message"
        >
          <MessageSquareText aria-hidden className="h-4 w-4" />
          {t("profile.membership.renewMessage")}
        </button>
      ) : null}
      {contact.email ? (
        <a href={`mailto:${contact.email}`} className={link} data-testid="renew-email">
          <Mail aria-hidden className="h-4 w-4" />
          {t("profile.membership.renewEmail")}
        </a>
      ) : null}
    </div>
  );
}
