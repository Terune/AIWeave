export const TEST_USER_EMAIL = "test@example.com";
export const TEST_USER_NAME = "Test User";

export function isTestMode(): boolean {
  return process.env.AUTH_TEST_MODE === "true";
}
