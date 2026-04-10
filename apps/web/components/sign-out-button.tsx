"use client";

import { signOut } from "next-auth/react";

export function SignOutButton() {
  return (
    <button
      data-testid="sign-out-button"
      onClick={() => signOut({ callbackUrl: "/signin" })}
      className="rounded border border-gray-300 px-3 py-1.5 text-sm text-gray-600 hover:bg-gray-50"
    >
      Sign out
    </button>
  );
}
