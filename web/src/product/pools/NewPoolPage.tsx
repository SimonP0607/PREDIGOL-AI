/** «Crear una polla» (UX-563): its name and its competition, and to invite. The competitions are the ones with a match to be played. */
import { useMemo, useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { Button } from "@/components/ui/button";
import { Field, FieldLabel } from "@/components/ui/form-field";
import { fieldVariants } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Segmented } from "@/components/ui/segmented";
import { v1 } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import type { PoolIn, PoolOption, PoolOptions } from "@/lib/api/v1/types_pools";
import { holds } from "@/lib/fold";
import { cn } from "@/lib/utils";
import { competitionLabel, countryLabel } from "@/product/matches/country";
import { SwitchRow } from "@/product/profile/SwitchRow";
import { Card, EmptyState, ErrorState, SkeletonCards } from "@/product/shared/States";
import { isCode, problem, roundName, whenCloses } from "./model";
import { Head, NOTE, SeenAs } from "./pieces";
import { t } from "./text";

const CHIPS = 5;
const FOUND = 8;
const CHIP =
  "tap-y motion-press relative inline-flex min-h-9 max-w-full cursor-pointer items-center rounded-full border px-3.5 py-1 text-left text-sm font-semibold leading-snug focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary";

const words = (o: PoolOption): string =>
  `${o.competition.name} ${countryLabel(o.competition.country, null) ?? ""} ${o.competition.country ?? ""}`;

/** The reader's competitions as chips, and any other by its name or its country. */
function Competition({
  options,
  chosen,
  onChoose,
}: {
  options: readonly PoolOption[];
  chosen: PoolOption;
  onChoose: (o: PoolOption) => void;
}) {
  const [searching, setSearching] = useState(false);
  const [typed, setTyped] = useState("");
  const first = options.slice(0, CHIPS);
  const chips = first.includes(chosen) ? first : [...first, chosen];
  const found = typed.trim() ? options.filter((o) => holds(words(o), typed)).slice(0, FOUND) : [];
  return (
    <div className="space-y-2">
      <div
        role="radiogroup"
        aria-label={t("pools.make.competition")}
        className="flex flex-wrap gap-2"
        data-testid="pool-competitions"
      >
        {chips.map((o) => (
          <button
            key={o.competition.id}
            type="button"
            role="radio"
            aria-checked={o === chosen}
            onClick={() => onChoose(o)}
            className={cn(
              CHIP,
              o === chosen
                ? "border-primary/50 bg-primary-soft text-primary"
                : "border-border-strong text-foreground-soft hover:text-foreground",
            )}
          >
            {competitionLabel(o.competition)}
          </button>
        ))}
        {options.length > CHIPS ? (
          <button
            type="button"
            aria-expanded={searching}
            onClick={() => setSearching((on) => !on)}
            className={cn(CHIP, "border-dashed border-border-strong text-primary")}
            data-testid="pool-competition-other"
          >
            {t("pools.make.other")}
          </button>
        ) : null}
      </div>
      {searching ? (
        <div className="space-y-2">
          <Input
            type="search"
            autoFocus
            value={typed}
            onChange={(e) => setTyped(e.target.value)}
            placeholder={t("pools.make.search")}
            aria-label={t("pools.make.search")}
            autoComplete="off"
            enterKeyHint="search"
            data-testid="pool-competition-search"
          />
          {!typed.trim() ? null : found.length === 0 ? (
            <p className={NOTE}>{t("pools.make.nothing")}</p>
          ) : (
            <Card as="div" className="overflow-hidden">
              <ul>
                {found.map((o) => (
                  <li key={o.competition.id} className="border-t border-border first:border-t-0">
                    <button
                      type="button"
                      onClick={() => {
                        onChoose(o);
                        setSearching(false);
                        setTyped("");
                      }}
                      className="flex min-h-11 w-full items-center px-4 py-2 text-left text-sm font-semibold hover:bg-elevated/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring"
                    >
                      {competitionLabel(o.competition)}
                    </button>
                  </li>
                ))}
              </ul>
            </Card>
          )}
        </div>
      ) : null}
    </div>
  );
}

export function NewPoolForm({
  data,
  busy = false,
  wrong = null,
  onMake,
}: {
  data: PoolOptions;
  busy?: boolean;
  /** What was wrong with the last try. */
  wrong?: unknown;
  onMake: (body: PoolIn) => void;
}) {
  const [name, setName] = useState("");
  const [chosenId, setChosenId] = useState<number | null>(null);
  const [until, setUntil] = useState<"end" | "round">("end");
  const [predigol, setPredigol] = useState(true);
  const chosen = useMemo(
    () => data.options.find((o) => o.competition.id === chosenId) ?? data.options[0],
    [data.options, chosenId],
  );
  if (!chosen)
    return (
      <Card as="div">
        <EmptyState title={t("pools.make.none.title")} body={t("pools.make.none.text")} />
      </Card>
    );
  const ofName = isCode(wrong, "invalid_name") || isCode(wrong, "name_goes_elsewhere");
  return (
    <form
      onSubmit={(e: FormEvent) => {
        e.preventDefault();
        if (!busy)
          onMake({
            name,
            competition_id: chosen.competition.id,
            only_round: until === "round",
            predigol,
          });
      }}
      className="max-w-xl space-y-5"
      data-testid="pool-form"
    >
      <Field label={t("pools.make.name")} error={ofName ? problem(wrong) : null}>
        {(control) => (
          <input
            {...control}
            value={name}
            onChange={(e) => setName(e.target.value)}
            maxLength={40}
            placeholder={t("pools.make.placeholder")}
            autoComplete="off"
            className={fieldVariants()}
            data-testid="pool-name"
          />
        )}
      </Field>
      <div className="space-y-1.5">
        <FieldLabel>{t("pools.make.competition")}</FieldLabel>
        <Competition
          options={data.options}
          chosen={chosen}
          onChoose={(o) => setChosenId(o.competition.id)}
        />
        <p className={NOTE} data-testid="pool-starts">
          {t("pools.make.starts", {
            when: whenCloses(chosen.starts_at),
            round: roundName(chosen, {
              competition: chosen.competition,
              tournament: chosen.tournament,
            }),
          })}
        </p>
      </div>
      <div className="space-y-1.5">
        <FieldLabel>{t("pools.make.until")}</FieldLabel>
        <Segmented
          value={until}
          onChange={setUntil}
          options={[
            { value: "end", label: t("pools.make.end") },
            { value: "round", label: t("pools.make.round") },
          ]}
          label={t("pools.make.until")}
          size="lg"
          full
          testId="pool-until"
        />
      </div>
      <Card as="div" className="px-4 py-1">
        <SwitchRow
          on={predigol}
          onToggle={() => setPredigol((on) => !on)}
          title={t("pools.make.predigol")}
          testId="pool-predigol"
        />
      </Card>
      <SeenAs key={data.seen_as} name={data.seen_as} must={data.must_name} />
      <div className="space-y-2">
        {wrong && !ofName ? (
          <p role="alert" className="text-sm text-warning">
            {problem(wrong)}
          </p>
        ) : null}
        <Button
          type="submit"
          block
          loading={busy}
          disabled={name.trim().length < 3 || data.must_name}
          data-testid="pool-submit"
        >
          {t("pools.make.submit")}
        </Button>
        <p className={NOTE}>{t("pools.make.after")}</p>
        <p className={NOTE}>{t("pools.make.limits")}</p>
      </div>
    </form>
  );
}

export function NewPoolPage() {
  const query = useQuery(live.poolOptions);
  const client = useQueryClient();
  const navigate = useNavigate();
  const data = query.data?.data;
  const make = useMutation({
    mutationFn: (body: PoolIn) => v1.makePool(body),
    onSuccess: async (made) => {
      await client.invalidateQueries({ queryKey: live.pools.queryKey, exact: true });
      // to its group: its link is the next thing
      if (made.data)
        await navigate({
          to: "/polla/$id",
          params: { id: String(made.data.id) },
          hash: "tab=grupo",
          replace: true,
        });
    },
  });
  return (
    <div className="space-y-4" data-testid="pool-new-page">
      <Head title={t("pools.make.title")} line={t("pools.make.subtitle")} back={t("pools.back")} />
      {data ? (
        <NewPoolForm
          data={data}
          busy={make.isPending}
          wrong={make.error}
          onMake={(body) => make.mutate(body)}
        />
      ) : query.isError ? (
        <ErrorState error={query.error} onRetry={() => void query.refetch()} />
      ) : (
        <SkeletonCards count={3} />
      )}
    </div>
  );
}
