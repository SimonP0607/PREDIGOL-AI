/**
 * «Abrir Gmail»: the way from «Revisa tu correo» to the mailbox of the address just written (UX-638). Whoever registers on a phone had to
 * look for the app by themselves, and some never came back. Only for the mailboxes anybody can have, known by their domain: for a company's
 * there is no address to guess, and the button stays out. It is a link and nothing else - what was written does not go in it.
 */
import { ExternalLink } from "lucide-react";
import { t } from "@/lib/i18n";
import { accountButton } from "./AccountShell";

const MAILBOXES = [
  {
    name: "Gmail",
    href: "https://mail.google.com/mail/",
    domains: ["gmail.com", "googlemail.com"],
  },
  {
    name: "Outlook",
    href: "https://outlook.live.com/mail/",
    domains: [
      "outlook.com",
      "outlook.es",
      "hotmail.com",
      "hotmail.es",
      "live.com",
      "live.com.mx",
      "msn.com",
    ],
  },
  {
    name: "Yahoo",
    href: "https://mail.yahoo.com/",
    domains: ["yahoo.com", "yahoo.es", "yahoo.com.co", "yahoo.com.mx", "ymail.com"],
  },
  {
    name: "iCloud",
    href: "https://www.icloud.com/mail/",
    domains: ["icloud.com", "me.com", "mac.com"],
  },
] as const satisfies ReadonlyArray<{ name: string; href: string; domains: readonly string[] }>;

/** The mailbox of an address, or null when its domain is not one of theirs. */
export function mailboxOf(email: string): { name: string; href: string } | null {
  const domain = email.trim().toLowerCase().split("@").at(-1) ?? "";
  const box = MAILBOXES.find((x) => (x.domains as readonly string[]).includes(domain));
  return box ? { name: box.name, href: box.href } : null;
}

export function OpenMailbox({ email }: { email: string }) {
  const box = mailboxOf(email);
  if (!box) return null;
  return (
    <a
      href={box.href}
      target="_blank"
      rel="noopener noreferrer"
      className={accountButton}
      data-testid="open-mailbox"
    >
      {t("auth.openMailbox", { mailbox: box.name })}
      <ExternalLink aria-hidden className="h-4 w-4" />
    </a>
  );
}
