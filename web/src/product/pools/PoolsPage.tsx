/** «La polla» (UX-563): the reader's groups, what they have still to say, and the way to make one or to enter PrediGol's own. */
import { useEffect, type ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "@tanstack/react-router";
import { ChevronRight, Medal } from "lucide-react";
import { toast } from "@/lib/toast";
import { Button, buttonVariants } from "@/components/ui/button";
import { v1 } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import type { PoolCard as Item, PoolHead, PoolMissing, Pools } from "@/lib/api/v1/types_pools";
import { fmtInt } from "@/lib/i18n/format";
import { cn } from "@/lib/utils";
import { keepSteps } from "@/product/home/newcomer";
import { ordinal } from "@/product/shared/ordinal";
import { SECTION_TITLE } from "@/product/shared/pageTitle";
import { Card, EmptyState, ErrorState, PageTitle, SkeletonCards } from "@/product/shared/States";
import { followed, poolName, problem, whenCloses } from "./model";
import { NOTE } from "./pieces";
import { t } from "./text";

/** What the reader has still to say, before everything else. */
export function Missing({ m }: { m: PoolMissing }) {
  const when = whenCloses(m.first_at);
  return (
    <Card
      as="section"
      className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 border-primary/40 bg-primary-soft p-4"
      data-testid="pools-missing"
    >
      <div className="min-w-0 flex-[1_1_14rem]">
        <h2 className="font-display text-lg font-bold leading-snug">
          {t("pools.missing.title", { count: m.count })}
        </h2>
        <p className="text-sm text-foreground-soft">
          {t(m.count === 1 ? "pools.missing.only" : "pools.missing.first", { when })}
        </p>
      </div>
      <Link
        to="/polla/$id"
        params={{ id: String(m.pool_id) }}
        className={cn(buttonVariants({ variant: "primary" }), "flex-[1_0_9rem] sm:flex-none")}
        data-testid="pools-missing-go"
      >
        {t("pools.missing.go", { count: m.count })}
      </Link>
    </Card>
  );
}

function Name({ p, extra }: { p: PoolHead; extra?: string | undefined }) {
  return (
    <span className="min-w-0 flex-1">
      <span className="block break-words text-sm font-semibold leading-snug [overflow-wrap:anywhere]">
        {poolName(p)}
      </span>
      <span className={cn(NOTE, "block")}>{[followed(p), extra].filter(Boolean).join(" · ")}</span>
    </span>
  );
}

const ROW =
  "flex min-h-14 items-center gap-3 px-4 py-2.5 transition-colors hover:bg-elevated/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring";

function Row({ p }: { p: Item }) {
  const extra =
    p.state === "closed" ? t("pools.list.closed") : p.official ? t("pools.openToAll") : undefined;
  return (
    <li className="border-t border-border first:border-t-0">
      <Link
        to="/polla/$id"
        params={{ id: String(p.id) }}
        hash={p.state === "open" ? "" : "tab=tabla"}
        className={ROW}
        data-testid="pools-row"
      >
        <Name p={p} extra={extra} />
        <span className="shrink-0 text-right">
          {p.place === null ? (
            <span className={NOTE}>{t("pools.list.people", { count: p.people })}</span>
          ) : (
            <>
              <span className="numeric block font-display text-lg font-bold leading-tight text-primary">
                {ordinal(p.place)}
              </span>
              <span className={cn(NOTE, "numeric")}>
                {t("pools.list.of", { count: fmtInt(p.players) })}
              </span>
            </>
          )}
        </span>
        <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-muted-foreground" />
      </Link>
    </li>
  );
}

function List({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section>
      <h2 className={cn(SECTION_TITLE, "mb-2")}>{title}</h2>
      <Card as="div" className="overflow-hidden">
        <ul>{children}</ul>
      </Card>
    </section>
  );
}

export function PoolsView({
  pools: d,
  busy = false,
  onEnter,
}: {
  pools: Pools;
  busy?: boolean;
  /** Enters PrediGol's own. */
  onEnter: (code: string) => void;
}) {
  const open = d.pools.filter((p) => p.state === "open");
  const over = d.pools.filter((p) => p.state !== "open");
  const offer = d.official;
  return (
    <div className="space-y-5">
      {d.missing ? <Missing m={d.missing} /> : null}
      <div className="grid gap-5 lg:grid-cols-2 lg:items-start lg:gap-x-6">
        <div className="min-w-0 space-y-3">
          {open.length > 0 ? (
            <List title={t("pools.list.title")}>
              {open.map((p) => (
                <Row key={p.id} p={p} />
              ))}
            </List>
          ) : null}
          {offer ? (
            <List title={t("pools.list.toAll")}>
              <li
                className="flex min-h-14 flex-wrap items-center justify-between gap-3 px-4 py-2.5"
                data-testid="pools-offer"
              >
                <Name p={offer} />
                <Button size="sm" loading={busy} onClick={() => onEnter(offer.code)}>
                  {t("pools.list.join")}
                </Button>
              </li>
            </List>
          ) : open.length > 0 ? null : (
            <Card as="div">
              <EmptyState
                icon={<Medal aria-hidden className="h-5 w-5" />}
                title={t("pools.list.none.title")}
                body={t("pools.list.none.text")}
              />
            </Card>
          )}
          <Link
            to="/polla/crear"
            className={cn(
              buttonVariants({ variant: d.pools.length > 0 || offer ? "secondary" : "primary" }),
              "w-full",
            )}
            data-testid="pools-make"
          >
            {t("pools.list.make")}
          </Link>
          <p className={cn(NOTE, "flex flex-wrap items-center gap-x-2")}>
            <span>{t("pools.money")}</span>
            <Link
              to="/polla/reglas"
              className="tap-y relative rounded-sm font-semibold text-primary underline-offset-4 hover:underline"
            >
              {t("pools.list.rules")}
            </Link>
          </p>
        </div>
        {over.length > 0 ? (
          <List title={t("pools.list.over")}>
            {over.map((p) => (
              <Row key={p.id} p={p} />
            ))}
          </List>
        ) : null}
      </div>
    </div>
  );
}

export function PoolsPage() {
  // «Arma la polla con tus amigos» (UX-640) is done, however they came here
  useEffect(() => void keepSteps(["pool"]), []);
  const query = useQuery(live.pools);
  const client = useQueryClient();
  const navigate = useNavigate();
  const d = query.data?.data;
  const enter = useMutation({
    mutationFn: (code: string) => v1.joinPool(code),
    onSuccess: async (made) => {
      await client.invalidateQueries({ queryKey: live.pools.queryKey, exact: true });
      if (made.data) await navigate({ to: "/polla/$id", params: { id: String(made.data.id) } });
    },
    onError: (e, code) => {
      // the name the others would see says part of their address: the page of the link asks for another
      if ((d?.must_name ?? false) && d?.official?.code === code)
        void navigate({ to: "/polla/i/$code", params: { code } });
      else toast.error(problem(e));
    },
  });
  return (
    <div className="space-y-4" data-testid="pools-page">
      <PageTitle title={t("pools.title")} subtitle={t("pools.subtitle")} />
      {d ? (
        <PoolsView pools={d} busy={enter.isPending} onEnter={(code) => enter.mutate(code)} />
      ) : query.isError ? (
        <ErrorState error={query.error} onRetry={() => void query.refetch()} />
      ) : (
        <SkeletonCards count={3} />
      )}
    </div>
  );
}
