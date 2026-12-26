/** «En uno de varios días» (sheet L02): two plain facts about a parlay that spans days. That one lost loses it all is said by the page. */
import { Clock, Shirt } from "lucide-react";
import { Card } from "@/product/shared/States";
import { t } from "./moreText";

const FACTS = [
  { key: "slow", Icon: Clock },
  { key: "info", Icon: Shirt },
] as const;

export function MultiDayNotes() {
  return (
    <section aria-labelledby="multiday-notes" data-testid="multiday-notes">
      <Card className="space-y-2.5 p-4 sm:p-5">
        <h3 id="multiday-notes" className="text-sm font-semibold">
          {t("parlaysmore.notes.title")}
        </h3>
        {FACTS.map(({ key, Icon }) => (
          <p key={key} className="flex items-start gap-2.5 text-sm text-muted-foreground">
            <Icon aria-hidden className="mt-0.5 h-4 w-4 shrink-0" />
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
