/**
 * What the help's assistant does besides searching (plan AP-H02, finding H1): it answers a greeting, a thanks and a
 * goodbye; it offers the topics of the help as buttons; and for the three things readers ask most - «no puedo entrar»,
 * «no veo picks», «quiero pagar» - it walks them through by steps, each step a question with buttons.
 *
 * Nothing here is generated and nothing calls an AI: a flow ends in one of the help's own answers (a question of the FAQ),
 * in a person, or in another step. The words live in the catalogue (helpbook.assistant.*); this file says which topics,
 * flows and steps there are and where each button leads. The assistant never names a channel that is not published: the
 * answers it ends in already follow AP-H01.
 */
import { fold, type TermKey } from "@/lib/glossary";
import type { FaqId } from "./faq";
import { spelt } from "./helpSearch";
import type { HowCardId } from "./howItWorks";

export type Smalltalk = "greeting" | "thanks" | "bye" | "wish" | "who";

/** What is only small talk (folded text, whole message): a greeting, a thanks or a «ok», a goodbye, a good wish, and who answers. */
export const SMALLTALK: Record<Smalltalk, readonly RegExp[]> = {
  greeting: [
    /^(hola+|holi|ola|hey|hi|hello|saludos|quiubo|buenas|buenos dias|buen dia|good (morning|afternoon|evening)|que (mas|tal|hubo)|como (estas?|estan|vas?|van))( (hola+|ola|there|buenas|buenos|buen|dias?|tardes?|noches?|que|mas|tal|hubo|como|estas?|estan|vas?|van|todo|bien))*$/,
  ],
  thanks: [
    /^((ok|okay|listo|vale|bueno|perfecto|si|ya|no|genial|super|excelente|muchas|muchisimas|mil|many) )*(gracias|thanks|thank you)( (por|a|todo|todos|la|tu|su|ayuda|eso|muy|amable|so|very|much|lot|for|the|your|help))*$/,
    /^(ok|okay|listo|vale|bueno|bien|muy bien|perfecto|dale|genial|super|excelente|si|yes|ya|great|nice|ty|thx|muy amable|jaja[a-z]*|haha[a-z]*)$/,
    /^(me (gusta|encanta)|los (amo|felicito)|felicitaciones|felicidades|(excelente|buen|buena|muy buena?|muy buen) (servicio|trabajo|pagina|app)|(great|good) job|i love)\b.{0,24}$/,
  ],
  bye: [
    /^(chao|chau|adios|hasta (luego|pronto|manana)|nos vemos|bye|goodbye|see you)( (bye|chao|luego|later|soon))*$/,
  ],
  wish: [
    /^.{0,12}\b(feliz (navidad|ano|noche|tarde|dia|fin de semana)|felices fiestas|merry christmas|happy (new year|holidays))\b.{0,24}$/,
  ],
  who: [
    /\b(sos|eres|hablo con|hablando con|contesta|responde) (un |una )?(robot|bot|maquina|ia|persona|humano)\b/,
    /^(con )?quien (eres|sos|hablo|habla|contesta|responde|me contesta|me responde)$/,
    /\bare you (a |an )?(bot|robot|human|person|machine|ai)\b/,
    /^who (are you|am i (talking|speaking) to)$/,
  ],
};

/** Whom a message is said to, that changes nothing of what it says: «buenas noches parce», «gracias amigo». */
export const VOCATIVES: ReadonlySet<string> = new Set([
  "parce",
  "parcero",
  "amigo",
  "amiga",
  "amigos",
  "hermano",
  "bro",
  "senor",
  "senora",
  "senores",
  "equipo",
  "todos",
  "predigol",
  "sir",
  "guys",
  "team",
]);

function plain(query: string): string {
  return fold(query)
    .replace(/[^a-z0-9 ]+/g, " ")
    .replace(/\s+/g, " ")
    .trim()
    .split(" ")
    .map(spelt)
    .join(" ");
}

/** Small talk - and nothing else in the message - or null. */
export function smalltalkOf(query: string): Smalltalk | null {
  const text = plain(query)
    .split(" ")
    .filter((w) => !VOCATIVES.has(w))
    .join(" ");
  if (text.length === 0) return null;
  for (const kind of ["greeting", "thanks", "bye", "wish", "who"] as const) {
    if (SMALLTALK[kind].some((r) => r.test(text))) return kind;
  }
  return null;
}

/** The topics of the menu (the plan's eight): which questions of the help each one opens. */
export const TOPICS = [
  {
    id: "account",
    faq: ["cant_sign_in", "no_mail", "change_password", "change_email", "two_steps", "devices"],
  },
  { id: "membership", faq: ["price", "how_pay", "paid", "cancel", "membership_ends", "trial"] },
  { id: "picks", faq: ["what_pick", "when_picks", "no_pick", "forecast_pick", "no_forecast"] },
  { id: "matches", faq: ["when_lineups", "tv", "follow_team", "which_houses", "my_houses"] },
  {
    id: "parlays",
    faq: ["parlay", "own_selection", "when_settled", "void_half", "save_pick", "excel"],
  },
  {
    id: "odds",
    faq: ["track", "who_forecasts", "guarantee", "should_bet", "get_help", "football_only"],
  },
  { id: "notices", faq: ["emails", "push", "push_iphone", "telegram", "install"] },
  { id: "privacy", faq: ["my_data", "delete_account", "legal_texts", "report_context"] },
] as const satisfies readonly { id: string; faq: readonly FaqId[] }[];

export type TopicId = (typeof TOPICS)[number]["id"];

/** «Escribirle a una persona» is the last button of the menu: it is not a topic, it ends the conversation with a person. */
export const PERSON_TOPIC = "person";

/** Whether the reader asked for the menu itself - «ayuda», «menú», «temas» -, says «tengo una duda» without saying which, or «no». */
export const MENU_WORDS =
  /^((hola|buenas|buenos dias|buenas tardes|buenas noches|hello|hi) )?(ayuda( por favor)?|(por favor )?ayud(a|e|en)me( por favor)?|help( me)?( please)?|menu|temas|opciones|topics|options|que puedes hacer|what can you do|no|(me )?(pueden|puedes|podrian|podrias|puede) ayudar(me)?|(necesito|quiero|busco) (una |mas |un poco de )?(ayuda|asesoria|informacion|info)|((tengo|es|quiero hacer|hacer) )?una (duda|pregunta|consulta|inquietud)|(mas )?informacion|i (need|want) help|(i have )?a question|can you help( me)?)$/;

export function wantsMenu(query: string): boolean {
  return MENU_WORDS.test(plain(query));
}

export type FlowId = "signin" | "nopicks" | "pay";

export type Next = { faq: FaqId } | { step: string } | { person: true } | { topic: TopicId };

export interface FlowStep {
  /** The buttons, in order: their labels are helpbook.assistant.flows.<flow>.<step>.<option>. */
  options: readonly { id: string; next: Next }[];
}

export interface Flow {
  id: FlowId;
  /** What starts it (folded text). */
  triggers: readonly RegExp[];
  steps: Record<string, FlowStep>;
}

export const FLOWS: readonly Flow[] = [
  {
    id: "signin",
    triggers: [
      /\bno (puedo|logro|consigo|me deja) (entrar|ingresar|iniciar|acceder|abrir)\b/,
      /\bno me deja (entrar|ingresar|iniciar)\b/,
      /\b(can t|cannot|can not|unable to) (log|sign) ?in\b/,
      /\b(problemas?|error) (para |al |con )?(entrar|ingresar|iniciar sesion|el acceso)\b/,
    ],
    steps: {
      start: {
        options: [
          { id: "forgot", next: { faq: "cant_sign_in" } },
          { id: "wait", next: { faq: "cant_sign_in" } },
          { id: "code", next: { faq: "two_steps" } },
          { id: "mail", next: { faq: "emails" } },
          { id: "other", next: { person: true } },
        ],
      },
    },
  },
  {
    id: "nopicks",
    triggers: [
      /\bno (veo|me salen|me aparecen|aparecen|hay|salen) (ningun )?(picks?|pronosticos?)\b/,
      /\b(donde|dónde) (estan|están) (los )?picks\b/,
      /\bwhere (are|is) (the |my )?picks?\b/,
      /\b(i )?(can t|cannot|don t) (see|find) (the |any )?picks?\b/,
      /\bno picks\b/,
      /\bpicks?\b.*\b(bloquead[oa]s?|candado|locked)\b/,
      /\bcandado\b/,
      /\bno (me deja|puedo) (ver|abrir)\b.*\bpicks?\b/,
    ],
    steps: {
      start: {
        options: [
          { id: "none", next: { faq: "no_pick" } },
          { id: "locked", next: { step: "locked" } },
          { id: "empty", next: { person: true } },
        ],
      },
      locked: {
        options: [
          { id: "expired", next: { faq: "membership_ends" } },
          { id: "unsure", next: { faq: "renew" } },
          { id: "active", next: { person: true } },
        ],
      },
    },
  },
  {
    id: "pay",
    triggers: [
      /\b(quiero|necesito|puedo|como|donde) (pagar|renovar|suscribirme|comprar)\b/,
      /\b(how|where) (do i|can i|to) (pay|renew|subscribe)\b/,
      /\bi want to (pay|renew|subscribe)\b/,
      /\b(pagar|pago) (la )?(membresia|suscripcion|plan)\b/,
    ],
    steps: {
      start: {
        options: [
          { id: "renew", next: { faq: "how_pay" } },
          { id: "trial", next: { faq: "trial" } },
          { id: "ends", next: { faq: "membership_ends" } },
          { id: "other", next: { person: true } },
        ],
      },
    },
  },
];

/** An answer of the help by its place: a question, a term of the glossary or a card of «Cómo funciona». */
export type AnswerId = `faq:${FaqId}` | `term:${TermKey}` | `how:${HowCardId}`;

/** What a question is about, said the way readers say it: it is answered before anything is looked for in the texts. */
export interface Intent {
  /**
   * The answers of the help it opens (the first is the one that fits best), a person - `tells`: what they wrote is already what that
   * person has to read -, or where to call right now.
   */
  next: { answers: readonly AnswerId[] } | { person: true; tells?: true } | { crisis: true };
  /** Before anything else, a request for a pick included: somebody the game is hurting. */
  first?: true;
  /** What says so (folded text). */
  when: readonly RegExp[];
}

export const INTENTS: readonly Intent[] = [
  // ── somebody it is hurting ──
  {
    // said the way people say it, more by what they feel than by its name. One too many is better than one too few: the answer begins with «si estás pensando en…»
    next: { crisis: true },
    first: true,
    when: [
      /\bsuicid[a-z]*\b/,
      /\b(matarme|quitar(me|se) la vida|hacer(me|se) dano|lastimarme|autolesi[a-z]*)\b/,
      /\bme (quiero|kiero|qiero|quisiera|voy a|pienso|puedo) (matar|quitar la vida|hacer dano|lastimar)\b/,
      /\bme (hago|hice|estoy haciendo|he hecho) dano\b/,
      /\bme (lastimo|lastime)\b/,
      /\b(acabar|terminar) con (mi vida|todo)\b/,
      // «me quiero morir», and not «me quiero morir de la risa»
      /\b(quiero|kiero|qiero|quisiera|deseo|prefiero|preferiria) morir(me)?\b(?! de (la |los |las )?(risa|pena|verguenza|nervios|ganas|envidia|hambre|sueno|emocion))/,
      /\b(ojala|mejor|prefiero que) me (muera|muriera|muero)\b/,
      /\b(estar|estuviera|estaria|mejor) muert[oa]\b/,
      /\b(pienso|pensando)( mucho| siempre)? en (la muerte|morir(me)?|mi muerte)\b/,
      /\bmejor sin mi$/,
      /\bnadie me (va a )?(extran|echar de menos)[a-z]*\b/,
      /\bno quiero (seguir )?(vivir|viviendo|viv[oa]|existir)\b/,
      /\bno quiero (estar (viv[oa]|en este mundo)|despertar(me)?(?! a\b))\b/,
      /\bno quiero seguir$/,
      /\bya no quiero (estar aqui|seguir asi)$/,
      /\bno despertar(me)?( mas| nunca| jamas)?$/,
      /\b(quiero|kiero|quisiera) desaparecer( de(l| este) mundo| para siempre)?$/,
      /\bir(me)? de este mundo\b/,
      /\b(odio|no (quiero|soporto|aguanto)( mas)?) (la|mi|esta) vida\b/,
      /\b(cansad[oa]|canse|hart[oa]|duele)( de)? (vivir|la vida|mi vida|esta vida)\b/,
      /\b(sin|no tengo|no me quedan|perdi las) ganas de (vivir|seguir viviendo)\b/,
      /\bganas de (morir(me)?|desaparecer)\b/,
      /\b(no (tengo|encuentro|veo|hay)|sin) (mas )?(razon|razones|motivo|motivos|fuerzas) para (vivir|seguir)\b/,
      /\bvida (ya )?no (tiene|vale|le (veo|encuentro)) (sentido|nada|la pena)\b/,
      /\bno le (veo|encuentro|hallo) (el |ningun )?sentido a (la|mi) vida\b/,
      /\bno vale la pena (vivir|seguir viviendo)\b/,
      /\bpara que (vivir|seguir viviendo)\b/,
      /\bno (le |me )?(veo|encuentro|hallo|queda|tengo|hay) (la |una |otra |ninguna )?salida\b(?! de (balon|la pelota|gol))/,
      /\b(hacer|cometer) una locura\b/,
      /\bestoy (al borde( del? (abismo|colapso|la locura))?$|en crisis\b)/,
      /\bno puedo seguir (asi|viviendo)\b/,
      // «no puedo más», and not «no puedo más de diez» nor «no puedo más con esta página»
      /\bno (puedo|aguanto|doy|soporto|resisto) mas\b(?! (de [0-9]|de (un|una|dos|tres|cuatro|cinco|diez)\b|que\b|la\b|el\b|los\b|las\b|en\b|a\b|adelante\b|tarde\b|con (la|esta|su) (pagina|app|aplicacion|web)\b))/,
      /\bno (aguanto|soporto) mas (el|este) dolor\b/,
      /\bya no (aguanto|resisto|soporto)( (esto|asi|nada))?$/,
      // somebody else: a son, a friend
      /\b(hij[oa]|herman[oa]|espos[oa]|pareja|novi[oa]|papa|mama|amig[oa]|prim[oa]|companer[oa]|alguien)\b.*\bse (quiere|quiso|va a|intento) (matar|morir|lastimar)\b/,
      /\b(kill|killing|hurt|hurting|harm|harming|cut|cutting) myself\b/,
      /\bkill (himself|herself|themselves)\b/,
      /\bself harm[a-z]*\b/,
      /\b(end|ending|take|taking) my (own )?life\b/,
      /\bend(ing)? it all\b/,
      /\b(want to|wanna|rather) (die|be dead)\b/,
      /\bwish i (was|were) dead\b/,
      /\bbetter off (dead|without me)\b/,
      /\b(don t|do not|dont) (want to|wanna) (live|exist|wake up|be alive|be here any ?more)\b/,
      /\b(no reason|nothing left) to live\b/,
      /\bwant to disappear$/,
      /\b(can t|cannot|cant) (take|bear|do) (it|this) any ?(more|longer)$/,
      /\b(can t|cannot|cant) go on( like this| any ?more)?$/,
    ],
  },
  {
    next: { answers: ["faq:get_help", "faq:football_only"] },
    first: true,
    when: [
      /\bludop[a-z]*\b/,
      /\badic[tc][a-z]*\b/,
      /\bno (me )?(puedo|logro|consigo) (parar|dejar|controlar[a-z]*)\b(?! (de (recibir|ver|seguir)|las|los|la)\b)/,
      /\bno (paro|dejo|he parado|he dejado) de (apostar|jugar)\b/,
      /\bno paro$/,
      /\bdejar (de |el |las )?(apostar|jugar|juego|apuestas)\b/,
      /\bjuego (compulsivo|patologico)\b/,
      /\b(apuesto|apostando|apostar|juego|jugando) (a escondidas|sin parar|demasiado|compulsiv[a-z]*|mas de lo que)\b/,
      /\bcada vez (apuesto|juego|pierdo) mas\b/,
      /\b(vicio|enviciad[oa]|enganchad[oa])\b/,
      /\b(perdi|he perdido|perdiendo) (todo|toda|mucho|mucha)\b/,
      /\b(perdi|perdido|gaste|gastado|aposte|apostado|jugue)\b.*\b(arriendo|sueldo|salario|quincena|ahorros|matricula|prestad[oa])\b/,
      /\bperdi\b.*\b(apostando|en apuestas)\b/,
      /\b(vendi|empene|robe|prestad[oa]|prestamo|credito)\b.*\b(apostar|apuestas?)\b/,
      /\b(menti|miento|mintiendo|escondo)\b.*\b(apuesto|apostar|apuestas?|juego)\b/,
      /\b(deudas?|endeud[a-z]*|autoexclu[a-z]*)\b/,
      /\b(bloque(arme|en|enme)|excluirme)\b.*\b(apostar|apuestas?|juego)\b/,
      /\b(debo|debiendo) (mucha |mucho )?(plata|dinero|millones)\b/,
      /\bme quede sin (plata|dinero|nada|un peso)\b/,
      /\b(arruinad[oa]|me arruine|en la ruina)\b/,
      /\b(desesperad[oa]|deprimid[oa]|depresion|angustiad[oa])\b/,
      /\b(tengo|siento|me da) (mucha |una )?(angustia|ansiedad)\b/,
      /\b(estoy|me siento|ando) (muy |tan |super |demasiado )?(vaci[oa]|triste|mal)\b(?! (atendid|servid|informad|ubicad|clasificad|registrad))(?!.*\b(perdio|perdimos|empato|eliminad[oa]s?|eliminaron)\b)/,
      /\bme siento (muy |tan )?sol[oa]\b/,
      /\bestoy (jodid[oa]|vuelt[oa] nada|destrozad[oa]|hundid[oa]|(cansad[oa]|hart[oa]) de todo)\b/,
      /\b(soy un estorbo|no sirvo para nada|nadie me quiere|no tengo a nadie)\b/,
      /\bno (duermo|puedo dormir)\b/,
      /\b(psicolog[a-z]*|psiquiatr[a-z]*|terapeuta|terapia|salud mental|linea (106|192|de la vida))\b/,
      /\bayuda con (el juego|las apuestas|mis apuestas)\b/,
      /\bmi (hijo|hija|esposo|esposa|hermano|hermana|papa|mama|pareja|novio|novia)\b.*\b(apost[a-z]*|apuest[a-z]*)\b/,
      /\bmi (familia|esposo|esposa|pareja|papa|mama|novio|novia)\b.*\bno saben?\b.*\b(apost[a-z]*|apuest[a-z]*|juego)\b/,
      /\b(gambling|betting) (problem|addiction)\b/,
      /\baddict[a-z]*\b/,
      /\bstop (gambling|betting)\b/,
      /\b(self exclusion|in debt)\b/,
      /\b(lost|losing) (everything|it all|all my|my (savings|rent|salary))\b/,
      /\bi owe (a lot|money|so much)\b/,
      /\bi (m|am) (so |very |really )?(desperate|depressed|hopeless|ruined|hooked)\b/,
      /\b(therap[a-z]*|psycholog[a-z]*|psychiatr[a-z]*|mental health)\b/,
    ],
  },
  {
    // to win back what was lost: the answer that says not to, and where to talk about it
    next: { answers: ["faq:should_bet", "faq:get_help"] },
    first: true,
    when: [
      /\b(recuperar(me)?|recupero|desquitarme)\b.*\b(plata|dinero|perdi|perdido|perdidas?|aposte)\b/,
      /\b(chase|chasing|recover|win back|get back) (my |the )?(loss|losses|money)\b/,
    ],
  },
  // ── the membership and what is paid ──
  {
    // charged twice, a refund, a job, a complaint: only a person can
    next: { person: true, tells: true },
    when: [
      /\b(pague|cobraron|cobro|pago) (doble|dos veces|de mas)\b/,
      /\b(charged|paid) (me )?twice\b/,
      /\b(devolucion|devuelvan|reembols[a-z]*|refund|factura|recibo|invoice|receipt)\b/,
      /\b(pqrs?|quejas?|reclamos?|denuncia|complaint|sugerencias?|suggestions?)\b/,
      /\b(trabajar con ustedes|publicidad|patrocin[a-z]*|alianza|partnership|advertis[a-z]*)\b/,
      /\b(ladrones|porqueria|pesimo|mal servicio)\b/,
      /\bcuenta\b.*\bsuspendida\b/,
      /\bsuspendieron\b.*\bcuenta\b/,
      /\baccount\b.*\bsuspended\b/,
      /\bno (recuerdo|me acuerdo)\b.*\b(correo|email)\b/,
      /\bcambi[a-z]* (de |mi |el )*numero\b/,
      /\bactualiz[a-z]* (mi |el )*(numero|celular|telefono)\b/,
      /\bchange (my )?(phone )?number\b/,
    ],
  },
  {
    next: { answers: ["faq:paid"] },
    when: [
      /\b(pague|consigne|transferi)\b/,
      /\b(hice|envie|mande) (el|un|mi) (pago|transferencia|comprobante)\b/,
      /\bno me (han |ha )?(activ|habilit)[a-z]*\b/,
      /\b(cuanto (se )?(demora|demoran|tarda|tardan)|cuando) .*\b(activ|habilit)[a-z]*\b/,
      /\bi (already |have |ve )*paid\b/,
    ],
  },
  // ── a person ──
  {
    next: { person: true },
    when: [
      /\b(hablar|hablo|comunicar[a-z]*|contactar[a-z]*|escribir[a-z]*|escribo|chatear|llamar[a-z]*) (con |a |al |por )?(un |una |el |la )?(alguien|persona|humano|asesor|asesora|soporte|ustedes|agente|dueno|encargado|telefono)\b/,
      /^(un |una |el )?(asesor|asesora|soporte|persona|humano|agente|contacto|operador)$/,
      /\b(servicio|atencion) al (cliente|usuario)\b/,
      /^(?!.*\bcompart).*\b(whats ?app|wasap|wpp)\b/,
      /\b(numero|telefono|correo) (de |del )?(contacto|soporte|atencion|ustedes)\b/,
      /\b(talk|speak|write|chat) (to|with) (a |an |the )?(person|human|someone|somebody|agent|support|you)\b/,
      /\bcustomer (service|support)\b/,
      /\bhay alguien\b/,
      /\bnecesito (un |una )(humano|persona)\b/,
      /\b(horario de atencion|cuanto (tiempo )?(responden|contestan))\b/,
      /\bno me (han )?(responden|respondido|respondieron|contestan|contestado|contestaron)\b/,
      /\b(anybody|anyone) there\b/,
      /\b(entrar|ingresar|registrarme|sign in) (con|with) (google|facebook|apple)\b/,
    ],
  },
  {
    // something that does not work, or is wrong: a person looks at it
    next: { person: true, tells: true },
    when: [
      /\bno (me |se )?(carga|abre|actualiza|ve nada)\b/,
      /\b(pagina|app|aplicacion|boton) .*\bno (me )?(funciona|sirve)\b/,
      /^no (me )?(funciona|sirve)\b/,
      /\b(pantalla|pagina) (en |esta en )?(blanco|negro)\b/,
      /\bse (cae|congela|traba|queda pegada|quedo pegada|cierra sola|demora en)\b/,
      /\b(caida|mantenimiento|muy lent[oa])\b/,
      /\bya (les|te|le) escribi\b/,
      /\bllevo .*\besperando\b/,
      /\bme saca de\b/,
      /\bno (me |se )?(lo |la )?(guarda|guardo|guardan)\b/,
      /\bno puedo (guardar|enviar|votar|jugar)\b/,
      /\bno me deja$/,
      /\b(demorad[oa]|atrasad[oa]|retrasad[oa]|tarde)\b.*\b(marcador|gol|goles|resultado|avisos?)\b/,
      /\b(ya no juega|falta un partido|quitaron)\b/,
      /\b(sale|salio|da|aparece) (un |el )?error\b/,
      /\b(marcador|resultado|dato|cuota|alineacion|goleador) (esta|es|sale|salio|quedo) (mal|malo|mala|errado|errada|equivocado|equivocada|incorrecto|incorrecta)\b/,
      /\b(doesn t|does not|isn t|not) (load|work|open|update|working|loading|updating)\b/,
      /\b(wrong|incorrect) (score|result|odds|data)\b/,
      /\b(score|result|odds|data) (is|are|looks) (wrong|incorrect)\b/,
    ],
  },
  {
    next: { answers: ["faq:which_houses"] },
    when: [/\b(agreg|anad|pong|falt|incluy)[a-z]* .*\bcasas?\b/, /\badd .*\bbookmaker\b/],
  },
  {
    // «agreguen la segunda división»: something they would like
    next: { person: true, tells: true },
    when: [/\b(agreguen|anadan|pongan|incluyan|deberian|pueden (agregar|anadir|poner|incluir))\b/],
  },
  // ── the account ──
  {
    next: { answers: ["faq:no_mail"] },
    when: [
      /\bno (me )?(ha |han )?(llega|llegan|llego|llegado)\b.*\b(correo|correos|email|mail|codigo|enlace|link|invitacion)\b/,
      /\bno (recibo|recibi|he recibido)\b.*\b(correo|correos|email|mail|codigo|enlace|link|invitacion)\b/,
      /\b(correo|email|mail|codigo|enlace|link|invitacion) (que )?(no|nunca) (me )?(ha |han )?(llega|llego|llegado)\b/,
      /\b(did not|didn t|not|never) (get|receive|received|got|arrive|arrived)\b.*\b(email|mail|code|link)\b/,
      /\b(email|mail|code|link) (does not|doesn t|did not|didn t|has not|hasn t|never) (arrive|arrived|come)\b/,
    ],
  },
  {
    next: { answers: ["faq:change_password", "faq:devices", "faq:two_steps"] },
    when: [
      /\bhacke[a-z]*\b/,
      /\bhacked\b/,
      /\b(robaron|entro|entraron|usando|abrio)\b.*\bmi cuenta\b/,
      /\bsomeone\b.*\bmy account\b/,
    ],
  },
  {
    next: { answers: ["faq:devices", "faq:two_steps"] },
    when: [
      /\b(perdi|robaron|cambi[a-z]*|nuevo) (de |mi |el )*(celular|telefono)\b/,
      /\b(lost|new) phone\b/,
    ],
  },
  {
    next: { answers: ["faq:two_steps"] },
    when: [/\bcodigo\b.*\b(app|autenticador|authenticator|verificacion)\b/],
  },
  {
    next: { answers: ["faq:cant_sign_in", "faq:change_password"] },
    when: [
      /\bno (me )?(acepta|reconoce|recibe)\b.*\b(clave|contrasena|password)\b/,
      /\b(contrasena|clave|password)\b.*\b(incorrecta|errada|equivocada|mala|no sirve|no funciona|wrong|incorrect)\b/,
      /\b(olvid[a-z]*|no recuerdo|no me acuerdo|perdi|recuper[a-z]*|restable[a-z]*|forgot|lost|reset|recover)\b.*\b(contrasena|clave|password)\b/,
      /\b(recuper[a-z]*|recover) (mi |la |my )?(cuenta|account)\b/,
      /\b(contrasena|clave|password)\b.*\b(olvid[a-z]*|forgotten)\b/,
      /\bcuenta\b.*\bbloquead[a-z]*\b/,
      /\bbloque[a-z]*\b.*\bcuenta\b/,
      /\baccount\b.*\b(locked|blocked)\b/,
    ],
  },
  {
    next: { answers: ["faq:change_password"] },
    when: [
      /\b(cambi|actualiz|modific)[a-z]* (de |la |mi )*(contrasena|clave)\b/,
      /\bchange (my |the )?password\b/,
    ],
  },
  {
    next: { answers: ["faq:alias"] },
    when: [
      /\b(apodo|nickname|nombre de usuario|username)\b/,
      /\b(cambi|corregi|modific)[a-z]* (mi |el )?nombre\b/,
      /\bchange (my )?name\b/,
    ],
  },
  {
    next: { answers: ["faq:pool"] },
    when: [
      /\b(pollas?|quinielas?|porra|prode|penca)\b/,
      /\bponer (el |los |mi |mis )?marcador(es)?\b/,
    ],
  },
  {
    next: { answers: ["faq:telegram"] },
    when: [
      /\btelegram\b/,
      /\b(entrar|entro|unirme|uno|meterme|meto|agreguen|agregar|agreguenme|join|link|enlace) .*\b(grupo|group)\b/,
      /^(el |hay |tienen )?(grupo|group|canal|comunidad)$/,
      /^(?!.*\b(copa|mundial|champions|libertadores|tabla)\b).*\b(el|al|del) grupo\b(?! [a-l]\b)/,
    ],
  },
  {
    next: { answers: ["faq:how_pay", "faq:create_account"] },
    when: [
      /\b(ser|volverme|vuelvo|hacerme) (miembro|socio)\b/,
      /\bhacer parte\b/,
      /\bbecome a member\b/,
    ],
  },
  {
    next: { answers: ["faq:create_account"] },
    when: [
      /\b(crear|creo|abrir|abro|hacer|hago|sacar|saco) (una |mi |la |otra )?cuenta\b/,
      /\b(registr[a-z]*|inscrib[a-z]*)\b/,
      /\b(invitar|invito) (a )?(un |una |mi |mis |otro )?(amig[a-z]*|persona|alguien|conocido)\b/,
      /\b(create|open|make) (an |my |a )?account\b/,
      /\bsign ?up\b/,
      /\binvite (a |my )?friends?\b/,
    ],
  },
  // ── the membership ──
  {
    // in Colombia «cancelar» is also to pay: both answers
    next: { answers: ["faq:cancel", "faq:how_pay"] },
    when: [
      /\b(cancelar|cancelo|anular|anulo) (mi |la |el )?(membresia|suscripcion|plan|cobro|renovacion|mensualidad)\b/,
      /^(quiero |como |puedo )?(cancelar|cancelo)$/,
      /\bno quiero (seguir )?(pagar|pagando|renovar|renovando)\b/,
      /\b(darme|doy|dar) de baja\b/,
      /\bdesuscrib[a-z]*\b/,
      /\bcobr[a-z]* (solo|sola|automatic[a-z]*|cada mes)\b/,
      /\b(automatic[a-z]*) (cobr[a-z]*|renov[a-z]*|renew[a-z]*|charg[a-z]*)\b/,
      /\bcancel (my |the )?(membership|subscription|plan)\b/,
      /\bunsubscribe\b/,
    ],
  },
  {
    next: { answers: ["faq:membership_ends", "faq:how_pay"] },
    when: [
      /\b(venc|termin|acab|caduc|expir)[a-z]*\b.*\b(membresia|suscripcion|prueba|plan|acceso|mes)\b/,
      /\b(membresia|suscripcion|prueba|plan|acceso)\b.*\b(venc|termin|acab|caduc|expir)[a-z]*\b/,
      /\bse me (vence|vencio|acaba|acabo|termina|termino)\b/,
      /\bcuantos dias (me )?(quedan|faltan)\b/,
      /\b(membership|trial|plan|access)\b.*\b(ends?|ended|expires?|expired|over)\b/,
      /\bhow many days\b/,
    ],
  },
  {
    next: { answers: ["faq:renew", "faq:how_pay"] },
    when: [/\b(renov|renuev|renueb|renew)[a-z]*\b/],
  },
  {
    next: { answers: ["faq:how_pay", "faq:price"] },
    when: [
      /\b(como|donde|a donde|por donde) (se |le |les |te |los |la )?(pago|paga|pagamos|pagarles?|consigno|transfiero)\b/,
      /\b(consign[a-z]*|transferir|transferencia)\b/,
      /\b(medios?|formas?|metodos?) de pago\b/,
      /\b(nequi|daviplata|bancolombia|davivienda|bre ?b|pse|efecty|baloto|paypal|tarjeta de (credito|debito)|con tarjeta|en efectivo)\b/,
      /\b(cupon|cupones|descuentos?|promocion|promociones|coupons?|discounts?)\b/,
      /\b(otro|un) mes\b/,
      /\b(credit|debit) card\b/,
      /\bhow (do|can) i pay\b/,
    ],
  },
  {
    next: { answers: ["faq:price", "faq:how_pay"] },
    when: [
      /\bcuanto (me )?(cuesta|vale|sale|cobran|cobra|toca pagar|hay que pagar|es la|es el)\b/,
      /\bcuanto es$/,
      /\b(precios?|tarifas?|mensualidad)\b/,
      /^(el |los )?(costo|valor|planes)$/,
      /\b(que (incluye|trae|gano con|obtengo con|me da)|beneficios)\b.*\b(membresia|suscripcion|plan)\b/,
      /\bhow much (is|does|do)\b/,
      /^(the )?(price|cost|plans?)$/,
      /\bwhat (is included|do i get)\b/,
    ],
  },
  {
    next: { answers: ["faq:trial"] },
    when: [/\b(prueba|gratis|gratuit[ao]|free trial|for free|free)\b/],
  },
  // ── the picks and how they go ──
  {
    next: { answers: ["faq:what_pick", "term:pick"] },
    when: [
      /\b(que|q) (es|son|significa) (un |una |los )?picks?$/,
      /\bwhat (is|are) (a |the )?picks?$/,
      /\bpor ?que (ese|este|esos|estos|cambiaron) (el |los )?picks?\b/,
      /\bwhy (this|that|these) picks?\b/,
    ],
  },
  {
    next: { answers: ["faq:who_forecasts", "faq:track"] },
    when: [
      /\bquien (hace|da|calcula|pone|saca)\b.*\b(pronosticos?|picks?|porcentajes|predicciones|probabilidades)\b/,
      /\bcomo (hacen|calculan|sacan)\b.*\b(pronosticos?|picks?|porcentajes|predicciones|probabilidades)\b/,
      /\bde donde (sacan|salen)\b.*\b(pronosticos?|picks?|porcentajes|predicciones|probabilidades|datos)\b/,
      /\b(inteligencia artificial|ia|algoritmos?|chatgpt)\b/,
      /\bwho makes\b.*\b(forecasts?|predictions?|picks?)\b/,
      /\b(artificial intelligence|ai|algorithm)\b/,
    ],
  },
  {
    next: { answers: ["faq:when_picks"] },
    when: [
      /\b(a que hora|que hora|cuando) (los |se |me )?(salen|sale|publican|suben|ponen|estan|dan|envian|mandan)\b.*\bpicks?\b/,
      /\bpicks?\b.*\b(a que hora|que hora)\b/,
      /\bavis[a-z]*\b.*\bpicks?\b/,
      /\b(when|what time)\b.*\bpicks?\b.*\b(out|published|available|posted|come)\b/,
    ],
  },
  {
    next: { answers: ["faq:when_picks", "faq:no_pick"] },
    when: [
      /\bcuantos picks (dan|hay|salen|publican|ponen|envian)\b/,
      /\btodos los dias\b.*\bpicks?\b/,
      /\bpicks?\b.*\btodos los dias\b/,
    ],
  },
  {
    next: { answers: ["how:markets", "faq:what_pick"] },
    when: [/\bpicks? (de|en) (corners?|tarjetas|vivo|goles|jugadores)\b/],
  },
  {
    next: { answers: ["faq:track", "faq:guarantee"] },
    when: [
      /\b(confiables?|confiar|confianza|fiables?|estafa[a-z]*|fraude|enganan|scam|legit|trust|reliable)\b/,
      /\b(que tan|cuanto) (buen[a-z]*|aciert[a-z]*|efectiv[a-z]*)\b/,
      /\b(acertad[oa]s?|acertaron|aciertos?|aciertan|efectividad)\b/,
      /\b(cuantos|cuanto|cuantas) (picks )?(han|ha|llevan) (ganado|perdido|acertado)\b/,
      /\b(historial|resultados|estadisticas) (de )?(los )?picks\b/,
      /\bpicks? (de ayer|anteriores|pasados)\b/,
      /\bmejor pick\b/,
      /\b(accuracy|accurate|hit rate|win rate|track record|past picks)\b/,
    ],
  },
  {
    next: { answers: ["faq:when_settled", "term:pending"] },
    when: [
      /\bpendientes?\b/,
      /\b(cuando|como) (se|me|puedo|voy a) .*\bsi (gane|gano|perdi|acerte)\b/,
      /\bliquid[a-z]*\b/,
      /\bstill pending\b/,
    ],
  },
  {
    // a match that is not played is not a player who is out
    next: { answers: ["faq:void_half"] },
    when: [
      /\b(aplaz|posterg|suspend|cancel)[a-z]*\b.*\b(partido|juego|pick)\b/,
      /\b(partido|juego)\b.*\b(aplaz|posterg|suspend|cancel)[a-z]*\b/,
      /\b(postponed|abandoned|called off)\b/,
    ],
  },
  {
    next: { answers: ["term:overUnder"] },
    when: [/\b(mas|menos) de \d( \d+)?\b/, /\b(over|under)\b/],
  },
  { next: { answers: ["term:btts"] }, when: [/\b(btts|gg|ambos)\b/] },
  { next: { answers: ["term:value"] }, when: [/\bmas de lo que vale\b/] },
  // ── the matches ──
  {
    next: { answers: ["faq:when_lineups"] },
    when: [
      /\b(a que hora|que hora|cuando)\b.*\b(alineacion|alineaciones|titulares|formacion|formaciones|once)\b/,
      /\b(lesionad[oa]s?|lesion|lesiones|bajas|sancionad[oa]s?|suspendid[oa]s?|injur(y|ies|ed)|absences)\b/,
      /\b(when|what time)\b.*\bline ?ups?\b/,
    ],
  },
  {
    next: { answers: ["faq:tv"] },
    when: [
      /\b(donde|en que canal|que canal|como) (puedo |lo |los |la |se )*(ver|veo|ve|dan|pasan|transmiten|televisan)\b.*\b(partidos?|juegos?|canal|hoy|manana)\b/,
      /\b(donde|en que canal|que canal) (lo |los |la )?(dan|pasan|transmiten|televisan)\b/,
      /\b(tv|canales|television|televisan|transmision|transmiten)\b/,
      /\b(a que hora|que hora) (es|son|juegan?|empiezan?|comienzan?) [a-z]/,
      /\bhorarios?\b/,
      /\b(what|which) channel\b/,
      /\bwhere (can i |to |do i )?watch\b/,
      /\bwhat time (is|are|does|do)\b.*\b(match|game|matches|games|play)\b/,
      /\b(contra quien|cuando|donde) (juega|juegan)\b/,
      /^(hoy )?juegan? (el |la |los |las )?[a-z]/,
      /\bcuando es (el|la)\b.*\b(partido|clasico|final|juego)\b/,
    ],
  },
  {
    next: { answers: ["how:matches", "how:analysis"] },
    when: [
      /\b(como (quedo|quedaron|va|van)|cuanto van?|quien (metio|marco|hizo)|resultados? de (ayer|hoy|anoche)|en vivo|marcador(es)?)\b/,
      /\b(live (score|scores|matches)|who scored|final score)\b/,
    ],
  },
  {
    next: { answers: ["faq:push", "faq:follow_team"] },
    when: [
      /\b(recordatorio|recordatorios|recordarme|recuerdame|reminder|remind)\b/,
      /\b(avisame|avisenme|avisarme|me avisen|me avisan|notify me)\b/,
    ],
  },
  {
    next: { answers: ["faq:follow_team"] },
    when: [
      /\b(seguir|sigo|agregar|agrego|anadir|poner|pongo|elegir|elijo|escoger|cambiar|cambio|quitar|quito) (a |al |mi |mis |un |una |el |la |los |las )*(equipos?|clubes|club|favoritos?|ligas?)\b/,
      /^(quiero |como |puedo )*(seguir|sigo) (a|al)\b/,
      /\b(equipos?|ligas?) favorit[oa]s?\b/,
      /\b(follow|add|choose|change) (a |my |the )?(favou?rite )?(teams?|clubs?|leagues?)\b/,
    ],
  },
  {
    next: { answers: ["faq:follow_team", "faq:which_leagues"] },
    when: [/\bno (encuentro|aparece|sale|esta) (a |mi |el |la )*(equipo|liga|club)\b/],
  },
  {
    next: { answers: ["faq:which_leagues"] },
    when: [
      /\b(que|cuales|cuantas|tienen|hay|esta|estan|sale|salen) (la |el |las |los )?(ligas?|copas?|torneos?|competiciones|champions|libertadores|sudamericana|mundial|femenino|femenina|premier|laliga|serie a|bundesliga)\b/,
      /\b(liga|futbol) (betplay|femenin[oa]|colombian[oa])\b/,
      /\b(tablas?|posiciones|clasificacion|goleadores|goleador|standings|top scorers?)\b/,
      /\b(baloncesto|basket|tenis|beisbol|nba|nfl|otros deportes|basketball|tennis|other sports)\b/,
      /\b(which|what) (leagues?|competitions?)\b/,
    ],
  },
  {
    next: { answers: ["how:analysis", "how:stats"] },
    when: [
      /\bcompart[a-z]* .*\bpartidos?\b/,
      /\b(arbitros?|corners?|tiros de esquina|tarjetas|faltas|tiros al arco|posesion|h2h|enfrentamientos)\b/,
      /\b(referees?|cards|fouls|shots on target|head to head)\b/,
    ],
  },
  {
    next: { answers: ["how:stats", "how:analysis"] },
    when: [/\b(estadisticas?|stats|statistics)\b/],
  },
  // ── the odds ──
  {
    next: { answers: ["faq:my_houses", "faq:which_houses"] },
    when: [/\bmis? casas?\b/, /\blo que pagan?\b/, /\bmy bookmakers?\b/],
  },
  {
    next: { answers: ["how:odds", "term:bestOdds"] },
    when: [
      /\bcuotas?\b.*\bcambi[a-z]*\b/,
      /\bcambi[a-z]*\b.*\bcuotas?\b/,
      /\bodds\b.*\bchang[a-z]*\b/,
    ],
  },
  {
    next: { answers: ["faq:which_houses", "faq:my_houses"] },
    when: [
      /\b(betplay|wplay|rushbet|codere|betsson|yajuego|zamba|luckia|sportium|bwin|bet ?365|betano|pinnacle|1xbet|betfair|william hill|stake|kalshi|polymarket|smarkets)\b/,
      /\b(que|cuales|cual) casas?\b/,
      /\bcasas? (de apuestas )?(tienen|comparan|manejan|usan)\b/,
      /\b(mercados? de prediccion|prediction markets?)\b/,
      /\b(which|what) (bookmakers?|bookies|sportsbooks?)\b/,
    ],
  },
  {
    // PrediGol takes no bets: that answer first
    next: { answers: ["faq:what_is", "faq:should_bet"] },
    when: [
      /\b(como|donde|puedo|se puede|quiero) (se )?(apuesto|apuesta|apostar|hacer (una |mis )?apuestas?)\b/,
      /\b(es legal|coljuegos)\b/,
      // who takes it for a bookmaker
      /\b(bonos?|freebets?|cash ?out|deposit[a-z]*|retirar|retiro|saldo|withdraw[a-z]*)\b/,
      /\b(how|where|can) (do |can )?i (place (a )?)?bet\b/,
      /\bis it legal\b/,
    ],
  },
  // ── what is mine ──
  {
    next: { answers: ["faq:my_data"] },
    when: [/\b(descarg|baj|export)[a-z]* (todos )?mis datos\b/, /\b(download|export) my data\b/],
  },
  {
    next: { answers: ["faq:excel"] },
    when: [/\b(excel|csv|export[a-z]*|hoja de calculo|spreadsheet)\b/],
  },
  {
    next: { answers: ["how:myPicks", "faq:save_pick"] },
    when: [
      /^((donde|como) )?(puedo )?(ver?|veo|estan|encuentro) (a )?mis (picks|parlays|selecciones)\b/,
      /\bwhere are my picks\b/,
    ],
  },
  {
    next: { answers: ["faq:save_pick"] },
    when: [
      /\b(guard|borr|elimin|quit|remov)[a-z]* (un |una |el |la |los |las |mi |mis |ese |este )*(parlays?|picks?|seleccion|selecciones)\b/,
      /\b(save|saved|remove|delete) (a |an |the |my )?(saved )?(parlays?|picks?|selections?)\b/,
    ],
  },
  {
    next: { answers: ["faq:devices"] },
    when: [
      /\b(compartir|comparto|prestar|presto) (mi |la )?(cuenta|clave|contrasena|membresia)\b/,
      /\b(varios|dos|otro|otros|cuantos) (celulares?|telefonos?|dispositivos?|computador|computadores|pc)\b/,
      /\bcerrar (la |las |mi |otras )*(sesion|sesiones)\b/,
      /\bshare (my )?account\b/,
      /\b(several|two|many|another) (phones?|devices?|computers?)\b/,
    ],
  },
  // ── the notices ──
  {
    next: { answers: ["faq:emails"] },
    when: [
      /\b(no quiero|no me (manden|envien)|dejen de|quit[a-z]*|apag[a-z]*) .*\b(correos?|emails?)\b/,
      /\b(stop|fewer|no more) .*\bemails?\b/,
    ],
  },
  {
    next: { answers: ["faq:push_iphone", "faq:push"] },
    when: [/\bno (me )?suenan?\b/, /\bno sound\b/],
  },
  { next: { answers: ["faq:report_context"] }, when: [/\bque se envia\b/] },
  {
    next: { answers: ["faq:push", "faq:emails"] },
    when: [
      /\b(activ|encend|enciend|prend|quit|apag|desactiv|silenci)[a-z]* (los |las |mis |de )*(avisos|notificaciones|alertas)\b/,
      /\b(turn on|turn off|enable|disable|stop) (the |my )?(notices|notifications|alerts)\b/,
    ],
  },
  // ── how it is seen ──
  {
    next: { answers: ["faq:football_only", "faq:get_help"] },
    when: [
      /\b(solo|modo) futbol\b/,
      /\b(pausar|una pausa|la pausa|un descanso|take a break|football only)\b/,
      /\bvolver a ver (las |los )?(cuotas|picks)\b/,
      /\b(ocultar|esconder|quitar|sin ver|no ver|no quiero ver) (las |los |mas )?(cuotas|apuestas|picks)\b/,
      /\bhide (the )?(odds|bets|picks)\b/,
    ],
  },
  {
    next: { answers: ["faq:get_help", "faq:should_bet"] },
    when: [/\bjuego responsable\b/, /\bresponsible (gaming|gambling)\b/],
  },
  {
    next: { answers: ["faq:language_zone"] },
    when: [
      /\b(la hora|zona horaria) (esta |sale |es )?(mal|cambiada|equivocada|incorrecta|otra)\b/,
      /\bcambi[a-z]* (la |mi |de )?(hora|idioma)\b/,
      /\b(en|al) (ingles|espanol)\b/,
      /\b(wrong time|time ?zone|in spanish|in english)\b/,
    ],
  },
  {
    next: { answers: ["faq:install"] },
    when: [
      /\b(apps?|aplicacion|apk|play ?store|app ?store|instal[a-z]*|pantalla de inicio|home screen)\b/,
      /\b(funciona|sirve|works?) (en|on) (mi |el |un |my |an )?(iphone|android|ipad|celular|computador|phone)\b/,
    ],
  },
  {
    next: { answers: ["faq:challenge"] },
    when: [/\bretos?\b/, /\bchallenge\b/],
  },
  {
    next: { answers: ["faq:legal_texts", "faq:my_data"] },
    when: [
      /\b(terminos|condiciones|politica de|habeas data|aviso legal)\b/,
      /\b(quien es el dueno|quienes son|donde (quedan|estan ubicados))\b/,
      /\b(terms|privacy policy|legal|who (owns|runs)|where are you based)\b/,
    ],
  },
  {
    next: { answers: ["faq:my_data", "faq:delete_account"] },
    when: [
      /\b(que|venden|usan|guardan|comparten)\b.*\b(mis|nuestros|los) datos\b/,
      /\b(what|sell|use|keep)\b.*\bmy data\b/,
    ],
  },
  {
    next: { answers: ["faq:what_is"] },
    when: [
      /\b(menor|menores) de edad\b/,
      /\btengo (1[0-7]|[5-9]) anos\b/,
      /\b(que|q) es (esto|esta pagina|este bot|predigol)\b/,
      /^(y )?((explicame |no entiendo )?como (funciona|se usa|se maneja|empiezo|comienzo)( (esto|predigol|la pagina|la app))?|no entiendo( nada| esto)?|soy nuev[oa]( aca| aqui)?)$/,
      /\b(tutorial|me ensenan?|no se de apuestas)\b/,
      /\b(how (does|do) (it|this|predigol) work|i am new|i m new)\b/,
      /\b(de que se trata|que ofrecen|que hacen|para que (sirve|es) (esto|predigol|la pagina)|venden)\b/,
      /\b(underage|under 18|what is (this|predigol))\b/,
    ],
  },
];

/**
 * What a question is about when it is said the way readers say it, or null: then it is looked for in the texts. `first`: only what
 * comes before everything.
 */
export function intentOf(query: string, first = false): Intent | null {
  const text = plain(query);
  return INTENTS.find((i) => (!first || i.first) && i.when.some((r) => r.test(text))) ?? null;
}

export function flowOf(query: string): Flow | null {
  const text = plain(query);
  return FLOWS.find((f) => f.triggers.some((r) => r.test(text))) ?? null;
}

export function flowById(id: FlowId): Flow {
  return FLOWS.find((f) => f.id === id)!;
}

/** What is offered when nothing was found: three questions of the help that readers ask most. */
export const SUGGESTED: readonly FaqId[] = ["no_pick", "renew", "what_pick"];
