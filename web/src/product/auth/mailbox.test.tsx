/// <reference types="bun" />
import { afterEach, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import { mailboxOf, OpenMailbox } from "./Mailbox";

afterEach(() => setLocale("es"));

describe("the way to the mailbox of the address just written (UX-638)", () => {
  test("known by its domain, however it is written", () => {
    expect(mailboxOf("laura@gmail.com")?.name).toBe("Gmail");
    expect(mailboxOf("  Laura@Hotmail.ES ")?.name).toBe("Outlook");
    expect(mailboxOf("laura@yahoo.com.co")?.name).toBe("Yahoo");
    expect(mailboxOf("laura@icloud.com")?.name).toBe("iCloud");
  });

  test("none for a company's, for one that only looks like one, or for half an address", () => {
    for (const email of ["laura@example.org", "laura@gmail.com.example.org", "laura@", "gmail", ""])
      expect(mailboxOf(email)).toBeNull();
    expect(renderToStaticMarkup(<OpenMailbox email="laura@example.org" />)).toBe("");
  });

  test("a link that opens apart and carries nothing of theirs", () => {
    const html = renderToStaticMarkup(<OpenMailbox email="laura@gmail.com" />);
    expect(html).toContain("Abrir Gmail");
    expect(html).toContain('href="https://mail.google.com/mail/"');
    expect(html).toContain('target="_blank" rel="noopener noreferrer"');
    expect(html).not.toContain("laura");
    setLocale("en");
    expect(renderToStaticMarkup(<OpenMailbox email="laura@gmail.com" />)).toContain("Open Gmail");
  });
});
