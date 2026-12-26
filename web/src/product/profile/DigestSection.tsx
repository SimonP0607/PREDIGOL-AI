/**
 * The weekly summary by e-mail, among the reader's e-mails (plan UX, B8; section 33): asked for apart - a switch
 * that starts off and carries the sentence of the processing policy the decision records -, left here or in one click
 * from any summary. The API lists the purpose only while the summary can really reach the reader (its switch, the
 * e-mail and its own sender), or to leave it: otherwise there is nothing to show, and nothing is shown.
 */
import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { v1 } from "@/lib/api/v1/client";
import type { ConsentPurpose } from "@/lib/api/v1/types_customer";
import { t, useI18n } from "@/lib/i18n";
import { track } from "@/lib/track";
import { formatDateYear } from "@/lib/time";
import { errorMessage } from "@/product/shared/States";
import { type DigestState, digestOf } from "./consents";
import { SwitchRow } from "./SwitchRow";

export function DigestView({
  digest,
  busy,
  failure,
  onToggle,
}: {
  digest: DigestState;
  busy: boolean;
  failure: string | null;
  onToggle: () => void;
}) {
  const { purpose, latest } = digest;
  const on = latest?.granted === true;
  return (
    <li data-testid="digest">
      <SwitchRow
        on={on}
        busy={busy}
        onToggle={onToggle}
        testId="digest-switch"
        title={t("profile.notifications.digest.title")}
        help={
          <>
            {purpose.statement}
            <span className="block">{t("profile.notifications.digest.help")}</span>
            {latest ? (
              <span className="block" data-testid="digest-since">
                {t(
                  latest.granted
                    ? "profile.notifications.digest.since"
                    : "profile.notifications.digest.left",
                  { date: formatDateYear(latest.at) },
                )}
              </span>
            ) : null}
          </>
        }
      />
      {failure ? (
        <p role="alert" className="pb-2 text-xs text-negative">
          {failure}
        </p>
      ) : null}
    </li>
  );
}

export function DigestSection() {
  const qc = useQueryClient();
  const { locale } = useI18n();
  const state = useQuery({
    queryKey: ["me", "consents", locale],
    queryFn: () => v1.myConsents(locale),
  });
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);
  const digest = digestOf(state.data);
  // Not offered - or the consents could not be read: the e-mails above say what arrives, and Privacy shows the error.
  if (!digest) return null;
  const on = digest.latest?.granted === true;

  async function toggle(purpose: ConsentPurpose) {
    setBusy(true);
    setFailure(null);
    try {
      const next = await v1.decideConsents({
        decisions: [{ kind: purpose.kind, granted: !on, version: purpose.version }],
        locale,
        source: "profile",
      });
      qc.setQueryData(["me", "consents", locale], next);
      await qc.invalidateQueries({ queryKey: ["me", "consents"] });
      track(on ? "notification_disabled" : "notification_enabled", {
        channel: "email",
        category: "digest",
      });
    } catch (err) {
      setFailure(errorMessage(err));
      // the box the API no longer offers goes away (FBI_DIGEST switched off a minute ago)
      await qc.invalidateQueries({ queryKey: ["me", "consents"] });
    } finally {
      setBusy(false);
    }
  }

  return (
    <DigestView
      digest={digest}
      busy={busy}
      failure={failure}
      onToggle={() => void toggle(digest.purpose)}
    />
  );
}
