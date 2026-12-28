/** The rules of «La polla» (UX-563), on one page and in plain words. */
import { Card } from "@/product/shared/States";
import { Head, NOTE } from "./pieces";
import { t } from "./text";

export const RULES = [
  "points",
  "score",
  "closes",
  "level",
  "postponed",
  "predigol",
  "seen",
  "notices",
] as const;

export function RulesPage() {
  return (
    <div className="space-y-4" data-testid="pool-rules">
      <Head title={t("pools.rules.title")} back={t("pools.back")} />
      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
        {RULES.map((r) => (
          <Card key={r} as="section" className="px-4 py-3.5">
            <h2 className="text-sm font-semibold">{t(`pools.rules.${r}.title`)}</h2>
            <p className="mt-0.5 text-sm text-foreground-soft">{t(`pools.rules.${r}.text`)}</p>
          </Card>
        ))}
      </div>
      <p className={NOTE}>{t("pools.money")}</p>
    </div>
  );
}
