/**
 * A box to tick, with the exact sentence the server stores and the text it is about (UX-515; plan UX, A4). One for the three places
 * that ask for it - the registration, the gate and the optional statistics -, which each drew their own. The whole row is the
 * box's label: 44 px tall at least to a finger. Being of age is a declaration, with no text of its own to read: the terms it
 * belongs to are the box above.
 */
import type { ReactNode } from "react";
import { ArrowUpRight } from "lucide-react";
import type { ConsentPurpose } from "@/lib/api/v1/types_customer";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { legalPath } from "./links";

export function ConsentBox({
  purpose,
  ticked,
  onToggle,
  testId,
  note,
}: {
  purpose: ConsentPurpose;
  ticked: boolean;
  onToggle: (on: boolean) => void;
  testId: string;
  /** What it means to leave it: only the optional one says so. */
  note?: ReactNode;
}) {
  return (
    <div className={cn((note || purpose.kind !== "age_18") && "pb-2.5")}>
      <label className="flex min-h-11 cursor-pointer items-start gap-3 py-2.5 text-sm leading-relaxed">
        <input
          type="checkbox"
          name={purpose.kind}
          data-testid={testId}
          checked={ticked}
          onChange={(e) => onToggle(e.currentTarget.checked)}
          className="mt-0.5 h-5 w-5 shrink-0 accent-primary"
        />
        <span>{purpose.statement}</span>
      </label>
      {note ? <p className="ml-8 text-xs text-muted-foreground">{note}</p> : null}
      {purpose.kind === "age_18" ? null : (
        <a
          href={legalPath(purpose.document)}
          target="_blank"
          rel="noopener noreferrer"
          className="tap-y relative ml-8 inline-block text-[0.8125rem] font-medium text-primary underline-offset-2 hover:underline"
        >
          {t("legal.gate.read", { document: t(`legal.doc.${purpose.document}`) })}
          {/* after the last word, on the second line when there is one (UX-471) */}
          <ArrowUpRight aria-hidden className="ml-1 inline h-3.5 w-3.5 align-[-0.15em]" />
        </a>
      )}
    </div>
  );
}
