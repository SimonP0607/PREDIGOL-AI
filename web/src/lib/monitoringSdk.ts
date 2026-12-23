/**
 * What the page uses of Sentry's SDK, and nothing else (UX-391). ``import("@sentry/browser")`` brings the whole package - the session
 * recorder, the opinion form, the traces, all of it off here - because a package asked for in one piece cannot be cut: 137 KB
 * compressed that every reader downloaded to use six functions. Asked for by name through this file, only what they need travels.
 * One more function of the SDK: name it here.
 */
export {
  breadcrumbsIntegration,
  captureException,
  captureMessage,
  flush,
  init,
  setUser,
} from "@sentry/browser";
