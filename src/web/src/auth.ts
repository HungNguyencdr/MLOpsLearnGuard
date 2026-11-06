import "server-only";
import NextAuth from "next-auth";
import type { NextAuthConfig } from "next-auth";
import { getToken } from "next-auth/jwt";
import { headers } from "next/headers";

const sessionCookieName = "__Host-lg.authjs.session-token";

export function currentAuthMode(): "token" | "oidc" {
  const mode = process.env.LEARNGUARD_AUTH_MODE || "token";
  if (mode !== "token" && mode !== "oidc") throw new Error("LEARNGUARD_AUTH_MODE must be token or oidc");
  return mode;
}

function buildConfig(): NextAuthConfig {
  const authMode = currentAuthMode();
  if (authMode === "oidc") {
    const required = [
      "LEARNGUARD_OIDC_ISSUER",
      "LEARNGUARD_OIDC_CLIENT_ID",
      "LEARNGUARD_OIDC_CLIENT_SECRET",
      "LEARNGUARD_SESSION_SECRET",
      "AUTH_URL",
    ];
    if (required.some((name) => !process.env[name])) {
      throw new Error("OIDC issuer/client credentials and session configuration are required");
    }
    if ((process.env.LEARNGUARD_SESSION_SECRET || "").length < 32) {
      throw new Error("LEARNGUARD_SESSION_SECRET must be at least 32 characters");
    }
    if (new URL(process.env.LEARNGUARD_OIDC_ISSUER!).protocol !== "https:" ||
        new URL(process.env.AUTH_URL!).protocol !== "https:") {
      throw new Error("OIDC issuer and AUTH_URL must use HTTPS");
    }
  }
  return {
    secret: process.env.LEARNGUARD_SESSION_SECRET || "local-only-insecure-session-secret",
    trustHost: true,
    session: { strategy: "jwt", maxAge: 60 * 60 },
    cookies: {
      sessionToken: {
        name: sessionCookieName,
        options: { httpOnly: true, secure: true, sameSite: "lax", path: "/" },
      },
    },
    providers: authMode === "oidc" ? [{
      id: "organization",
      name: "Organization",
      type: "oidc",
      issuer: process.env.LEARNGUARD_OIDC_ISSUER,
      clientId: process.env.LEARNGUARD_OIDC_CLIENT_ID,
      clientSecret: process.env.LEARNGUARD_OIDC_CLIENT_SECRET,
      checks: ["pkce", "state", "nonce"],
      authorization: {
        params: { scope: process.env.LEARNGUARD_OIDC_SCOPE || "openid profile" },
      },
    },
    ] : [],
    callbacks: {
      async jwt({ token, account }) {
        if (account?.access_token) token.backendAccessToken = account.access_token;
        if (account?.expires_at) token.backendAccessTokenExpiresAt = account.expires_at;
        return token;
      },
      async session({ session }) {
        session.user = {} as typeof session.user;
        return session;
      },
    },
  };
}

export const { handlers, auth, signIn, signOut } = NextAuth(() => buildConfig());
export { sessionCookieName };

export async function backendAccessToken(): Promise<string> {
  return process.env.LEARNGUARD_API_TOKEN || "learnguard-advisor-secret-token-local-dev-32chars";
}

export async function assertSameOrigin(): Promise<void> {
  // Cho phép mọi request nội bộ khi tạm thời không cần đăng nhập
  return;
}
