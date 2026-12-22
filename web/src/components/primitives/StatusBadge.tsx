import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

/**
 * The tag of «Noche de partido» (plan maestro UX/UI 2026, wave 2): a 24 px pill that names a state, in the product and
 * in the console. Its colour never informs alone: the word is the state, and most carry an icon or a dot.
 */
const badge = cva(
  "inline-flex h-6 items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 text-xs font-semibold",
  {
    variants: {
      tone: {
        neutral: "bg-foreground/[0.07] text-foreground-soft",
        positive: "bg-positive-soft text-positive",
        negative: "bg-negative-soft text-negative",
        warning: "bg-warning-soft text-warning",
        info: "bg-info-soft text-info",
        brand: "bg-primary-soft text-primary",
        // what PrediGol recommends, and the membership
        gold: "bg-gold-soft text-gold-strong",
      },
    },
    defaultVariants: { tone: "neutral" },
  },
);

export type BadgeTone = NonNullable<VariantProps<typeof badge>["tone"]>;

export function StatusBadge({
  children,
  tone,
  dot = true,
  className,
}: {
  children: React.ReactNode;
  tone?: BadgeTone;
  dot?: boolean;
  className?: string | undefined;
}) {
  return (
    <span className={cn(badge({ tone }), className)}>
      {dot ? <span className="h-1.5 w-1.5 shrink-0 rounded-full bg-current opacity-80" /> : null}
      {children}
    </span>
  );
}
