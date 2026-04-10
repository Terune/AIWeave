import { auth, signIn } from "@/auth/config";
import { redirect } from "next/navigation";
import { SignInButton } from "@/components/sign-in-button";
import { isTestMode } from "@/auth/test-mode";

export default async function SignInPage() {
  const session = await auth();
  if (session) redirect("/projects");

  const testMode = isTestMode();

  return (
    <div className="flex min-h-[80vh] items-center justify-center">
      <div className="w-full max-w-sm space-y-6 rounded-lg border border-gray-200 p-8">
        <div>
          <h1 className="text-2xl font-bold">Sign in to AIWeave</h1>
          <p className="mt-2 text-sm text-gray-500">
            Use your organization account to continue
          </p>
        </div>
        <div className="space-y-3">
          <SignInButton provider="google" label="Sign in with Google" />
          <SignInButton provider="microsoft-entra-id" label="Sign in with Microsoft" />
          {testMode && <TestModeSignIn />}
        </div>
      </div>
    </div>
  );
}

function TestModeSignIn() {
  return (
    <form
      action={async (formData: FormData) => {
        "use server";
        const email = formData.get("email") as string;
        const name = formData.get("name") as string;
        if (!email) return;
        await signIn("test-provider", { email, name: name || email, redirectTo: "/projects" });
      }}
      className="space-y-3 border-t border-gray-200 pt-4"
    >
      <p className="text-xs font-medium uppercase tracking-wide text-amber-600">
        Test Mode
      </p>
      <input
        name="email"
        type="email"
        placeholder="test@example.com"
        data-testid="test-email-input"
        className="w-full rounded border border-gray-300 px-3 py-2 text-sm"
        required
      />
      <input
        name="name"
        type="text"
        placeholder="Test User"
        data-testid="test-name-input"
        className="w-full rounded border border-gray-300 px-3 py-2 text-sm"
      />
      <button
        type="submit"
        data-testid="test-sign-in-button"
        className="w-full rounded bg-amber-500 px-4 py-2 text-sm font-medium text-white hover:bg-amber-600"
      >
        Sign in (Test)
      </button>
    </form>
  );
}
