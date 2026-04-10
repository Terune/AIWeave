const REQUIRED_WEB_ENV = [
  "NEXT_PUBLIC_API_BASE_URL",
  "NEXTAUTH_URL",
  "NEXTAUTH_SECRET",
  "AUTH_GOOGLE_CLIENT_ID",
  "AUTH_GOOGLE_CLIENT_SECRET",
  "AUTH_MICROSOFT_CLIENT_ID",
  "AUTH_MICROSOFT_CLIENT_SECRET",
];

export function validateWebEnv(env = process.env) {
  const missing = REQUIRED_WEB_ENV.filter((key) => !env[key]);
  if (missing.length > 0) {
    throw new Error(
      `Missing required WEB environment variables: ${missing.join(", ")}. ` +
        "Copy apps/web/.env.example and set all required keys.",
    );
  }

  return {
    apiBaseUrl: env.NEXT_PUBLIC_API_BASE_URL,
    authUrl: env.NEXTAUTH_URL,
    authTestMode: env.AUTH_TEST_MODE === "true",
    backendTokenSecret: env.INTERNAL_BACKEND_TOKEN_SECRET || "replace-me",
    backendTokenAudience: env.INTERNAL_BACKEND_TOKEN_AUDIENCE || "aiweave-api",
  };
}
