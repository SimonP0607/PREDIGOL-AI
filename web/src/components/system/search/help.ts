/**
 * What the help says to something typed in the search that is no team, no player and no page (UX-571): «cómo pago», «me hackearon». It
 * loads the first time it is needed (`useSearchHelp`): the help's texts and what it understands are not part of the search.
 */
import { intentOf } from "@/product/help/assistantFlows";
import { faqAnchor, faqAnswer, faqAvailable, faqQuestion, type FaqId } from "@/product/help/faq";
import { answerAt, ask } from "@/product/help/helpSearch";
import { t } from "@/product/help/helpText";
import type { Reach } from "@/product/help/reach";

export const MAX_ANSWERS = 3;

export interface HelpAnswer {
  id: FaqId;
  /** Where it opens in Ayuda. */
  hash: string;
  question: string;
  answer: string;
}

export interface SaidByHelp {
  answers: HelpAnswer[];
  /** Somebody who talks of hurting themselves: where to call, with the words of its two buttons. Nothing else is shown. */
  crisis: { text: string; line: string; emergency: string } | null;
}

/** The questions of the help that answer it, as its assistant would: by what is asked, or by its words. Never by a piece of one. */
export function helpFor(
  term: string,
  available: { push: boolean; telegram: boolean },
  reach: Reach,
): SaidByHelp {
  const about = intentOf(term)?.next;
  if (about && "crisis" in about)
    return {
      answers: [],
      crisis: {
        text: t("helpbook.assistant.crisis"),
        line: t("helpbook.assistant.call106"),
        emergency: t("helpbook.assistant.call123"),
      },
    };
  const shown = faqAvailable(available);
  const said =
    about && "answers" in about
      ? about.answers.flatMap((id) => answerAt(id, shown, reach) ?? [])
      : [];
  const found = said.length > 0 ? null : ask(term, shown, reach);
  const answers = found?.kind === "found" ? found.answers : said;
  return {
    crisis: null,
    answers: answers
      .filter((a) => a.source === "faq")
      .slice(0, MAX_ANSWERS)
      .map(({ id }) => {
        const faq = id as FaqId;
        return {
          id: faq,
          hash: faqAnchor(faq),
          question: faqQuestion(faq),
          answer: faqAnswer(faq, reach),
        };
      }),
  };
}
