import { auth, signOut } from "@/auth/config";
import { SignOutButton } from "@/components/sign-out-button";

export async function Header() {
  const session = await auth();
  const user = session?.user;

  return (
    <header data-testid="app-header" className="border-b border-gray-200 bg-white">
      <div className="mx-auto flex h-14 max-w-7xl items-center justify-between px-4">
        <a href="/projects" data-testid="nav-home" className="text-lg font-bold text-gray-900">
          AIWeave
        </a>
        <nav className="flex items-center gap-4">
          {user ? (
            <div className="flex items-center gap-3">
              <span data-testid="user-display-name" className="text-sm text-gray-600">
                {user.name || user.email}
              </span>
              <span data-testid="user-email" className="text-xs text-gray-400">
                {user.email}
              </span>
              <SignOutButton />
            </div>
          ) : (
            <a
              href="/signin"
              data-testid="sign-in-link"
              className="rounded bg-blue-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-blue-700"
            >
              Sign in
            </a>
          )}
        </nav>
      </div>
    </header>
  );
}
