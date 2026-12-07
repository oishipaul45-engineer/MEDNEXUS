export const ENV = {
  apiBaseUrl:
    (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(
      /\/+$/,
      "",
    ) || "",
  apiV1Prefix: "/api/v1",
} as const;
