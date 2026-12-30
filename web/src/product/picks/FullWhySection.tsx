/**
 * «¿Por qué este pick?» on its match's page (UX-431, láminas P22): everything behind the pick, right under its card. The first argument leads,
 * the rest follow, what can go wrong stands in its own box, and PrediGol's probability is set against the market's. It says when it was
 * written, and «Cómo lo decidimos» opens the layers of always. One column on a phone and in a side column; two from a container of 40 rem,
 * where the pick is named because several cards are in view.
 */
import { useId } from "react";
import { ChevronRight, TriangleAlert } from "lucide-react";
import { t } from "@/lib/i18n";
import { isIdeaPick } from "@/product/ideas/ideaId";
import { ProbCompare } from "@/product/shared/Bits";
import { whole } from "@/product/shared/whole";
import { writtenText, type FullWhy } from "./fullWhy";
import { WhyPickButton } from "./WhyPick";

export function FullWhySection({
  pickId,
  why,
  name,
  model,
  market,
  started = false,
}: {
  pickId: number;
  why: FullWhy;
  /** «Goles totales · Más de 2,5»: only where several cards are in view at once. */
  name?: string | null;
  model: string | number;
  market: string | number | null;
  /** Its match kicked off: the text is the one of before, and says so. */
  started?: boolean;
}) {
  const titleId = useId();
  return (
    <section aria-labelledby={titleId} className="@container space-y-3" data-testid="full-why">
      <h2 id={titleId} className="text-subheading font-semibold">
        {t("picks.why.open")}
      </h2>
      <div className="card-surface grid gap-3.5 rounded-feature p-4 @[40rem]:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)] @[40rem]:items-start @[40rem]:gap-6 @[40rem]:p-5">
        {/* on one column the hour and the way to the layers close the card; on two, the hour stays under the text */}
        <div className="contents @[40rem]:block @[40rem]:space-y-3.5">
          {name ? (
            <p
              className="hidden text-overline text-muted-foreground @[40rem]:block"
              data-testid="full-why-pick"
            >
              {name}
            </p>
          ) : null}
          <p
            className="break-words text-pretty text-base font-semibold leading-snug"
            data-testid="full-why-lead"
          >
            {whole(why.lead)}
          </p>
          {why.body.length > 0 ? (
            <p
              className="break-words text-pretty text-sm leading-relaxed text-foreground/90"
              data-testid="full-why-body"
            >
              {whole(why.body.join(" "))}
            </p>
          ) : null}
          <p
            className="order-1 text-caption text-muted-foreground @[40rem]:order-none"
            data-testid="full-why-written"
          >
            {writtenText(why, started)}
          </p>
        </div>
        <div className="contents @[40rem]:block @[40rem]:space-y-4">
          {why.against.length > 0 ? (
            <div
              className="flex items-start gap-3 rounded-xl border border-warning/40 bg-warning-soft px-3.5 py-3"
              data-testid="full-why-against"
            >
              <TriangleAlert aria-hidden className="mt-0.5 h-4 w-4 shrink-0 text-warning" />
              <p className="min-w-0 break-words text-pretty text-sm leading-normal">
                {/* the sentence of a pick of a reading starts with its own «En contra:» (UX-581) */}
                {isIdeaPick(pickId) ? null : (
                  <b className="font-semibold">{t("match.intelligence.risksLead")} </b>
                )}
                {whole(why.against.join(" "))}
              </p>
            </div>
          ) : null}
          {market !== null ? <ProbCompare model={model} market={market} /> : null}
          <WhyPickButton
            pickId={pickId}
            testId="full-why-how"
            layer="how"
            className="order-2 -mt-2.5 min-h-9 justify-self-start rounded-none border-0 px-0 text-sm text-primary hover:bg-transparent hover:underline @[40rem]:order-none @[40rem]:mt-0"
          >
            {t("picks.why.layers.how")}
            <ChevronRight aria-hidden className="h-4 w-4 shrink-0" />
          </WhyPickButton>
        </div>
      </div>
    </section>
  );
}
