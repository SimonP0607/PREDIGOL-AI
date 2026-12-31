/**
 * Who is in a «polla» (UX-563), its link, and what whoever made it may do with it: another name, somebody out - and back -, or the end of
 * it. PrediGol's own holds every reader: nobody reads its list.
 */
import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { LogOut, MessageCircle, Pencil, RefreshCw } from "lucide-react";
import { toast } from "@/lib/toast";
import { Button, buttonVariants } from "@/components/ui/button";
import { Field } from "@/components/ui/form-field";
import { fieldVariants } from "@/components/ui/field";
import { v1 } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import type { PoolPeople, PoolPerson } from "@/lib/api/v1/types_pools";
import { useAuth } from "@/lib/auth/AuthProvider";
import { cn } from "@/lib/utils";
import { ConfirmAction } from "@/product/shared/Confirm";
import { SECTION_TITLE } from "@/product/shared/pageTitle";
import { Card, ErrorState, SkeletonCards } from "@/product/shared/States";
import { invitePath, inviteText, poolName, problem } from "./model";
import { CopyLink, NOTE, SeenAs } from "./pieces";
import { t } from "./text";

function Rename({ id, name, onDone }: { id: number; name: string; onDone: () => void }) {
  const [value, setValue] = useState(name);
  const client = useQueryClient();
  const save = useMutation({
    mutationFn: () => v1.renamePool(id, value),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ["v1", "pools"] });
      onDone();
    },
  });
  return (
    <form
      onSubmit={(e: FormEvent) => {
        e.preventDefault();
        save.mutate();
      }}
      className="flex flex-wrap items-start gap-2 pt-1"
      data-testid="pool-rename"
    >
      <Field
        label={t("pools.group.renameTitle")}
        error={save.isError ? problem(save.error) : null}
        className="flex-[1_1_14rem]"
      >
        {(control) => (
          <input
            {...control}
            value={value}
            onChange={(e) => setValue(e.target.value)}
            maxLength={40}
            className={fieldVariants()}
          />
        )}
      </Field>
      <Button
        type="submit"
        loading={save.isPending}
        disabled={value.trim().length < 3 || value.trim() === name}
        className="mt-[1.375rem]"
      >
        {t("pools.group.save")}
      </Button>
    </form>
  );
}

function Person({
  p,
  manage,
  busy,
  onOut,
}: {
  p: PoolPerson;
  manage: boolean;
  busy: boolean;
  onOut: (p: PoolPerson, out: boolean) => void;
}) {
  return (
    <li
      className="flex min-h-12 items-center justify-between gap-3 border-t border-border px-4 py-1.5 first:border-t-0"
      data-testid="pool-person"
    >
      <span className="min-w-0 break-words text-sm font-semibold [overflow-wrap:anywhere]">
        {p.me ? t("pools.me") : p.name}
        {p.owner ? (
          <span className={cn(NOTE, "ml-2 font-normal")}>{t("pools.group.owner")}</span>
        ) : null}
      </span>
      {!manage || p.owner ? null : p.out ? (
        <Button variant="text" size="sm" disabled={busy} onClick={() => onOut(p, false)}>
          {t("pools.group.letBack")}
        </Button>
      ) : (
        <ConfirmAction
          trigger={
            <Button variant="text" size="sm" disabled={busy} className="text-muted-foreground">
              {t("pools.group.putOut")}
            </Button>
          }
          title={t("pools.group.putOutTitle", { name: p.name })}
          body={t("pools.group.putOutText")}
          confirm={t("pools.group.putOut")}
          onConfirm={() => onOut(p, true)}
          testId="pool-out"
        />
      )}
    </li>
  );
}

export function PoolGroupView({
  group,
  busy = false,
  onOut,
  onNewLink,
  onClose,
  onLeave,
}: {
  group: PoolPeople;
  busy?: boolean;
  onOut: (p: PoolPerson, out: boolean) => void;
  onNewLink: () => void;
  onClose: () => void;
  onLeave: () => void;
}) {
  const { pool } = group;
  const seen = useAuth().user?.display_name ?? "";
  const [naming, setNaming] = useState(false);
  const open = pool.state === "open";
  const path = invitePath(group.code);
  const inside = group.people.filter((p) => !p.out);
  const out = group.people.filter((p) => p.out);
  const manage = pool.mine && open;
  return (
    <div className="grid gap-3 lg:grid-cols-2 lg:items-start lg:gap-x-6">
      <div className="min-w-0 space-y-3">
        {open ? (
          <Card as="section" className="space-y-3 p-4" data-testid="pool-invite">
            <div className="space-y-0.5">
              <h2 className={SECTION_TITLE}>{t("pools.group.invite")}</h2>
              <p className={NOTE}>
                {t(pool.official ? "pools.group.official" : "pools.group.inviteText")}
              </p>
            </div>
            <div className="grid gap-2 min-[420px]:grid-cols-2">
              <a
                href={`https://wa.me/?text=${encodeURIComponent(`${inviteText(pool)} ${typeof window === "undefined" ? "" : window.location.origin}${path}`)}`}
                target="_blank"
                rel="noopener noreferrer"
                className={cn(buttonVariants({ variant: "primary" }), "px-3")}
                data-testid="pool-whatsapp"
              >
                <MessageCircle aria-hidden />
                {t("pools.group.whatsapp")}
              </a>
              <CopyLink path={path} className="px-3" />
            </div>
            {manage ? (
              // a link that got away: before, the only way was to put people out one by one (UX-569)
              <ConfirmAction
                trigger={
                  <Button variant="text" size="sm" disabled={busy} className="-ml-3.5">
                    <RefreshCw aria-hidden />
                    {t("pools.group.newLink")}
                  </Button>
                }
                title={t("pools.group.newLinkTitle")}
                body={t("pools.group.newLinkText")}
                confirm={t("pools.group.newLink")}
                onConfirm={onNewLink}
                testId="pool-new-link"
              />
            ) : null}
          </Card>
        ) : null}
        <SeenAs name={seen} must={false} />
        <div className="flex flex-wrap gap-2">
          {manage ? (
            <>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => setNaming((on) => !on)}
                aria-expanded={naming}
              >
                <Pencil aria-hidden />
                {t("pools.group.rename")}
              </Button>
              <ConfirmAction
                trigger={
                  <Button variant="secondary" size="sm" disabled={busy}>
                    {t("pools.group.close")}
                  </Button>
                }
                title={t("pools.group.closeTitle", { name: poolName(pool) })}
                body={t("pools.group.closeText")}
                confirm={t("pools.group.close")}
                onConfirm={onClose}
                testId="pool-close"
              />
            </>
          ) : (
            <ConfirmAction
              trigger={
                <Button variant="secondary" size="sm" disabled={busy}>
                  <LogOut aria-hidden />
                  {t("pools.group.leave")}
                </Button>
              }
              title={t("pools.group.leaveTitle", { name: poolName(pool) })}
              body={t(open ? "pools.group.leaveText" : "pools.group.leaveOverText")}
              confirm={t("pools.group.leave")}
              onConfirm={onLeave}
              testId="pool-leave"
            />
          )}
        </div>
        {naming && manage ? (
          <Rename id={pool.id} name={pool.name} onDone={() => setNaming(false)} />
        ) : null}
      </div>
      {inside.length > 0 ? (
        <div className="min-w-0 space-y-3">
          <section>
            <div className="mb-2 flex items-baseline justify-between gap-3">
              <h2 className={SECTION_TITLE}>{t("pools.group.people")}</h2>
              {group.most ? (
                <span className={NOTE}>
                  {t("pools.group.count", { count: inside.length, most: group.most })}
                </span>
              ) : null}
            </div>
            <Card as="div" className="overflow-hidden">
              <ul data-testid="pool-people">
                {inside.map((p) => (
                  <Person key={p.member} p={p} manage={manage} busy={busy} onOut={onOut} />
                ))}
              </ul>
            </Card>
          </section>
          {out.length > 0 ? (
            <section>
              <h2 className={cn(SECTION_TITLE, "mb-2")}>{t("pools.group.outTitle")}</h2>
              <Card as="div" className="overflow-hidden">
                <ul data-testid="pool-people-out">
                  {out.map((p) => (
                    <Person key={p.member} p={p} manage={manage} busy={busy} onOut={onOut} />
                  ))}
                </ul>
              </Card>
            </section>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}

export function PoolGroupTab({ id }: { id: string }) {
  const query = useQuery(live.poolPeople(id));
  const client = useQueryClient();
  const navigate = useNavigate();
  const group = query.data?.data;
  const act = useMutation({
    mutationFn: async (what: {
      do: "out" | "link" | "close" | "leave";
      member?: number;
      out?: boolean;
    }) => {
      if (what.do === "out") await v1.putOutOfPool(Number(id), what.member ?? 0, what.out === true);
      else if (what.do === "link") await v1.newPoolLink(Number(id));
      else if (what.do === "close") await v1.closePool(Number(id));
      else await v1.leavePool(Number(id));
    },
    onSuccess: async (_, what) => {
      if (what.do === "leave") {
        client.removeQueries({ queryKey: ["v1", "pools", id] });
        await client.invalidateQueries({ queryKey: live.pools.queryKey, exact: true });
        await navigate({ to: "/polla" });
      } else await client.invalidateQueries({ queryKey: ["v1", "pools"] });
      if (what.do === "link") toast.success(t("pools.group.newLinkDone"));
    },
    onError: (e) => toast.error(problem(e)),
  });
  if (group)
    return (
      <PoolGroupView
        group={group}
        busy={act.isPending}
        onOut={(p, out) => act.mutate({ do: "out", member: p.member, out })}
        onNewLink={() => act.mutate({ do: "link" })}
        onClose={() => act.mutate({ do: "close" })}
        onLeave={() => act.mutate({ do: "leave" })}
      />
    );
  if (query.isError) return <ErrorState error={query.error} onRetry={() => void query.refetch()} />;
  return <SkeletonCards count={3} />;
}
