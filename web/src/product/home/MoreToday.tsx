/**
 * «Más para hoy» (UX-583): what «La polla», «Qué le sirve», «Rachas» and «El reto del día» have to say today, a line each and one card. They
 * came one by one, each with a card of its own at the foot of the page: four boxes under everything, and one of them said until when a score
 * could still be put. The one that will not wait goes first. A module with nothing today has no line, and a day without lines no card.
 */
import { Zap } from "lucide-react";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { HomeChallenge } from "@/product/challenge/HomeChallenge";
import { HomePool } from "@/product/pools/HomePool";
import { HomeServes } from "@/product/serves/HomeServes";
import { Card, SectionHeader } from "@/product/shared/States";
import { HomeStreak } from "@/product/streaks/HomeStreak";

export function MoreToday({ className }: { className?: string }) {
  return (
    <section className={cn("hidden has-[li]:block", className)} data-testid="home-more">
      <SectionHeader
        title={t("home.more")}
        icon={<Zap aria-hidden className="h-4 w-4 shrink-0 text-primary" />}
      />
      <Card className="mt-3 overflow-hidden">
        <ul className="grid gap-px bg-border/70 @2xl:grid-cols-2 @2xl:[&>li:last-child:nth-child(odd)]:col-span-2">
          <HomePool />
          <HomeServes />
          <HomeStreak />
          <HomeChallenge />
        </ul>
      </Card>
    </section>
  );
}
