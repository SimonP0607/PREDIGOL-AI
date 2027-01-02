/**
 * The link of a «polla» (UX-563): what it is, how it is played and the way in. Anybody may open it, without an account: it says its name, its
 * competition and how many are in it, and nobody's name. To enter it takes an account and an active membership; whoever has them enters here,
 * and whoever has none opens one from here, while that is open, and is brought back (UX-632).
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate, useParams } from "@tanstack/react-router";
import { TeamLogo } from "@/components/football/Logos";
import { Button, buttonVariants } from "@/components/ui/button";
import { LiveApiError, v1 } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import type { PoolInvite } from "@/lib/api/v1/types_pools";
import { useAuth } from "@/lib/auth/AuthProvider";
import { fmtInt } from "@/lib/i18n/format";
import { cn } from "@/lib/utils";
import { Card, EmptyState, ErrorState, SkeletonCards } from "@/product/shared/States";
import { registerPath } from "@/product/auth/wayBack";
import { LoginContact } from "@/product/support/LoginContact";
import { followed, invitePath, poolName, problem, shut } from "./model";
import { Head, HowItIsPlayed, NOTE, SeenAs } from "./pieces";
import { t } from "./text";

/**
 * Who opened it: nobody signed in - and the free days an account opened now would start with, null while none can be (UX-632) -, an account
 * without its membership, or a reader who may enter.
 */
export type Visitor =
  | { kind: "nobody"; free: number | null }
  | { kind: "limited" }
  | { kind: "reader"; seenAs: string; mustName: boolean };

export function InviteView({
  invite,
  code,
  visitor,
  busy = false,
  wrong = null,
  onEnter,
}: {
  invite: PoolInvite;
  code: string;
  /** Null while it is being found out. */
  visitor: Visitor | null;
  busy?: boolean;
  wrong?: unknown;
  onEnter: () => void;
}) {
  const closed = shut(invite);
  return (
    <div className="mx-auto max-w-xl space-y-4" data-testid="pool-invite-page">
      <Head
        title={t(invite.official ? "pools.invited.official" : "pools.invited.title")}
        line={`${poolName(invite)} · ${followed(invite)}`}
      />
      <Card as="section" className="flex flex-col items-center gap-2 px-4 py-6 text-center">
        {invite.teams.length > 0 ? (
          <span aria-hidden className="mb-1 flex gap-3">
            {invite.teams.map((team) => (
              <TeamLogo key={team.id} src={team.logo_url} name={team.name} size={44} />
            ))}
          </span>
        ) : null}
        <h2 className="text-balance font-display text-2xl font-bold leading-tight">
          {invite.people > 0
            ? t("pools.invited.with", { count: invite.people, n: fmtInt(invite.people) })
            : t("pools.invited.first")}
        </h2>
        {invite.predigol ? (
          <p className="text-sm text-muted-foreground">{t("pools.invited.predigol")}</p>
        ) : null}
      </Card>
      {closed ? (
        <p role="status" className="text-center text-sm font-semibold" data-testid="pool-shut">
          {closed}
        </p>
      ) : visitor === null ? null : visitor.kind === "reader" ? (
        <div className="space-y-3">
          <SeenAs key={visitor.seenAs} name={visitor.seenAs} must={visitor.mustName} />
          {wrong ? (
            <p role="alert" className="text-sm text-warning">
              {problem(wrong)}
            </p>
          ) : null}
          <Button
            block
            loading={busy}
            disabled={visitor.mustName}
            onClick={onEnter}
            data-testid="pool-enter"
          >
            {t("pools.invited.enter")}
          </Button>
        </div>
      ) : visitor.kind === "limited" ? (
        <div className="space-y-3 text-center">
          <p className="text-sm">{t("pools.invited.member")}</p>
          <Link
            to="/profile/$section"
            params={{ section: "membership" }}
            className={cn(buttonVariants({ variant: "primary" }), "w-full")}
            data-testid="pool-membership"
          >
            {t("pools.invited.membership")}
          </Link>
        </div>
      ) : (
        <div className="space-y-2 text-center">
          {visitor.free ? (
            <a
              href={registerPath(invitePath(code))}
              className={cn(buttonVariants({ variant: "primary" }), "w-full")}
              data-testid="pool-register"
            >
              {t("pools.invited.create")}
            </a>
          ) : null}
          <a
            href={`/login?next=${encodeURIComponent(invitePath(code))}`}
            className={cn(
              buttonVariants({ variant: visitor.free ? "secondary" : "primary" }),
              "w-full",
            )}
            data-testid="pool-sign-in"
          >
            {t("pools.invited.account")}
          </a>
          <p className={NOTE}>
            {visitor.free
              ? t("pools.invited.free", { count: visitor.free })
              : t("pools.invited.noAccount")}
          </p>
          <LoginContact />
        </div>
      )}
      <Card as="section" className="px-4 py-3.5">
        <HowItIsPlayed />
      </Card>
      <p className={cn(NOTE, "text-center")}>{t("pools.invited.adults")}</p>
    </div>
  );
}

export function InvitePage() {
  const { code } = useParams({ strict: false }) as { code: string };
  const auth = useAuth();
  const client = useQueryClient();
  const navigate = useNavigate();
  const signedIn = auth.status === "signed-in";
  // the same answer the sign-in asks for
  const options = useQuery({
    queryKey: ["auth", "options"],
    queryFn: v1.accountOptions,
    staleTime: 60_000,
    enabled: !signedIn,
  });
  const limited = signedIn && Boolean(auth.user?.membership?.limited);
  const invite = useQuery(live.poolInvite(code));
  const mine = useQuery({ ...live.pools, enabled: signedIn && !limited });
  const enter = useMutation({
    mutationFn: () => v1.joinPool(code),
    onSuccess: async (made) => {
      await client.invalidateQueries({ queryKey: live.pools.queryKey, exact: true });
      if (made.data)
        await navigate({
          to: "/polla/$id",
          params: { id: String(made.data.id) },
          replace: true,
        });
    },
  });
  const found = invite.data?.data;
  const me = mine.data?.data;
  const visitor: Visitor | null = !signedIn
    ? options.isPending
      ? null
      : { kind: "nobody", free: options.data?.trial_days ?? null }
    : limited
      ? { kind: "limited" }
      : me
        ? { kind: "reader", seenAs: me.seen_as, mustName: me.must_name }
        : null;
  if (found)
    return (
      <InviteView
        invite={found}
        code={code}
        visitor={visitor}
        busy={enter.isPending}
        wrong={enter.error}
        onEnter={() => enter.mutate()}
      />
    );
  const gone =
    invite.error instanceof LiveApiError &&
    (invite.error.status === 404 || invite.error.status === 422);
  return (
    <div className="mx-auto max-w-xl space-y-4">
      {gone ? (
        <Card as="div" className="p-4">
          <EmptyState
            page
            title={t("pools.invited.gone.title")}
            body={t("pools.invited.gone.text")}
          />
        </Card>
      ) : invite.isError ? (
        <ErrorState page error={invite.error} onRetry={() => void invite.refetch()} />
      ) : (
        <SkeletonCards count={3} />
      )}
    </div>
  );
}
