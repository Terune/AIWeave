import NextAuth from "next-auth";
import Google from "next-auth/providers/google";
import MicrosoftEntraId from "next-auth/providers/microsoft-entra-id";
import Credentials from "next-auth/providers/credentials";
import type { NextAuthConfig } from "next-auth";

const isTestMode = process.env.AUTH_TEST_MODE === "true";

const providers: NextAuthConfig["providers"] = [
  Google({
    clientId: process.env.AUTH_GOOGLE_CLIENT_ID,
    clientSecret: process.env.AUTH_GOOGLE_CLIENT_SECRET,
  }),
  MicrosoftEntraId({
    clientId: process.env.AUTH_MICROSOFT_CLIENT_ID,
    clientSecret: process.env.AUTH_MICROSOFT_CLIENT_SECRET,
  }),
];

if (isTestMode) {
  providers.push(
    Credentials({
      id: "test-provider",
      name: "Test Provider",
      credentials: {
        email: { label: "Email", type: "email" },
        name: { label: "Name", type: "text" },
      },
      async authorize(credentials) {
        if (!credentials?.email || typeof credentials.email !== "string") {
          return null;
        }
        return {
          id: `test-${credentials.email.toLowerCase()}`,
          email: credentials.email.toLowerCase(),
          name: (credentials.name as string) || credentials.email,
          image: null,
        };
      },
    }),
  );
}

export const authConfig: NextAuthConfig = {
  providers,
  pages: {
    signIn: "/signin",
  },
  callbacks: {
    authorized({ auth, request: { nextUrl } }) {
      const isLoggedIn = !!auth?.user;
      const isOnSignIn = nextUrl.pathname.startsWith("/signin");
      const isOnApi = nextUrl.pathname.startsWith("/api");
      if (isOnApi) return true;
      if (isOnSignIn) {
        if (isLoggedIn) return Response.redirect(new URL("/projects", nextUrl));
        return true;
      }
      return isLoggedIn;
    },
    async jwt({ token, user }) {
      if (user) {
        token.id = user.id;
        token.email = user.email;
      }
      return token;
    },
    async session({ session, token }) {
      if (token && session.user) {
        session.user.id = token.id as string;
      }
      return session;
    },
  },
  session: {
    strategy: "jwt",
  },
};

export const { handlers, auth, signIn, signOut } = NextAuth(authConfig);
