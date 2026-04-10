"use client";

import { signIn } from "next-auth/react";

export function SignInButton({ provider, label }: { provider: string; label: string }) {
  return (
    <button
      data-testid={`sign-in-${provider}`}
      onClick={() => signIn(provider, { callbackUrl: "/projects" })}
      className="w-full rounded border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
    >
      {label}
    </button>
  );
}
