import { test as base, expect } from "@playwright/test";

const user = {
  id: "00000000-0000-4000-8000-000000000001",
  aud: "authenticated",
  role: "authenticated",
  email: "test@example.com",
  app_metadata: { provider: "email" },
  user_metadata: { full_name: "MEDNEXUS Test User" },
  created_at: "2025-01-01T00:00:00Z",
};

export const test = base.extend({
  page: async ({ page }, use) => {
    await page.route("**/auth/v1/**", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify(user),
      });
    });

    await page.addInitScript(
      ({ user }) => {
        const encode = (value: unknown) =>
          btoa(JSON.stringify(value))
            .replace(/=/g, "")
            .replace(/\+/g, "-")
            .replace(/\//g, "_");

        const expires = Math.floor(Date.now() / 1000) + 3600;

        const token = [
          encode({ alg: "HS256", typ: "JWT" }),
          encode({
            sub: user.id,
            aud: "authenticated",
            role: "authenticated",
            exp: expires,
            iat: expires - 3600,
          }),
          "test-signature",
        ].join(".");

        localStorage.setItem(
          "sb-tpfxplqrcoutczspswjt-auth-token",
          JSON.stringify({
            access_token: token,
            refresh_token: "test-refresh-token",
            token_type: "bearer",
            expires_in: 3600,
            expires_at: expires,
            user,
          }),
        );
      },
      { user },
    );

    await use(page);
  },
});

export { expect };
