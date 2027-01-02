/** The PrediGol crest and wordmark. The crest is the brand's main asset (public/brand). */
import { cn } from "@/lib/utils";

export function BrandMark({
  size = 32,
  className,
  alt = "PrediGol",
  first = false,
}: {
  size?: number;
  className?: string;
  /** Empty beside the wordmark, which already says the name. */
  alt?: string;
  /** What is on the screen while the app comes: it does not wait in line behind the app's own files (UX-616). */
  first?: boolean;
}) {
  return (
    // The crest is in the header of every page: 6 KB on a phone instead of 33 (UX-370, UX-619); a browser that cannot read AVIF takes
    // the PNG. `contents` leaves the image where it was in its row, and the hidden source takes no place (nor a gap) in it.
    <picture className="contents">
      <source
        className="hidden"
        srcSet="/brand/predigol-mark-64.avif 1x, /brand/predigol-mark-128.avif 2x"
        type="image/avif"
      />
      <img
        src="/brand/predigol-mark-64.png"
        srcSet="/brand/predigol-mark-64.png 1x, /brand/predigol-mark-128.png 2x"
        width={size}
        height={size}
        alt={alt}
        decoding="async"
        fetchPriority={first ? "high" : undefined}
        className={cn("shrink-0 select-none object-contain", className)}
        draggable={false}
      />
    </picture>
  );
}

/**
 * The name, drawn: the outline of its eight letters in Archivo, 1 KB. Written, they brought their whole font, 34 KB in front of the app on
 * every first visit (UX-620). An empty `tagline` keeps its line and says nothing.
 */
export function Wordmark({
  className,
  tagline,
}: {
  className?: string;
  tagline?: string | undefined;
}) {
  return (
    <span className={cn("flex min-w-0 flex-col leading-none", className)}>
      <span data-brand-word role="img" aria-label="PrediGol" className="flex shrink-0">
        <img
          src="/brand/predigol-word.svg"
          alt=""
          width={79}
          height={18}
          decoding="async"
          // in rem: it grows with the phone's large letters, as the words beside it do
          className="h-[1.125rem] w-[4.92rem] max-w-none select-none"
          draggable={false}
        />
      </span>
      {tagline === undefined ? null : (
        // Under 400 px the tagline gives its room to the header's controls (touch-sized on a phone): at 375 px it was cut
        // with «…» (UX-095; it was hidden only under 375). It is part of the logo (its link is named «PrediGol»), so the
        // 12 px minimum of a reader's text does not apply (plan UX, A15). Its line leaves room for the accent of «FÚTBOL», that
        // `truncate` cut, and the whole takes the same height as before.
        <span
          data-brand-tagline
          className="-mb-0.5 mt-0.5 min-h-[0.875rem] truncate text-[0.625rem] font-medium uppercase leading-[0.875rem] tracking-[0.14em] text-subtle-foreground max-[399px]:hidden"
        >
          {tagline}
        </span>
      )}
    </span>
  );
}

export function BrandLogo({
  size = 32,
  tagline,
  className,
  first = false,
}: {
  size?: number;
  tagline?: string | undefined;
  className?: string;
  first?: boolean;
}) {
  return (
    <span className={cn("flex min-w-0 items-center gap-2.5", className)}>
      {/* the wordmark says the name: the crest beside it is decoration, and a link around the two is named by what
      is on the screen (WCAG 2.5.3) */}
      <BrandMark size={size} alt="" first={first} />
      <Wordmark tagline={tagline} />
    </span>
  );
}

/** The large crest for the sign-in screen. `alt`: empty in what is drawn while the app comes, where its name would bring the letters first. */
export function BrandCrest({
  size = 168,
  className,
  alt = "PrediGol",
}: {
  size?: number;
  className?: string;
  alt?: string;
}) {
  return (
    <picture>
      {/* 10 KB on a plain screen, 19 on a fine one, instead of 74 for everybody (UX-370, UX-619): at this size nobody tells a finer
          one from it */}
      <source
        srcSet="/brand/predigol-logo-192.avif 1x, /brand/predigol-logo-384.avif 2x"
        type="image/avif"
      />
      <source srcSet="/brand/predigol-logo-512.webp" type="image/webp" />
      <img
        src="/brand/predigol-logo-256.png"
        width={size}
        height={size}
        alt={alt}
        className={cn(
          "select-none object-contain drop-shadow-[0_18px_40px_rgba(0,0,0,0.45)]",
          className,
        )}
        draggable={false}
      />
    </picture>
  );
}
