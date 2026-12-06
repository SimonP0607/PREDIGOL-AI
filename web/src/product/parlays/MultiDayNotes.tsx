/** «Qué mirar en un multi-día» (sheet L02): three plain facts about a parlay that spans days. */
import { SECTION_TITLE } from "@/product/shared/pageTitle";
import { Clock, Shirt, TriangleAlert } from "lucide-react";
import { Card } from "@/product/shared/States";
import { t } from "./moreText";

const FACTS = [
  { key: "slow", Icon: Clock, tone: "text-muted-foreground" },
  { key: "info", Icon: Shirt, tone: "text-muted-foreground" },
  { key: "all", Icon: TriangleAlert, tone: "text-warning" },
] as const;

export function MultiDayNotes() {
  return (
    <section aria-labelledby="multiday-notes" className="space-y-3" data-testid="multiday-notes">
      <h2 id="multiday-notes" className={SECTION_TITLE}>
        {t("parlaysmore.notes.title")}
      </h2>
      <Card className="space-y-3 px-4 py-4 sm:px-5">
        {FACTS.map(({ key, Icon, tone }) => (
          <p key={key} className="flex items-start gap-3 text-sm text-muted-foreground">
            <Icon aria-hidden className={`mt-0.5 h-[18px] w-[18px] shrink-0 ${tone}`} />
            <span>
              <b className="font-semibold text-foreground">{t(`parlaysmore.notes.${key}.lead`)}</b>{" "}
              {t(`parlaysmore.notes.${key}.body`)}
            </span>
          </p>
        ))}
      </Card>
    </section>
  );
}
