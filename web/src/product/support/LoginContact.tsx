/**
 * «¿No puedes entrar?» under the sign-in (plan UX, A14; section 32): the WhatsApp number and the reply address, read
 * from a public route, for whoever cannot sign in - the urgent «access» case. While the owner has given neither, whom to ask.
 */
import { useQuery } from "@tanstack/react-query";
import { Mail, MessageCircle } from "lucide-react";
import { live } from "@/lib/api/v1/queries";
import { t } from "@/lib/i18n";
import { WhatsappLink } from "./WhatsappLink";

const link =
  "tap-y relative inline-flex min-h-9 items-center gap-1.5 text-xs font-medium text-primary underline-offset-2 hover:underline pointer-coarse:min-h-11";

export function LoginContact() {
  const q = useQuery(live.supportContact);
  const whatsapp = q.data?.whatsapp ?? null;
  const email = q.data?.email ?? null;
  if (q.isPending) return null;
  // no number and no address yet: whoever invited them can let them in again (the console gives a temporary password)
  if (!whatsapp && !email)
    return (
      <p
        className="mt-3 text-center text-xs text-muted-foreground"
        data-testid="login-contact-none"
      >
        {t("support.login.none")}
      </p>
    );
  return (
    <div
      className="mt-3 flex flex-col items-center gap-0.5 text-center"
      data-testid="login-contact"
    >
      <p className="text-caption text-muted-foreground">{t("support.login.trouble")}</p>
      {whatsapp ? (
        <WhatsappLink
          digits={whatsapp}
          text={t("support.help.contact.whatsappText")}
          className={link}
          testId="login-whatsapp"
        >
          <MessageCircle aria-hidden className="h-3.5 w-3.5" />
          {t("support.login.whatsapp")}
        </WhatsappLink>
      ) : null}
      {email ? (
        <a href={`mailto:${email}`} className={link} data-testid="login-email">
          <Mail aria-hidden className="h-3.5 w-3.5" />
          {t("support.login.email", { email })}
        </a>
      ) : null}
    </div>
  );
}
