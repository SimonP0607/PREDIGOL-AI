/**
 * An address one letter away from the mailbox it surely is («gmial.com», «hotmail.con»): the link that confirms the account would go nowhere,
 * and nobody would know why (UX-631). It is only asked; whoever does write at that domain goes on.
 */
const COMMON = [
  "gmail.com",
  "hotmail.com",
  "outlook.com",
  "yahoo.com",
  "icloud.com",
  "live.com",
  "hotmail.es",
  "outlook.es",
  "yahoo.es",
] as const;
/** Mailboxes that do exist one letter away from those. */
const THEIR_OWN = new Set<string>([
  ...COMMON,
  "mail.com",
  "ymail.com",
  "email.com",
  "yahoo.com.co",
]);

/** One letter more, less or changed, or two together the other way round. */
function oneSlip(a: string, b: string): boolean {
  if (Math.abs(a.length - b.length) > 1 || a === b) return false;
  let i = 0;
  while (i < a.length && a[i] === b[i]) i++;
  const [restA, restB] = [a.slice(i), b.slice(i)];
  return (
    restA.slice(1) === restB.slice(1) ||
    restA.slice(1) === restB ||
    restA === restB.slice(1) ||
    (restA[0] === restB[1] && restA[1] === restB[0] && restA.slice(2) === restB.slice(2))
  );
}

/** The address it surely is, or null: it is right, it is not finished, or it is one we cannot tell. */
export function meantAddress(email: string): string | null {
  const m = /^([^\s@]+)@([^\s@]+\.[^\s@]+)$/.exec(email.trim());
  const domain = m?.[2]?.toLowerCase();
  if (!m || !domain || THEIR_OWN.has(domain)) return null;
  const meant = COMMON.find((known) => oneSlip(domain, known));
  return meant ? `${m[1]}@${meant}` : null;
}
