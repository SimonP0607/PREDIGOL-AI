/**
 * A link to the WhatsApp chat with the context code (closing plan 4.2): one component so that each place that offers
 * «Escríbenos» (Ayuda, Más, Perfil, renew, the sign-in, an error) writes the same message and never builds it by hand.
 */
import type { ReactNode } from "react";
import { whatsappLink } from "@/product/membership/membership";
import { useWhatsappHref } from "./whatsapp";

export function WhatsappLink({
  digits,
  text,
  requestId,
  code = true,
  className,
  testId,
  children,
}: {
  digits: string | null;
  /** The reader's first line; the code of where they were goes under it. */
  text: string;
  /** The reference of the error the reader is looking at, when there is one. */
  requestId?: string | null | undefined;
  /** False where the line is the whole message: whoever asks for an account was in no screen worth telling (UX-624). */
  code?: boolean;
  className?: string | undefined;
  testId?: string | undefined;
  children: ReactNode;
}) {
  const coded = useWhatsappHref(digits, text, requestId);
  const href = code || !digits ? coded : whatsappLink(digits, text);
  if (!href) return null;
  return (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      className={className}
      data-testid={testId}
    >
      {children}
    </a>
  );
}
