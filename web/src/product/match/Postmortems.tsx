/** The admin's post-mortems of a finished match, apart from the reader's page: they bring the console's words with them (UX-349). */
import { useQuery } from "@tanstack/react-query";
import { ShieldCheck } from "lucide-react";
import { t } from "@/lib/i18n";
import { live } from "@/lib/api/v1/queries";
import { PostmortemCard } from "@/live/PostmortemsPanel";
import { ApiErrorNotice } from "@/components/system/LiveState";
import { SkeletonBlock } from "@/product/shared/States";
import type { MatchCtx } from "./context";
import { Block, SectionNote } from "./ui";
import { addConsoleWords } from "@/admin/words";

addConsoleWords();

/** The admin's view of why each pick of the match won or lost (ai.pick_postmortems). */
export function Postmortems({ ctx }: { ctx: MatchCtx }) {
  const q = useQuery(live.aiPostmortems({ fixture_id: Number(ctx.fixtureId) }));
  const rows = q.data?.data ?? [];
  return (
    <Block
      title={t("match.picksTab.postmortems")}
      icon={<ShieldCheck />}
      right={<span className="text-caption text-info">{t("match.picksTab.postmortemsAdmin")}</span>}
      className="border-info/30"
    >
      {q.isPending ? (
        <SkeletonBlock className="h-24" />
      ) : q.isError ? (
        <ApiErrorNotice error={q.error} />
      ) : rows.length === 0 ? (
        <SectionNote>{t("match.picksTab.postmortemsNone")}</SectionNote>
      ) : (
        <ul className="space-y-2" data-testid="match-postmortems">
          {rows.map((pm) => (
            <PostmortemCard key={pm.id} pm={pm} />
          ))}
        </ul>
      )}
    </Block>
  );
}
