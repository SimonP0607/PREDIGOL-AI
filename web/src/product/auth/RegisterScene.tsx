/**
 * The left half of «Crea tu cuenta» at a desk (UX-638): the pitch of the sign-in, with what opening an account gives - the free days, what
 * there is inside, in the public page's own words, and what a month costs after them. It stays in place while the form goes by. Hidden
 * under 1024 px, where the form is one column and says the free days above it and the price under its button.
 */
import { Check } from "lucide-react";
import { BrandCrest } from "@/components/brand/Brand";
import { t } from "@/lib/i18n";

const INSIDE = ["matches", "picks", "odds", "news", "games", "notices"] as const;

export function RegisterScene({
  days,
  price,
}: {
  /** The free days of a new account; until they are known their line keeps its room. */
  days: number | undefined;
  /** «150.000 COP o 50 USD al mes», or null while the owner has set no price. */
  price: string | null;
}) {
  return (
    <aside
      data-testid="register-scene"
      // the crest stands in the centre circle (168 px down); in a low window the whole goes up, so that the price is never cut
      className="surface-pitch sticky top-0 hidden h-screen w-[46%] max-w-[46rem] shrink-0 flex-col items-center overflow-hidden border-y-0 border-l-0 px-8 pb-6 pt-[clamp(1.5rem,calc(50vh-17rem),6.25rem)] lg:flex xl:px-12"
    >
      <span aria-hidden className="scene scene-kickoff" style={{ height: "100%" }} />
      <div className="relative flex w-full max-w-[30rem] flex-col items-center text-center">
        <BrandCrest size={136} />
        <p className="mt-5 min-h-[1lh] text-overline text-gold">
          {days ? t("auth.signup.scene.free", { count: days }) : null}
        </p>
        <p className="mt-2 font-display text-[2rem] font-bold leading-tight tracking-tight text-balance xl:text-[2.375rem]">
          {t("auth.signup.scene.title")}
        </p>
        <ul className="mt-7 grid grid-cols-2 gap-x-6 gap-y-3 text-left">
          {INSIDE.map((key) => (
            <li key={key} className="flex items-start gap-2.5 text-sm leading-snug text-balance">
              <Check aria-hidden className="mt-px h-4 w-4 shrink-0 text-primary" />
              {t(`auth.signup.scene.${key}`)}
            </li>
          ))}
        </ul>
        {price ? (
          <p className="mt-7 w-full border-t border-border pt-5 text-sm leading-relaxed text-balance text-muted-foreground">
            {t("auth.signup.then", { price })}
          </p>
        ) : null}
      </div>
    </aside>
  );
}
