/// <reference types="bun" />
/** «Usuarios» once people open their own accounts (UX-633): who it shows first, and how one is found among many. */
import { describe, expect, test } from "bun:test";
import type { AdminUser } from "@/lib/api/v1/types_auth";
import { inOrder, matching } from "./UsersPage";

const account = (id: number, display_name: string, role = "USER"): AdminUser =>
  ({ id, display_name, email: `${id}@ejemplo.co`, role }) as AdminUser;
const names = (users: readonly AdminUser[]) => users.map((u) => u.display_name);

describe("«Usuarios» with many accounts", () => {
  const all = [
    account(1, "Dueño", "SUPER_ADMIN"),
    account(2, "Julián"),
    account(3, "Camila"),
    account(4, "Suplente", "SUPER_ADMIN"),
    account(5, "Andrés"),
  ];

  test("who runs PrediGol first, and then the newest", () => {
    expect(names(inOrder(all))).toEqual(["Dueño", "Suplente", "Andrés", "Camila", "Julián"]);
    expect(names(all)[0]).toBe("Dueño"); // the answer of the API stays as it came
  });

  test("found by address or alias, whatever the case and the accents", () => {
    expect(names(matching(all, "julian"))).toEqual(["Julián"]);
    expect(names(matching(all, " ANDRÉS "))).toEqual(["Andrés"]);
    expect(names(matching(all, "3@ejemplo"))).toEqual(["Camila"]);
    expect(matching(all, "")).toHaveLength(5);
    expect(matching(all, "nadie")).toEqual([]);
  });
});
