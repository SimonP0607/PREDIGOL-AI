/**
 * What the owner's list of picks does not hold (C-19, UX-581): the ones over 3,00, kept to learn from them, and the ones that were changed
 * for another or withdrawn before their match. A reader is shown neither. With none of them, nothing.
 */
import { useQuery } from "@tanstack/react-query";
import { FlaskConical } from "lucide-react";
import { live } from "@/lib/api/v1/queries";
import type { IdeaPick, IdeaPicks } from "@/lib/api/v1/types_idea_picks";
import { formatOdds } from "@/lib/i18n/format";
import { Fold } from "@/product/match/ui";
import { SectionHeader } from "@/product/shared/States";
import { IdeaRow } from "./IdeaParts";
import { t } from "./ideasText";
import { said, sentences, standing } from "./model";

/** From these odds on, a pick is a hypothesis under study (the owner's third decision on the picks). */
const STUDIED_FROM = 3;

function Rows({
  picks,
  note,
}: {
  picks: readonly IdeaPick[];
  note: (pick: IdeaPick) => string | null | undefined;
}) {
  return (
    <ul className="card-surface overflow-hidden rounded-card">
      {picks.map((p) => (
        <IdeaRow key={p.id} pick={p} note={note(p) ?? null} />
      ))}
    </ul>
  );
}

export function IdeasApartView({ data }: { data: IdeaPicks }) {
  const studied = data.studied?.items ?? [];
  const gone = data.picks.items.filter((p) => !standing(p));
  if (studied.length + gone.length === 0) return null;
  return (
    <section className="space-y-3" data-testid="ideas-apart">
      <SectionHeader
        title={t("ideas.apart.title")}
        subtitle={t("ideas.apart.subtitle")}
        icon={<FlaskConical aria-hidden className="h-4 w-4 text-info" />}
      />
      {gone.length > 0 ? (
        <Fold
          title={`${t("ideas.apart.gone")} · ${gone.length}`}
          subtitle={t("ideas.apart.goneBody")}
          testId="ideas-gone"
        >
          <Rows picks={gone} note={(p) => said(p.life.at(-1)?.text)} />
        </Fold>
      ) : null}
      {studied.length > 0 ? (
        <Fold
          title={`${t("ideas.apart.studied")} · ${studied.length}`}
          subtitle={t("ideas.apart.studiedBody", { odds: formatOdds(STUDIED_FROM) })}
          testId="ideas-studied"
        >
          <Rows picks={studied} note={(p) => sentences(p, "idea")[0]} />
        </Fold>
      ) : null}
    </section>
  );
}

export function IdeasApart() {
  const q = useQuery(live.ideaPicks);
  const data = q.data?.data;
  return data ? <IdeasApartView data={data} /> : null;
}
