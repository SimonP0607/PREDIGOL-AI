/**
 * A pick the reader saved (Mis picks, UX-512; lámina K06): what he chose, its match, the odds that count and when it starts or - once it
 * is over - how it ended and its units, all of it opening the match. Under it, in a line, where the odds come from. Only a pick of
 * PrediGol says whose it is: on this page the rest are his. Before the match he can write down the odds he took, or take the pick out.
 */
import { useState, type FormEvent } from "react";
import { Link } from "@tanstack/react-router";
import { useMutation } from "@tanstack/react-query";
import { BadgeCheck, Pencil, Trash2 } from "lucide-react";
import { toast } from "@/lib/toast";
import { buttonVariants } from "@/components/ui/button";
import { fieldVariants } from "@/components/ui/field";
import { GlossaryTerm } from "@/components/system/GlossaryTerm";
import { v1 } from "@/lib/api/v1/client";
import type { UserPick } from "@/lib/api/v1/types_records";
import { t } from "@/lib/i18n";
import { formatOdds, localFixed } from "@/lib/i18n/format";
import { track } from "@/lib/track";
import { cn } from "@/lib/utils";
import { ConfirmAction } from "@/product/shared/Confirm";
import { selectionLabel } from "@/product/shared/markets";
import { PriceNowLine } from "@/product/shared/PriceNowLine";
import { errorMessage } from "@/product/shared/States";
import { Units } from "../Badges";
import { CorrectionNote } from "../CorrectionNote";
import { useRefreshMine } from "../hooks";
import { LegMarket } from "../LegMarket";
import { hasStarted, RESULT_TERM } from "../model";
import { lineValueText } from "../picksText";
import { MatchLine, MatchSides, MatchWhen } from "./MatchBits";
import { ResultMark } from "./ResultMark";
import { useReadOnly } from "./ParlayCard";

/** The price the user got at their own bookmaker: added, changed or cleared before kick-off. */
export function UserOddsForm({ pick, onDone }: { pick: UserPick; onDone: () => void }) {
  const refresh = useRefreshMine();
  const [text, setText] = useState(pick.user_odds ? localFixed(Number(pick.user_odds), 2) : "");
  const [invalid, setInvalid] = useState(false);
  const save = useMutation({
    mutationFn: (value: string | null) => v1.setPickOdds(pick.id, value),
    onSuccess: (_, value) => {
      toast.success(value === null ? t("records.toast.oddsCleared") : t("records.toast.oddsSaved"));
      void refresh();
      onDone();
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const submit = (e: FormEvent) => {
    e.preventDefault();
    const n = Number(text.replace(",", ".").trim());
    if (!Number.isFinite(n) || n <= 1 || n >= 1000) {
      setInvalid(true);
      return;
    }
    save.mutate(n.toFixed(3));
  };
  return (
    <form
      onSubmit={submit}
      className="mt-2 flex flex-wrap items-end gap-2"
      data-testid="user-odds-form"
    >
      <label className="min-w-[8rem] flex-1">
        <span className="text-label text-subtle-foreground">
          {t("records.mine.picks.oddsLabel")}
        </span>
        <input
          inputMode="decimal"
          value={text}
          autoFocus
          onChange={(e) => {
            setText(e.target.value);
            setInvalid(false);
          }}
          placeholder={t("records.mine.picks.oddsPlaceholder")}
          aria-invalid={invalid}
          data-testid="user-odds-input"
          className={cn(fieldVariants({ size: "sm" }), "numeric mt-1")}
        />
      </label>
      <button
        type="submit"
        disabled={save.isPending}
        data-testid="user-odds-save"
        className={buttonVariants({ variant: "primary", size: "sm" })}
      >
        {t("records.mine.picks.saveOdds")}
      </button>
      {pick.user_odds ? (
        <ConfirmAction
          testId="clear-odds"
          title={t("records.mine.picks.confirmClearOdds.title")}
          body={t("records.mine.picks.confirmClearOdds.body")}
          confirm={t("records.mine.picks.confirmClearOdds.ok")}
          onConfirm={() => save.mutate(null)}
          trigger={
            <button
              type="button"
              disabled={save.isPending}
              data-testid="user-odds-clear"
              className={buttonVariants({ variant: "secondary", size: "sm" })}
            >
              {t("records.mine.picks.clearOdds")}
            </button>
          }
        />
      ) : null}
      <button
        type="button"
        onClick={onDone}
        className={buttonVariants({ variant: "text", size: "sm" })}
      >
        {t("records.mine.picks.cancel")}
      </button>
      {invalid ? (
        <p className="w-full text-xs text-negative">{t("records.mine.picks.oddsInvalid")}</p>
      ) : null}
    </form>
  );
}

const ACTION =
  "inline-flex min-h-8 items-center gap-1 rounded-full px-2 text-xs font-medium text-muted-foreground hover:bg-elevated hover:text-foreground disabled:opacity-50 pointer-coarse:min-h-11";

export function SavedPickRow({ pick }: { pick: UserPick }) {
  const refresh = useRefreshMine();
  const [editing, setEditing] = useState(false);
  const readOnly = useReadOnly();
  const m = pick.match;
  const settled = pick.status !== "PENDING";
  const open = !settled && !hasStarted(m) && !readOnly;
  const remove = useMutation({
    mutationFn: () => v1.removePick(pick.id),
    onSuccess: () => {
      track("pick_removed");
      toast(t("records.toast.unsaved"));
      void refresh();
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const close = settled || hasStarted(m) ? lineValueText(pick) : null;
  const term = RESULT_TERM[pick.status];
  return (
    <li
      className="px-4 py-1.5 sm:px-5"
      data-testid="saved-pick"
      data-status={pick.status}
      data-fixture-id={m.fixture_id}
    >
      <Link
        to="/matches/$fixtureId"
        params={{ fixtureId: String(m.fixture_id) }}
        // a settled pick opens how its match ended and why (plan UX, B4)
        {...(settled ? { hash: "postmatch" } : {})}
        data-testid="my-pick-match"
        className="group/match -mx-2 flex items-start gap-3 rounded-md px-2 py-1.5 hover:bg-elevated/60 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
      >
        {settled ? <ResultMark status={pick.status} testId="result-badge" /> : null}
        <span className="min-w-0 flex-1">
          <span
            className="block break-words text-sm font-semibold leading-snug"
            data-testid="saved-pick-selection"
          >
            {selectionLabel({
              market_key: pick.market_key,
              selection: pick.selection,
              line: pick.line,
              home: m.home.name,
              away: m.away.name,
            })}
          </span>
          <LegMarket market={pick.market_key} />
          <MatchLine>
            <MatchSides match={m} status={pick.status} />
          </MatchLine>
        </span>
        <span className="max-w-24 shrink-0 text-right">
          <span
            className="numeric block text-sm font-semibold leading-snug text-gold-strong"
            data-testid="saved-pick-price"
          >
            {formatOdds(pick.user_odds ?? pick.odds)}
          </span>
          {settled ? (
            <Units value={pick.profit_units} className="block text-caption" />
          ) : (
            <MatchWhen match={m} />
          )}
        </span>
      </Link>
      <div
        className={cn(
          "flex flex-wrap items-center gap-x-3 gap-y-1 pb-1 pt-1.5 text-caption text-muted-foreground empty:hidden",
          settled && "pl-9",
        )}
      >
        {term ? (
          <GlossaryTerm term={term}>{t(`records.status.${pick.status}`)}</GlossaryTerm>
        ) : null}
        {/* Plan UX, A1: a pick of PrediGol the reader saved stays PrediGol's; his own need no label on his own page (UX-512) */}
        {pick.origin === "predigol_pick" ? (
          <span
            className="inline-flex items-center gap-1 font-medium text-gold"
            data-testid="origin-predigol"
          >
            <BadgeCheck aria-hidden className="h-3.5 w-3.5" />
            {t("records.mine.picks.ours")}
          </span>
        ) : null}
        {pick.user_odds ? (
          <span className="text-primary" data-testid="saved-pick-user-odds">
            {t("records.mine.picks.yours")}
          </span>
        ) : pick.bookmaker ? (
          <span>{t("records.mine.picks.at", { bookmaker: pick.bookmaker })}</span>
        ) : null}
        <PriceNowLine now={pick.price_now} inline />
        {close ? (
          <span data-testid="saved-pick-line-value">
            <GlossaryTerm term="lineValue">{close}</GlossaryTerm>
          </span>
        ) : null}
      </div>
      {open && !editing ? (
        <div className="-ml-2 mt-0.5 flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => setEditing(true)}
            data-testid="saved-pick-odds"
            className={ACTION}
          >
            <Pencil aria-hidden className="h-3 w-3" />
            {pick.user_odds ? t("records.mine.picks.editYours") : t("records.mine.picks.addYours")}
          </button>
          <ConfirmAction
            testId="remove-pick"
            title={t("records.mine.picks.confirmRemove.title")}
            body={t("records.mine.picks.confirmRemove.body")}
            confirm={t("records.mine.picks.confirmRemove.ok")}
            onConfirm={() => remove.mutate()}
            trigger={
              <button
                type="button"
                disabled={remove.isPending}
                data-testid="saved-pick-remove"
                className={ACTION}
              >
                <Trash2 aria-hidden className="h-3 w-3" />
                {t("records.mine.picks.remove")}
              </button>
            }
          />
        </div>
      ) : null}
      <CorrectionNote corrections={pick.corrections} record="result" className="mt-2" />
      {open && editing ? <UserOddsForm pick={pick} onDone={() => setEditing(false)} /> : null}
    </li>
  );
}
