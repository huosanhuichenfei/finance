import { redirect } from "next/navigation";

import { LandingPage } from "@/components/landing/landing-page";
import { getServerSideUser } from "@/core/auth/server";
import { assertNever } from "@/core/auth/types";
import { isStaticWebsiteOnly } from "@/core/static-mode";

export const dynamic = "force-dynamic";

/**
 * Root route: route by authentication state.
 *
 * - Static-website-only builds keep the landing page at "/".
 * - Otherwise: unauthenticated visitors go to /login, the first-run flow goes
 *   to /setup, and authenticated users land directly in a new chat.
 */
export default async function HomePage() {
  if (isStaticWebsiteOnly()) {
    return <LandingPage />;
  }

  const result = await getServerSideUser();
  switch (result.tag) {
    case "authenticated":
      redirect("/workspace/chats/new");
    case "needs_setup":
    case "system_setup_required":
      redirect("/setup");
    case "unauthenticated":
    case "gateway_unavailable":
      redirect("/login");
    case "config_error":
      throw new Error(result.message);
    default:
      assertNever(result);
  }
}
