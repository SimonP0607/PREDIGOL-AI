/// <reference types="bun" />
/** A session's device, in the words of whoever reads the list (UX-515): their iPhone, never «iOS» nor the browser's own long name. */
import { afterEach, describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import { deviceLabel } from "./device";

afterEach(() => setLocale("es"));

const CHROME = "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/150.0.0.0";
const SAFARI = "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/19.0";

describe("the name of a device", () => {
  test("the browser and what it runs on, as people call it", () => {
    setLocale("es");
    for (const [ua, name] of [
      [
        `Mozilla/5.0 (iPhone; CPU iPhone OS 19_0 like Mac OS X) ${SAFARI} Mobile/15E148 Safari/604.1`,
        "Safari en iPhone",
      ],
      [
        `Mozilla/5.0 (iPad; CPU OS 19_0 like Mac OS X) ${SAFARI} Mobile/15E148 Safari/604.1`,
        "Safari en iPad",
      ],
      [
        `Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) ${SAFARI} Safari/605.1.15`,
        "Safari en Mac",
      ],
      [`Mozilla/5.0 (Linux; Android 16; K) ${CHROME} Mobile Safari/537.36`, "Chrome en Android"],
      [
        `Mozilla/5.0 (Windows NT 10.0; Win64; x64) ${CHROME} Safari/537.36 Edg/150.0.0.0`,
        "Edge en Windows",
      ],
    ] as const)
      expect(deviceLabel(ua)).toBe(name);
    setLocale("en");
    expect(deviceLabel(`Mozilla/5.0 (X11; Linux x86_64) ${CHROME} Safari/537.36`)).toBe(
      "Chrome on Linux",
    );
  });

  test("without a name, it says so", () => {
    setLocale("es");
    expect(deviceLabel(null)).toBe("Dispositivo desconocido");
  });
});
