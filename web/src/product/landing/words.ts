/**
 * What the public page says, in both languages (UX-624). Apart from the product's catalogues: only the server writes this page, and no
 * reader of the product downloads its words. A new sentence goes in both; the figures live in figures.ts, so that both say the same ones.
 */
import type { Locale } from "@/lib/i18n/catalogs";

export interface Told {
  title: string;
  body: string;
}

export interface Words {
  meta: { title: string; description: string; image: string };
  skip: string;
  home: string;
  menu: {
    label: string;
    how: string;
    right: string;
    brings: string;
    price: string;
    questions: string;
  };
  other: { label: string; short: string; href: string };
  signIn: string;
  start: string;
  haveAccount: string;
  seeHow: string;
  ticks: readonly [string, string, string];
  hero: {
    overline: string;
    before: string;
    under: string;
    after: string;
    body: string;
    phone: string;
  };
  /** The board along the pitch: a figure and what it is. */
  board: ReadonlyArray<readonly [string, string]>;
  reads: {
    overline: string;
    title: string;
    body: string;
    /** What it reads of a match, with what it read of one. */
    inputs: Readonly<Record<InputKey, readonly [string, string]>>;
    likeliest: string;
    draw: string;
    why: string;
    whyBody: string;
    often: string;
    oftenBody: string;
    note: string;
  };
  works: {
    overline: string;
    title: string;
    steps: ReadonlyArray<Told & { when: string; image: string }>;
  };
  lights: {
    overline: string;
    title: string;
    body: string;
    legend: string;
    lit: (n: number) => string;
    said: readonly [string, string, string];
    small: readonly [string, string, string, string, string];
    between: (low: number, high: number) => string;
  };
  brings: {
    overline: string;
    title: string;
    pool: Told & { image: string };
    serves: Told & { image: string };
    odds: Told & { best: string; home: string; draw: string; away: string; note: string };
    challenge: Told & { image: string };
    notices: Told & { goal: Told; lineups: Told; now: string; at: string };
  };
  football: {
    title: readonly [string, string];
    body: string;
    toggle: string;
    /** What there is; the ones marked go with «Solo fútbol». */
    pieces: ReadonlyArray<string | { price: string }>;
  };
  not: { overline: string; title: string; items: readonly Told[] };
  price: {
    overline: string;
    title: string;
    entry: string;
    free: string;
    then: string;
    includes: readonly string[];
    stub: ReadonlyArray<readonly [string, string]>;
  };
  questions: { title: string; items: readonly Told[] };
  end: { title: string; body: string };
  foot: {
    notice: string;
    help: string;
    label: string;
    terms: string;
    privacy: string;
    responsible: string;
  };
}

export const INPUTS = [
  "table",
  "form",
  "chances",
  "missing",
  "rest",
  "lineups",
  "news",
  "houses",
] as const;
export type InputKey = (typeof INPUTS)[number];

const es: Words = {
  meta: {
    title: "PrediGol: entiende el partido antes de que empiece",
    description:
      "PrediGol analiza cada partido de fútbol: qué es lo más probable, por qué y cuántas veces acierta. 15 días gratis, sin tarjeta. Solo mayores de 18.",
    image:
      "Un estadio de noche y el análisis de un partido en el teléfono: entiende el partido antes de que empiece.",
  },
  skip: "Saltar al contenido",
  home: "PrediGol, al principio de esta página",
  menu: {
    label: "En esta página",
    how: "Cómo trabaja",
    right: "¿Acierta?",
    brings: "Qué trae",
    price: "Precio",
    questions: "Preguntas",
  },
  other: { label: "English", short: "EN", href: "/?lang=en" },
  signIn: "Entrar",
  start: "Empezar gratis",
  haveAccount: "Ya tengo cuenta",
  seeHow: "Ver cómo trabaja",
  ticks: ["15 días gratis", "Sin tarjeta", "Solo mayores de 18"],
  hero: {
    overline: "Análisis de fútbol, todos los días",
    before: "Entiende el partido ",
    under: "antes",
    after: " de que empiece",
    body: "PrediGol estudia cada partido y te dice qué es lo más probable, por qué, y cuántas veces acierta cuando dice algo así.",
    phone:
      "El análisis de Aston Villa – Leeds en PrediGol: quién gana, cómo van en la tabla, sus últimos seis partidos y las ocasiones que crean.",
  },
  board: [
    ["5.728", "partidos medidos en los últimos 90 días"],
    ["10 casas", "comparadas en un mismo partido"],
    ["20 segundos", "entre una lectura del partido en vivo y la siguiente"],
    ["0 promesas", "de ganancias: aquí no se venden"],
  ],
  reads: {
    overline: "Qué es PrediGol",
    title: "No adivina. Lee.",
    body: "De cada partido lee todo esto, y te lo deja en una mirada, como te lo contaría alguien que sabe de fútbol.",
    inputs: {
      table: ["La tabla", "7.º contra 5.º"],
      form: ["Los últimos 6", "12 puntos y 13 puntos"],
      chances: ["Las ocasiones", "1,81 y 1,75 por partido"],
      missing: ["Quién falta", "4 bajas y 3 bajas"],
      rest: ["El descanso", "5 días y 7 días"],
      lineups: ["La alineación", "una hora antes"],
      news: ["Las noticias", "11 leídas"],
      houses: ["Las casas", "10 comparadas"],
    },
    likeliest: "Qué es lo más probable",
    draw: "Empate",
    why: "Por qué",
    whyBody:
      "Aston Villa lleva seis partidos sin perder. Leeds crea casi lo mismo y concede menos.",
    often: "Cuántas veces se cumple",
    oftenBody: "De cada 100 pronósticos como este se cumplen 45.",
    note: "Los datos son los de un partido de verdad: Aston Villa – Leeds, 26 de diciembre de 2026.",
  },
  works: {
    overline: "Cómo trabaja",
    title: "Así acompaña cada partido",
    steps: [
      {
        when: "Tres días antes",
        title: "Sale el pronóstico.",
        body: "Tres porcentajes: gana uno, empatan o gana el otro. Y al lado, cuántas veces de cada 100 se cumple un pronóstico como ese.",
        image:
          "El partido del día en PrediGol: Al-Ittihad gana, 64 %; empate, 20 %; Al Taawon, 16 %. De cada 100 pronósticos como este se cumplen 63.",
      },
      {
        when: "Cada día",
        title: "Lee lo que va pasando.",
        body: "Quién se lesionó, quién vuelve, qué dice la prensa y cuánto descansó cada equipo. Si algo cambia, el análisis también.",
        image:
          "Cómo llegan Aston Villa y Leeds: 4 bajas y 3 bajas con 3 dudas, 5 y 7 días de descanso, y el análisis, revisado hoy a las 7:44 pm.",
      },
      {
        when: "24 horas antes",
        title: "Decide si hay un pick.",
        body: "Un pick es lo que recomendamos: algo cuya cuota paga más de lo que vale. Si nada cumple lo que pedimos, ese día no hay, y te decimos por qué.",
        image:
          "Picks un día en que no hubo ninguno: «Hoy no hay picks» y, debajo, lo más probable de cada partido.",
      },
      {
        when: "En juego",
        title: "Te lo cuenta en directo.",
        body: "El marcador, los goles, las tarjetas y las estadísticas, al día cada 20 segundos.",
        image: "Arsenal 3, Manchester United 2, en el minuto 67, con sus estadísticas.",
      },
      {
        when: "Al final",
        title: "Se pone nota.",
        body: "Compara lo que dijo con lo que pasó, partido por partido. Y te lo enseña, también cuando falló.",
        image:
          "Cinco partidos del 30 de diciembre con lo que dijimos y lo que pasó: tres aciertos y dos fallos.",
      },
    ],
  },
  lights: {
    overline: "¿Acierta?",
    title: "No nos creas. Cuenta las luces.",
    body: "Elige un porcentaje. Cada luz es una de cada 100 veces que dijimos eso; las encendidas son las que pasaron.",
    legend: "Cuando dijimos",
    lit: (n) => `${n} luces encendidas de 100`,
    said: ["Dijimos ", "\u00a0%. Pasó ", " de cada 100 veces."],
    small: [
      "Las otras ",
      ", no pasó: eso es lo que significa un ",
      "\u00a0%. Son las ",
      " veces que dijimos entre ",
      "\u00a0%, en los 90 días que terminan el 31 de diciembre de 2026.",
    ],
    between: (low, high) => `${low} y ${high}`,
  },
  brings: {
    overline: "Qué trae",
    title: "Todo el partido, en un solo sitio",
    pool: {
      title: "La polla con tus amigos",
      body: "Armen el grupo, pongan sus marcadores y miren la tabla. PrediGol también juega, y a veces pierde.",
      image: "La tabla de una polla: Laura, 34 puntos; tú, 31; PrediGol, 29.",
    },
    serves: {
      title: "Qué le sirve a tu equipo",
      body: "En qué puesto queda si gana, si empata o si pierde, y qué le conviene en los demás partidos. Para no andar con la calculadora en la última fecha.",
      image:
        "Crystal Palace: si gana queda 17.º; si empata, de 17.º a 20.º; si pierde, 19.º o 20.º.",
    },
    odds: {
      title: "La cuota que más paga",
      body: "Comparamos las casas en cada partido. Tú decides dónde.",
      best: "La mejor de 10 casas",
      home: "Gana Aston Villa",
      draw: "Empate",
      away: "Gana Leeds",
      note: "Leídas el 25 de diciembre de 2026.",
    },
    challenge: {
      title: "Un reto cada día",
      body: "Un jugador escondido, el mismo para todos. Cinco intentos.",
      image: "El reto del día: ¿quién es? Delantero, 27 años, Colombia.",
    },
    notices: {
      title: "Te avisa a ti",
      body: "La alineación, los goles y el final de tus equipos, en el teléfono.",
      goal: { title: "¡Gol de Atlético Nacional! 1–0", body: "Minuto 63." },
      lineups: {
        title: "Ya hay alineaciones: Junior – Santa Fe",
        body: "Empieza a las 6:10\u00a0p.\u00a0m.",
      },
      now: "ahora",
      at: "5:12\u00a0p.\u00a0m.",
    },
  },
  football: {
    title: ["¿No apuestas?", "También es para ti."],
    body: "Con «Solo fútbol» desaparecen las cuotas, los picks y los parlays. Queda el partido.",
    toggle: "Solo fútbol",
    pieces: [
      "Partidos",
      "Análisis",
      { price: "Cuotas" },
      "En vivo",
      "Noticias",
      { price: "Picks" },
      "Tablas",
      "Estadísticas",
      "Jugadores",
      { price: "Parlays" },
      "Rachas",
      "Dónde verlo",
      "La polla",
    ],
  },
  not: {
    overline: "Lo que no somos",
    title: "Mejor decirlo de una",
    items: [
      {
        title: "No somos una casa de apuestas.",
        body: "Aquí no se apuesta ni se guarda la plata de nadie. Pagas por el análisis.",
      },
      {
        title: "No prometemos ganancias.",
        body: "Nadie puede. Quien te las prometa te está vendiendo humo.",
      },
      {
        title: "No rellenamos.",
        body: "Si hoy nada cumple lo que pedimos, hoy no hay picks. Y te decimos por qué.",
      },
    ],
  },
  price: {
    overline: "Precio",
    title: "Una sola boleta, con todo incluido",
    entry: "Entrada general",
    free: "15 días gratis",
    then: "Después, $150.000 al mes. Sin tarjeta y sin cobros automáticos: el mes que no renuevas, no pagas.",
    includes: [
      "Cada partido por dentro",
      "Los picks, los días que hay",
      "La mejor cuota de cada partido",
      "Las noticias de tus equipos",
      "La polla y el reto del día",
      "Avisos en el teléfono y ayuda en Telegram",
    ],
    stub: [
      ["Tribuna", "La que quieras"],
      ["Puesto", "Tu celular"],
      ["Edad", "18 o más"],
    ],
  },
  questions: {
    title: "Preguntas",
    items: [
      {
        title: "¿PrediGol es una casa de apuestas?",
        body: "No. PrediGol analiza partidos: no recibe apuestas, no paga premios y no guarda dinero de apuestas.",
      },
      {
        title: "¿Me asegura que voy a ganar?",
        body: "No, y nadie puede. Un 70\u00a0% falla tres de cada diez veces. Por eso te enseñamos cuántas veces se cumple lo que decimos, también cuando no nos favorece.",
      },
      {
        title: "¿Qué es un pick?",
        body: "Una opción de un partido, por ejemplo «más de 2,5 goles», cuya cuota paga más de lo que vale según nuestro pronóstico y que cumple todo lo que pedimos. Cada pick dice por qué. Puede perder: cuenta el resultado de muchos, no el de uno.",
      },
      {
        title: "¿Por qué hay días sin picks?",
        body: "Porque ninguna opción cumplió todo lo que pedimos. Nunca llenamos el día por llenarlo. Lo más probable de cada partido sí está todos los días.",
      },
      {
        title: "¿Qué ligas hay?",
        body: "Las grandes ligas, la Liga BetPlay y muchas más, también femeninas y de selecciones. Solo fútbol.",
      },
      {
        title: "¿Tengo que instalar algo?",
        body: "No. Se abre en el navegador del teléfono o del computador. Si quieres, la agregas a tu pantalla de inicio y se abre como cualquier app.",
      },
      {
        title: "¿Cómo se paga?",
        body: "Con Nequi o con una llave Bre-B desde la app de tu banco. No hay cobros automáticos: el mes que no renuevas, no pagas nada.",
      },
    ],
  },
  end: { title: "El próximo partido ya tiene pronóstico", body: "Míralo antes del pitazo." },
  foot: {
    notice:
      "PrediGol es una plataforma de análisis: no garantiza resultados ni beneficios, no es una casa de apuestas ni recibe dinero de apuestas. Solo +18. Juega con responsabilidad.",
    help: "Si el juego te hace daño, la Línea 106 es gratis y atiende las 24 horas en toda Colombia.",
    label: "Textos legales",
    terms: "Términos",
    privacy: "Privacidad",
    responsible: "Juego responsable",
  },
};

const en: Words = {
  meta: {
    title: "PrediGol: understand the match before it starts",
    description:
      "PrediGol analyses every football match: what is likeliest, why, and how often it comes true. 15 days free, no card. Over 18 only.",
    image:
      "A stadium at night and the analysis of a match on a phone: understand the match before it starts.",
  },
  skip: "Skip to the content",
  home: "PrediGol, the top of this page",
  menu: {
    label: "On this page",
    how: "How it works",
    right: "Is it right?",
    brings: "What's inside",
    price: "Price",
    questions: "Questions",
  },
  other: { label: "Español", short: "ES", href: "/?lang=es" },
  signIn: "Sign in",
  start: "Start for free",
  haveAccount: "I have an account",
  seeHow: "See how it works",
  ticks: ["15 days free", "No card", "Over 18 only"],
  hero: {
    overline: "Football analysis, every day",
    before: "Understand the match ",
    under: "before",
    after: " it starts",
    body: "PrediGol studies every match and tells you what is likeliest, why, and how often it comes true when it says something like that.",
    phone:
      "The analysis of Aston Villa – Leeds in PrediGol: who wins, where they are in the table, their last six matches and the chances they create.",
  },
  board: [
    ["5,728", "matches measured in the last 90 days"],
    ["10 bookies", "compared on a single match"],
    ["20 seconds", "between one reading of a live match and the next"],
    ["0 promises", "of winnings: we do not sell them"],
  ],
  reads: {
    overline: "What PrediGol is",
    title: "It doesn't guess. It reads.",
    body: "It reads all this about every match and leaves it to you at a glance, the way somebody who knows football would tell it.",
    inputs: {
      table: ["The table", "7th against 5th"],
      form: ["The last 6", "12 points and 13 points"],
      chances: ["The chances", "1.81 and 1.75 a match"],
      missing: ["Who is missing", "4 out and 3 out"],
      rest: ["The rest", "5 days and 7 days"],
      lineups: ["The line-ups", "an hour before"],
      news: ["The news", "11 read"],
      houses: ["The bookmakers", "10 compared"],
    },
    likeliest: "What is likeliest",
    draw: "Draw",
    why: "Why",
    whyBody: "Aston Villa are six matches unbeaten. Leeds create almost as much and concede less.",
    often: "How often it comes true",
    oftenBody: "Of every 100 forecasts like this one, 45 come true.",
    note: "The figures are from a real match: Aston Villa – Leeds, 26 December 2026.",
  },
  works: {
    overline: "How it works",
    title: "With every match, from start to finish",
    steps: [
      {
        when: "Three days before",
        title: "The forecast comes out.",
        body: "Three percentages: one wins, they draw or the other wins. And beside them, how many times in 100 a forecast like that comes true.",
        image:
          "The match of the day in PrediGol: Al-Ittihad win, 64%; draw, 20%; Al Taawon, 16%. Of every 100 forecasts like this one, 63 come true.",
      },
      {
        when: "Every day",
        title: "It reads what goes on.",
        body: "Who got injured, who is back, what the press says and how long each team has rested. If something changes, so does the analysis.",
        image:
          "How Aston Villa and Leeds arrive: 4 out, and 3 out with 3 doubts; 5 and 7 days of rest; and the analysis, checked today at 7:44 pm.",
      },
      {
        when: "24 hours before",
        title: "It decides if there is a pick.",
        body: "A pick is what we recommend: something whose odds pay more than it is worth. If nothing meets what we ask for, there is none that day, and we tell you why.",
        image:
          "Picks on a day that had none: “No picks today” and, under it, the likeliest result of each match.",
      },
      {
        when: "During the match",
        title: "It tells you live.",
        body: "The score, the goals, the cards and the stats, brought up to date every 20 seconds.",
        image: "Arsenal 3, Manchester United 2, in the 67th minute, with the stats of the match.",
      },
      {
        when: "At the end",
        title: "It marks its own work.",
        body: "It compares what it said with what happened, match by match. And it shows you, also when it was wrong.",
        image:
          "Five matches of 30 December with what we said and what happened: three right and two wrong.",
      },
    ],
  },
  lights: {
    overline: "Is it right?",
    title: "Don't believe us. Count the lights.",
    body: "Choose a percentage. Each light is one of every 100 times we said that; the lit ones are the times it happened.",
    legend: "When we said",
    lit: (n) => `${n} lights lit out of 100`,
    said: ["We said ", "%. It happened ", " times in 100."],
    small: [
      "The other ",
      ", it did not: that is what ",
      "% means. They are the ",
      " times we said between ",
      "%, in the 90 days to 31 December 2026.",
    ],
    between: (low, high) => `${low} and ${high}`,
  },
  brings: {
    overline: "What's inside",
    title: "The whole match, in one place",
    pool: {
      title: "A score pool with your friends",
      body: "Set up the group, put in your scores and watch the table. PrediGol plays too, and sometimes it loses.",
      image: "The table of a pool: Laura, 34 points; you, 31; PrediGol, 29.",
    },
    serves: {
      title: "What helps your team",
      body: "Where it ends up if it wins, draws or loses, and what suits it in the other matches. No more sums on the last day.",
      image:
        "Crystal Palace: 17th if they win; 17th to 20th if they draw; 19th or 20th if they lose.",
    },
    odds: {
      title: "The odds that pay most",
      body: "We compare the bookmakers on every match. You decide where.",
      best: "The best of 10 bookmakers",
      home: "Aston Villa win",
      draw: "Draw",
      away: "Leeds win",
      note: "Read on 25 December 2026.",
    },
    challenge: {
      title: "A challenge every day",
      body: "One hidden player, the same for everybody. Five tries.",
      image: "The daily challenge: who is he? Forward, 27, Colombia.",
    },
    notices: {
      title: "It tells you",
      body: "The line-ups, the goals and the final score of your teams, on your phone.",
      goal: { title: "Goal for Atlético Nacional! 1–0", body: "Minute 63." },
      lineups: { title: "Line-ups are in: Junior – Santa Fe", body: "Kick-off at 6:10\u00a0pm." },
      now: "now",
      at: "5:12\u00a0pm",
    },
  },
  football: {
    title: ["You don't bet?", "It's for you too."],
    body: "With “Football only” the odds, the picks and the parlays disappear. The match stays.",
    toggle: "Football only",
    pieces: [
      "Matches",
      "Analysis",
      { price: "Odds" },
      "Live",
      "News",
      { price: "Picks" },
      "Tables",
      "Stats",
      "Players",
      { price: "Parlays" },
      "Streaks",
      "Where to watch",
      "Score pool",
    ],
  },
  not: {
    overline: "What we are not",
    title: "Better said straight away",
    items: [
      {
        title: "We are not a bookmaker.",
        body: "Nobody bets here and we hold nobody's money. You pay for the analysis.",
      },
      {
        title: "We don't promise winnings.",
        body: "Nobody can. Whoever promises them is selling you smoke.",
      },
      {
        title: "We don't fill the day.",
        body: "If nothing meets what we ask for today, there are no picks today. And we tell you why.",
      },
    ],
  },
  price: {
    overline: "Price",
    title: "One ticket, everything included",
    entry: "General admission",
    free: "15 days free",
    then: "Then 150,000 Colombian pesos a month. No card and no automatic charges: the month you do not renew, you do not pay.",
    includes: [
      "Every match from the inside",
      "The picks, on the days there are any",
      "The best odds of every match",
      "The news of your teams",
      "The score pool and the daily challenge",
      "Notices on your phone and help on Telegram",
    ],
    stub: [
      ["Stand", "Any you like"],
      ["Seat", "Your phone"],
      ["Age", "18 or over"],
    ],
  },
  questions: {
    title: "Questions",
    items: [
      {
        title: "Is PrediGol a bookmaker?",
        body: "No. PrediGol analyses matches: it takes no bets, pays no prizes and holds no money for bets.",
      },
      {
        title: "Does it guarantee that I will win?",
        body: "No, and nobody can. 70% fails three times out of ten. That is why we show you how often what we say comes true, also when it does not favour us.",
      },
      {
        title: "What is a pick?",
        body: "An option in a match, for example “over 2.5 goals”, whose odds pay more than it is worth according to our forecast and that meets everything we ask for. Every pick says why. It can lose: what counts is how many of them do, not one.",
      },
      {
        title: "Why are there days without picks?",
        body: "Because no option met everything we ask for. We never fill the day for the sake of it. The likeliest result of each match is there every day.",
      },
      {
        title: "Which leagues are there?",
        body: "The big leagues, the Liga BetPlay and many more, women's and national teams' too. Only football.",
      },
      {
        title: "Do I have to install anything?",
        body: "No. It opens in the browser of your phone or your computer. If you like, add it to your home screen and it opens like any app.",
      },
      {
        title: "How do I pay?",
        body: "With Nequi or with a Bre-B key from your bank's app. There are no automatic charges: the month you do not renew, you pay nothing.",
      },
    ],
  },
  end: { title: "The next match already has a forecast", body: "See it before the whistle." },
  foot: {
    notice:
      "PrediGol is an analysis platform: it guarantees no results or profits, it is not a bookmaker and it takes no money for bets. 18+ only. Please gamble responsibly.",
    help: "If gambling is hurting you, line 106 is free and open 24 hours all over Colombia.",
    label: "Legal texts",
    terms: "Terms",
    privacy: "Privacy",
    responsible: "Responsible gambling",
  },
};

export const WORDS: Readonly<Record<Locale, Words>> = { es, en };
