/**
 * The page of a link of «La polla» (UX-563): public, as the legal texts are - whoever gets it on WhatsApp may have no account yet -, and
 * open to an account without its membership, which learns there what it takes to enter.
 */
export const isInvitePath = (path: string): boolean => /^\/polla\/i\/[^/]+\/?$/.test(path);
