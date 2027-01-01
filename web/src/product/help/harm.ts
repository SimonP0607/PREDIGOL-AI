/**
 * Somebody the game is hurting, or who talks of hurting themselves: what says so (UX-570), said the way people say it. The help answers
 * them before anything else. And what they write in the search stays on their phone (UX-591): the server is asked for no such text, nor
 * for the beginning of one while it is being typed.
 */
import { fold } from "@/lib/fold";

/** Lower-case letters and figures, one space between words: how the patterns of the help are written. */
export function letters(text: string): string {
  return fold(text)
    .replace(/[^a-z0-9 ]+/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

/** Somebody who may hurt themselves, more by what they feel than by its name. One too many is better than one too few: the answer begins with «si estás pensando en…». */
export const CRISIS: readonly RegExp[] = [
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
];

/** Somebody the game is hurting. */
export const HARM: readonly RegExp[] = [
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
];

/** The pieces a pattern is written with: what must not follow (two groups deep), a group's end, a letter or a kind of letter, the rest. */
const PIECE =
  /\(\?!(?:[^()]|\((?:[^()]|\([^()]*\))*\))*\)|\)[?*]?|(?:\[[^\]]*\]|\\.|[^()|])[?*]?|\((?:\?:)?|\|/g;

/** The same pattern, satisfied too by a text that ends before it does: «me quiero mo» is the beginning of «me quiero morir». */
function begun(source: string): string {
  return source.replace(PIECE, (piece) => {
    if (piece === "|" || piece.startsWith("(?!")) return piece;
    if (piece.startsWith("(")) return "(?:(?:";
    return piece.startsWith(")") ? `${piece}|$)` : `(?:${piece}|$)`;
  });
}

/** From here on it is told from a name: a space and six letters, «me qui». «No Dong-Geon» and «Do Nascimento» are players. */
const ENOUGH = "(?=[a-z0-9]+ )(?=.{6})";

/** Between the two halves of a pattern: «mi hijo … se quiere matar». Whoever it is about may be anybody («Papa Demba»): the second half tells. */
const GAP = "\\b.*\\b";

const BEGUN: readonly RegExp[] = CRISIS.map(({ source }) => {
  const cut = source.includes(GAP) ? source.lastIndexOf(GAP) + GAP.length - 2 : 0;
  return new RegExp(source.slice(0, cut) + ENOUGH + begun(source.slice(cut)));
});

/** What tells it from its first letters. «Matar» by itself is a name: Pape Matar Sarr. */
const FIRST =
  /\b(suici|matarm|lastimar|autoles|(quiero|kiero|qiero|quisiera|deseo|voy a|pienso|pienso en|ganas de) mat|(to|wanna) kil)/;

const STAYS: readonly RegExp[] = [...CRISIS, ...HARM, FIRST, ...BEGUN];

/** Whether it says that somebody may hurt themselves: the help answers with where to call, and with nothing else. */
export function inCrisis(typed: string): boolean {
  const text = letters(typed);
  return CRISIS.some((r) => r.test(text));
}

/** Whether what was typed goes nowhere: it says one of these things, or begins to say that somebody may hurt themselves. */
export function staysHere(typed: string): boolean {
  const text = letters(typed);
  return STAYS.some((r) => r.test(text));
}
