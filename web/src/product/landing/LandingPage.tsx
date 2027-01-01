/**
 * The page of whoever has no account (UX-624; the owner, 31-Dec-2026: «una landing page, sin ninguna interfaz de inicio, de partidos ni de
 * picks, que habla acerca de qué es PrediGol, imágenes del sistema, cómo actúa»). It is PrediGol's leaflet: what it is, how it goes with a
 * match from three days before to the final whistle, whether it is right, what it brings and what it costs.
 *
 * Only the server draws it (answer.tsx): it is words, pictures and one small program, and none of the product travels with it. It asks the
 * API nothing: every figure is fixed and carries its date (figures.ts). The screens are the product's own, with the crests drawn and
 * without the name of any player.
 */
import type { CSSProperties, ReactNode } from "react";
import type { Locale } from "@/lib/i18n/catalogs";
import { legalPath } from "@/product/legal/links";
import { dip, FIRST_SAID, LIGHTS, MATCH, SAID, thousands } from "./figures";
import { INPUTS, WORDS, type InputKey, type Told, type Words } from "./words";

/** Where the pictures are: a drawing never changes under the same name, another version goes in another folder (vite.config.ts). */
export const PICTURES = "/landing-1";

const ICONS = {
  right: ["M5 12h14", "m12 5 7 7-7 7"],
  down: ["M12 5v14", "m19 12-7 7-7-7"],
  tick: ["M20 6 9 17l-5-5"],
  table: [
    "M10 12h11",
    "M10 18h11",
    "M10 6h11",
    "M4 10h2",
    "M4 6h1v4",
    "M6 18H4c0-1 2-2 2-3s-1-1.5-2-1",
  ],
  form: ["M22 7 13.5 15.5 8.5 10.5 2 17", "M16 7h6v6"],
  chances: [
    "M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0Z",
    "M18 12a6 6 0 1 1-12 0 6 6 0 0 1 12 0Z",
    "M14 12a2 2 0 1 1-4 0 2 2 0 0 1 4 0Z",
  ],
  missing: [
    "M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2",
    "M13 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0Z",
    "m17 8 5 5",
    "m22 8-5 5",
  ],
  rest: ["M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"],
  lineups: [
    "M20.38 3.46 16 2a4 4 0 0 1-8 0L3.62 3.46a2 2 0 0 0-1.34 2.23l.58 3.47a1 1 0 0 0 .99.84H6v10c0 1.1.9 2 2 2h8a2 2 0 0 0 2-2V10h2.15a1 1 0 0 0 .99-.84l.58-3.47a2 2 0 0 0-1.34-2.23z",
  ],
  news: [
    "M15 18h-5",
    "M18 14h-8",
    "M4 22h16a2 2 0 0 0 2-2V4a2 2 0 0 0-2-2H8a2 2 0 0 0-2 2v16a2 2 0 0 1-4 0v-9a2 2 0 0 1 2-2h2",
    "M10 6h8v4h-8Z",
  ],
  houses: [
    "m16 16 3-8 3 8c-.87.65-1.92 1-3 1s-2.13-.35-3-1Z",
    "m2 16 3-8 3 8c-.87.65-1.92 1-3 1s-2.13-.35-3-1Z",
    "M7 21h10",
    "M12 3v18",
    "M3 7h2c2 0 5-1 7-2 2 1 5 2 7 2h2",
  ],
} as const satisfies Record<InputKey | "right" | "down" | "tick", readonly string[]>;

function Icon({ name }: { name: keyof typeof ICONS }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {ICONS[name].map((d) => (
        <path key={d} d={d} />
      ))}
    </svg>
  );
}

/** A picture in the two forms the browsers read; the first one of the page is not waited for by anything else. */
function Picture({
  name,
  alt,
  height,
  first = false,
  className,
}: {
  name: string;
  alt: string;
  height: number;
  first?: boolean;
  className?: string;
}) {
  return (
    <picture>
      <source srcSet={`${PICTURES}/${name}.avif`} type="image/avif" />
      <img
        src={`${PICTURES}/${name}.webp`}
        width={780}
        height={height}
        alt={alt}
        className={className}
        {...(first
          ? { fetchPriority: "high" as const }
          : { loading: "lazy" as const, decoding: "async" as const })}
      />
    </picture>
  );
}

function Phone({ children }: { children: ReactNode }) {
  return (
    <div className="phone">
      <div className="screen">{children}</div>
    </div>
  );
}

/** A screen of a step: the same pictures, in the same order, in the phone that stays and in each step. */
const STEPS = ["inicio", "llegan", "picks", "directo", "ayer"] as const;
const SCREEN = 1688;

function Head({
  over,
  title,
  body,
  gold,
}: {
  over?: string;
  title: ReactNode;
  body?: string;
  gold?: boolean;
}) {
  return (
    <div className="rise">
      {over ? <p className={gold ? "over gold" : "over"}>{over}</p> : null}
      <h2>{title}</h2>
      {body ? <p className="lead">{body}</p> : null}
    </div>
  );
}

function Actions({ w, second }: { w: Words; second: ReactNode }) {
  return (
    <>
      <div className="actions">
        <a className="button yes" href="/register">
          {w.start} <Icon name="right" />
        </a>
        {second}
      </div>
      <p className="ticks">
        {w.ticks.map((tick) => (
          <span key={tick}>
            <Icon name="tick" />
            {tick}
          </span>
        ))}
      </p>
    </>
  );
}

/** From an input's row to the crest, and from the crest to what comes out, in a square of 100. */
const intoCrest = (row: number) => {
  const y = ((row + 0.5) * 100) / INPUTS.length;
  return `M0 ${y} C 34 ${y}, 26 50, 50 50`;
};
const OUTS = [26.5, 51, 76] as const;
const outOfCrest = (y: number) => `M50 50 C 74 50, 66 ${y}, 100 ${y}`;

function Reads({ w }: { w: Words }) {
  const { reads } = w;
  const { forecast } = MATCH;
  return (
    <section className="part" id="reads">
      <div className="box reads">
        <Head over={reads.overline} title={reads.title} body={reads.body} />
        <div className="river">
          <ul className="inputs">
            {INPUTS.map((key) => (
              <li key={key}>
                <Icon name={key} />
                <div>
                  <b>{reads.inputs[key][0]}</b>
                  <span>{reads.inputs[key][1]}</span>
                </div>
              </li>
            ))}
          </ul>
          <div className="bed" aria-hidden="true">
            <svg viewBox="0 0 100 100" preserveAspectRatio="none">
              {[...INPUTS.map((_, i) => intoCrest(i)), ...OUTS.map(outOfCrest)].map((d) => (
                <path key={d} d={d} />
              ))}
              {[...INPUTS.map((_, i) => intoCrest(i)), ...OUTS.map(outOfCrest)].map((d, i) => (
                <path
                  key={`p${d}`}
                  className="pulse"
                  pathLength={100}
                  d={d}
                  style={{ "--d": `${-((i * 1.31) % 3.4)}s` } as CSSProperties}
                />
              ))}
            </svg>
            <div className="heart">
              <img
                src="/brand/predigol-logo-384.avif"
                width={90}
                height={90}
                alt=""
                loading="lazy"
              />
            </div>
          </div>
          <ul className="outs">
            <li>
              <small>{reads.likeliest}</small>
              <div className="bar" aria-hidden="true">
                <i style={{ flex: forecast.home }} />
                <i style={{ flex: forecast.draw }} />
                <i style={{ flex: forecast.away }} />
              </div>
              <div className="three">
                <div>
                  {forecast.home}&nbsp;%<span>{MATCH.home}</span>
                </div>
                <div>
                  {forecast.draw}&nbsp;%<span>{reads.draw}</span>
                </div>
                <div>
                  {forecast.away}&nbsp;%<span>{MATCH.away}</span>
                </div>
              </div>
            </li>
            <li>
              <small>{reads.why}</small>
              <p>{reads.whyBody}</p>
            </li>
            <li>
              <small>{reads.often}</small>
              <p>{reads.oftenBody}</p>
            </li>
          </ul>
        </div>
        <p className="note">{reads.note}</p>
      </div>
    </section>
  );
}

function Works({ w }: { w: Words }) {
  return (
    <section className="part works" id="works">
      <div className="box">
        <Head over={w.works.overline} title={w.works.title} />
        <div className="pitch">
          <ol className="steps">
            {w.works.steps.map((step, i) => (
              <li key={step.title} className="step" data-step={i}>
                <div>
                  <p className="when">{step.when}</p>
                  <h3>{step.title}</h3>
                  <p>{step.body}</p>
                </div>
                <Phone>
                  <Picture name={STEPS[i]!} alt={step.image} height={SCREEN} />
                </Phone>
              </li>
            ))}
          </ol>
          {/* at a desk one phone stays while the steps go by; each step says in words what it shows */}
          <div className="stays" aria-hidden="true">
            <Phone>
              {STEPS.map((name, i) => (
                <Picture
                  key={name}
                  name={name}
                  alt=""
                  height={SCREEN}
                  {...(i === 0 ? { className: "on" } : {})}
                />
              ))}
            </Phone>
          </div>
        </div>
      </div>
    </section>
  );
}

function Lights({ w, locale }: { w: Words; locale: Locale }) {
  const { lights } = w;
  const first = FIRST_SAID;
  const count = (n: number) => thousands(n, locale);
  return (
    <section className="part lights" id="right">
      <div className="box">
        <Head over={lights.overline} title={lights.title} body={lights.body} />
        <fieldset className="choose">
          <legend className="sr">{lights.legend}</legend>
          {SAID.map((r) => (
            <label key={r.low}>
              <input
                type="radio"
                name="said"
                value={r.said}
                defaultChecked={r === first}
                data-happened={r.happened}
                data-times={count(r.times)}
                data-between={lights.between(r.low, r.low + 10)}
                data-lit={lights.lit(r.happened)}
              />
              <span>{r.said}&nbsp;%</span>
            </label>
          ))}
        </fieldset>
        <div className="stand" role="img" aria-label={lights.lit(first.happened)}>
          {LIGHTS.map((n, i) => (
            <i
              key={n}
              data-n={n}
              className={n < first.happened ? "on" : undefined}
              style={{ "--n": n % 60, "--y": dip(i) } as CSSProperties}
            />
          ))}
        </div>
        <p className="told" aria-live="polite">
          {lights.said[0]}
          <span data-put="said">{first.said}</span>
          {lights.said[1]}
          <em data-put="happened">{first.happened}</em>
          <em>{lights.said[2]}</em>
        </p>
        <p>
          {lights.small[0]}
          <span data-put="other">{100 - first.happened}</span>
          {lights.small[1]}
          <span data-put="said">{first.said}</span>
          {lights.small[2]}
          <span data-put="times">{count(first.times)}</span>
          {lights.small[3]}
          <span data-put="between">{lights.between(first.low, first.low + 10)}</span>
          {lights.small[4]}
        </p>
      </div>
    </section>
  );
}

function Brings({ w, locale }: { w: Words; locale: Locale }) {
  const b = w.brings;
  const odds = (n: number) => n.toFixed(2).replace(".", locale === "es" ? "," : ".");
  const notice = (told: Told, when: string) => (
    <div className="notice">
      <img src="/brand/predigol-mark-64.avif" width={40} height={40} alt="" loading="lazy" />
      <div>
        <b>{told.title}</b>
        <span>{told.body}</span>
      </div>
      <time>{when}</time>
    </div>
  );
  return (
    <section className="part" id="brings">
      <div className="box">
        <Head over={b.overline} title={b.title} />
        <div className="pieces">
          <article className="piece green mid rise">
            <h3>{b.pool.title}</h3>
            <p>{b.pool.body}</p>
            <figure>
              <Picture name="polla" alt={b.pool.image} height={1300} />
            </figure>
          </article>
          <article className="piece wide side rise">
            <div>
              <h3>{b.serves.title}</h3>
              <p>{b.serves.body}</p>
            </div>
            <figure>
              <Picture name="sirve" alt={b.serves.image} height={1190} />
            </figure>
          </article>
          <article className="piece gold rise">
            <h3>{b.odds.title}</h3>
            <p>{b.odds.body}</p>
            <ul className="prices">
              {(["home", "draw", "away"] as const).map((side) => (
                <li key={side}>
                  <span>
                    <b>{b.odds[side]}</b>
                    <small>{b.odds.best}</small>
                  </span>
                  <strong>{odds(MATCH.best[side])}</strong>
                </li>
              ))}
            </ul>
            <p className="note">{b.odds.note}</p>
          </article>
          <article className="piece rise">
            <h3>{b.challenge.title}</h3>
            <p>{b.challenge.body}</p>
            <figure>
              <Picture name="reto" alt={b.challenge.image} height={1260} />
            </figure>
          </article>
          <article className="piece green rise">
            <h3>{b.notices.title}</h3>
            <p>{b.notices.body}</p>
            <div className="notices">
              {notice(b.notices.goal, b.notices.now)}
              {notice(b.notices.lineups, b.notices.at)}
            </div>
          </article>
        </div>
      </div>
    </section>
  );
}

/** How far each word leans when it falls: drawing, so that the three do not go down alike. */
const LEAN = ["-7deg", "9deg", "-5deg"] as const;

function OnlyFootball({ w }: { w: Words }) {
  let fell = 0;
  return (
    <section className="part only" id="only">
      <div className="box only-box">
        <div className="rise">
          <h2>
            {w.football.title[0]}
            <br />
            {w.football.title[1]}
          </h2>
          <p className="lead">{w.football.body}</p>
          <label className="switch">
            <input type="checkbox" role="switch" id="only-football" />
            <i />
            {w.football.toggle}
          </label>
        </div>
        <ul className="chips">
          {w.football.pieces.map((piece) =>
            typeof piece === "string" ? (
              <li key={piece}>{piece}</li>
            ) : (
              <li
                key={piece.price}
                className="price"
                style={{ "--r": LEAN[fell++ % LEAN.length] } as CSSProperties}
              >
                {piece.price}
              </li>
            ),
          )}
        </ul>
      </div>
    </section>
  );
}

function Price({ w }: { w: Words }) {
  const p = w.price;
  return (
    <section className="part next" id="price">
      <div className="box">
        <Head over={p.overline} title={p.title} gold />
        <div className="ticket rise">
          <div className="main">
            <p className="over">{p.entry}</p>
            <p className="big">{p.free}</p>
            <p className="then">{p.then}</p>
            <ul>
              {p.includes.map((x) => (
                <li key={x}>
                  <Icon name="tick" />
                  {x}
                </li>
              ))}
            </ul>
          </div>
          <div className="stub">
            <dl>
              {p.stub.map(([k, v]) => (
                <div key={k}>
                  <dt>{k}</dt>
                  <dd>{v}</dd>
                </div>
              ))}
            </dl>
            <div className="code" aria-hidden="true" />
            <a className="button" href="/register">
              {w.start}
            </a>
          </div>
        </div>
      </div>
    </section>
  );
}

export function LandingPage({ locale }: { locale: Locale }) {
  const w = WORDS[locale];
  const lamps = Array.from({ length: 15 }, (_, i) => <i key={i} />);
  return (
    <>
      <a className="skip" href="#content">
        {w.skip}
      </a>
      <header className="top">
        <div className="box">
          <a className="brand" href="#content" aria-label={w.home}>
            <img src="/brand/predigol-mark-128.avif" width={42} height={42} alt="" />
            <img src="/brand/predigol-word.svg" width={84} height={19} alt="" />
          </a>
          <nav className="topics" aria-label={w.menu.label}>
            <a href="#works">{w.menu.how}</a>
            <a href="#right">{w.menu.right}</a>
            <a href="#brings">{w.menu.brings}</a>
            <a href="#price">{w.menu.price}</a>
            <a href="#questions">{w.menu.questions}</a>
          </nav>
          <a
            className="tongue"
            href={w.other.href}
            hrefLang={locale === "es" ? "en" : "es"}
            lang={locale === "es" ? "en" : "es"}
          >
            {w.other.short}
            <span className="sr"> {w.other.label}</span>
          </a>
          <a className="button no enter" href="/login">
            {w.signIn}
          </a>
        </div>
      </header>
      <main id="content">
        <section className="night">
          <div className="stadium" aria-hidden="true">
            <img
              src={`${PICTURES}/estadio.svg`}
              width={2560}
              height={900}
              alt=""
              fetchPriority="high"
            />
            <div className="beam one" />
            <div className="beam two" />
            <div className="tower one">{lamps}</div>
            <div className="tower two">{lamps}</div>
          </div>
          <div className="box cover">
            <div className="copy">
              <p className="over">{w.hero.overline}</p>
              <h1>
                {w.hero.before}
                <span className="line">
                  {w.hero.under}
                  <svg viewBox="0 0 300 20" preserveAspectRatio="none" aria-hidden="true">
                    <path d="M4 13C70 5 190 4 296 9" />
                  </svg>
                </span>
                {w.hero.after}
              </h1>
              <p className="lead">{w.hero.body}</p>
              <Actions
                w={w}
                second={
                  <a className="button no" href="#works">
                    {w.seeHow} <Icon name="down" />
                  </a>
                }
              />
            </div>
            <div className="stands-up">
              <div className="frame">
                <Phone>
                  <Picture name="mirada" alt={w.hero.phone} height={SCREEN} first />
                </Phone>
              </div>
              <span className="shade" />
            </div>
          </div>
          <div className="board">
            <ul>
              {w.board.map(([figure, what]) => (
                <li key={figure}>
                  <b>{figure}</b>
                  <span>{what}</span>
                </li>
              ))}
            </ul>
          </div>
        </section>

        <Reads w={w} />
        <Works w={w} />
        <Lights w={w} locale={locale} />
        <Brings w={w} locale={locale} />
        <OnlyFootball w={w} />

        <section className="part">
          <div className="box">
            <Head over={w.not.overline} title={w.not.title} />
            <ul className="nots">
              {w.not.items.map((item) => (
                <li key={item.title} className="rise">
                  <h3>{item.title}</h3>
                  <p>{item.body}</p>
                </li>
              ))}
            </ul>
          </div>
        </section>

        <Price w={w} />

        <section className="part next" id="questions">
          <div className="box">
            <Head title={w.questions.title} />
            <div className="questions">
              {w.questions.items.map((q) => (
                <details key={q.title}>
                  <summary>{q.title}</summary>
                  <p>{q.body}</p>
                </details>
              ))}
            </div>
          </div>
        </section>

        <section className="part end">
          <span className="circle" aria-hidden="true" />
          <div className="box">
            <img
              src="/brand/predigol-logo-384.avif"
              width={152}
              height={152}
              alt=""
              loading="lazy"
            />
            <h2>{w.end.title}</h2>
            <p className="lead">{w.end.body}</p>
            <Actions
              w={w}
              second={
                <a className="button no" href="/login">
                  {w.haveAccount}
                </a>
              }
            />
          </div>
        </section>
      </main>
      <footer className="foot">
        <div className="box">
          <p>
            {w.foot.notice} {w.foot.help}
          </p>
          <nav aria-label={w.foot.label}>
            <a href={legalPath("terms")}>{w.foot.terms}</a>
            <a href={legalPath("privacy")}>{w.foot.privacy}</a>
            <a href={legalPath("responsible_gaming")}>{w.foot.responsible}</a>
            <a href="/login">{w.signIn}</a>
          </nav>
        </div>
      </footer>
    </>
  );
}
