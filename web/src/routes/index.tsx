import { createFileRoute, redirect } from "@tanstack/react-router";
import { landingAnswer } from "@/product/landing/answer.server";

/**
 * «/»: the server answers it with the public page of whoever has no account, and sends a reader to Inicio (UX-624). Inside the product it is
 * Inicio: a link to it never leaves the app.
 */
export const Route = createFileRoute("/")({
  beforeLoad: () => {
    throw redirect({ to: "/home" });
  },
  server: {
    handlers: {
      GET: ({ request, context }) => landingAnswer(request, context.scriptNonce),
    },
  },
});
