/// <reference types="bun" />
/** The carousel of picks (UX-275): a strip, never a vertical list; arrows, a position, keyboard and no auto-advance. */
import { describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import { Carousel } from "./Carousel";

setLocale("es");

const draw = (n: number) =>
  renderToStaticMarkup(
    <Carousel label="Picks del partido" slideLabel={(p, total) => `Pick ${p} de ${total}`}>
      {Array.from({ length: n }, (_, i) => (
        <p key={i}>card {i}</p>
      ))}
    </Carousel>,
  );

describe("the carousel", () => {
  test("several slides: a horizontal strip with the position, dots and arrows", () => {
    const html = draw(4);
    expect(html).toContain('data-testid="carousel-strip"');
    expect(html).toMatch(/class="[^"]*overflow-x-auto[^"]*"/);
    expect(html).toMatch(/class="[^"]*flex[^"]*snap-x/);
    expect(html).toContain('data-testid="carousel-position"');
    expect(html).toContain('data-testid="carousel-dots"');
    expect(html).toContain('data-testid="carousel-prev"');
    expect(html).toContain('data-testid="carousel-next"');
    expect(html.match(/data-testid="carousel-slide"/g)).toHaveLength(4);
    expect(html).toContain("1 de 4");
  });

  test("the strip is the containing block of its slides' absolute parts, so they never widen the page (UX-278)", () => {
    // A scrolling box clips only what it contains: without `relative` the probability bars and the sr-only text of the
    // slides still to scroll to stuck out and made the page 1403 px wide on a 390 px phone.
    expect(draw(4)).toMatch(/data-testid="carousel-strip"[^>]*class="[^"]*\brelative\b/);
  });

  test("the strip is a named, focusable region; each slide names its place", () => {
    const html = draw(3);
    expect(html).toContain('role="region"');
    expect(html).toContain('aria-label="Picks del partido"');
    expect(html).toContain('tabindex="0"');
    expect(html).toContain('aria-label="Pick 2 de 3"');
  });

  test("arrows only from a tablet up; a phone scrolls with the finger", () => {
    const html = draw(3);
    const prev = html.slice(
      html.lastIndexOf("<button", html.indexOf('data-testid="carousel-prev"')),
    );
    expect(prev).toMatch(/class="hidden [^"]*md:inline-flex/);
  });

  test("how many are in view follows the container: one, two from 40 rem, three from 64 rem", () => {
    const html = draw(5);
    expect(html).toContain("basis-full");
    expect(html).toContain("@[40rem]:basis-[calc((100%-0.75rem)/2)]");
    expect(html).toContain("@[64rem]:basis-[calc((100%-1.5rem)/3)]");
  });

  test("never more places than slides, and no counter nor arrows where all of them are in view (UX-584)", () => {
    // the row of the counter, the dots and the arrows, by the width from which nothing is left to slide
    const controls = (n: number) =>
      /<div class="([^"]*)"><p class="[^"]*"[^>]*data-testid="carousel-position"/.exec(
        draw(n),
      )?.[1];
    expect(controls(2)).toContain("@[40rem]:hidden");
    expect(controls(3)).toContain("@[64rem]:hidden");
    expect(controls(3)).not.toContain("@[40rem]:hidden");
    expect(controls(4)).not.toContain("hidden");
    expect(draw(2)).toContain("@[40rem]:basis-");
    expect(draw(2)).not.toContain("@[64rem]:basis-");
    expect(draw(1)).not.toContain("rem]:basis-");
  });

  test("`single`: one slide at a time whatever the width, with the arrows on a phone too (second audit)", () => {
    const html = renderToStaticMarkup(
      <Carousel label="Picks del partido" slideLabel={(p, total) => `Pick ${p} de ${total}`} single>
        {[0, 1, 2].map((i) => (
          <p key={i}>card {i}</p>
        ))}
      </Carousel>,
    );
    expect(html).not.toContain("@[40rem]:basis-");
    const prev = html.slice(
      html.lastIndexOf("<button", html.indexOf('data-testid="carousel-prev"')),
    );
    expect(prev).toMatch(/class="inline-flex /);
  });

  test("one slide: no counter, no arrows, nothing to move", () => {
    const html = draw(1);
    expect(html).not.toContain('data-testid="carousel-position"');
    expect(html).not.toContain('data-testid="carousel-prev"');
    expect(html).toContain("card 0");
  });

  test("no slides, nothing drawn", () => {
    expect(draw(0)).toBe("");
  });

  test("it never advances by itself", () => {
    const source = Bun.file(new URL("./Carousel.tsx", import.meta.url).pathname);
    return source.text().then((text) => {
      expect(text).not.toMatch(/setInterval|autoplay|autoPlay/);
    });
  });
});
