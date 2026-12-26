import { t } from "@/lib/i18n";

/** «Chrome en Windows», «Safari en iPhone»: from a user agent, without a library - enough to recognise one's own devices. */
export function deviceLabel(ua: string | null): string {
  if (!ua) return t("profile.securityPanel.unknownDevice");
  const browser = /Edg\//.test(ua)
    ? "Edge"
    : /OPR\//.test(ua)
      ? "Opera"
      : /Firefox\//.test(ua)
        ? "Firefox"
        : /Chrome\//.test(ua)
          ? "Chrome"
          : /Safari\//.test(ua)
            ? "Safari"
            : null;
  // as people call them, and as the list of devices with notices says them (UX-515): their iPhone, not «iOS»
  const os = /iPhone/.test(ua)
    ? "iPhone"
    : /iPad/.test(ua)
      ? "iPad"
      : /Android/.test(ua)
        ? "Android"
        : /Windows/.test(ua)
          ? "Windows"
          : /Mac OS X/.test(ua)
            ? "Mac"
            : /Linux/.test(ua)
              ? "Linux"
              : null;
  if (browser && os) return t("profile.securityPanel.browserOn", { browser, os });
  return browser ?? os ?? ua.slice(0, 40);
}
