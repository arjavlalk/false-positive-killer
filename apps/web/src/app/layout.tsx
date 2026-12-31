import type { Metadata } from "next";
import { Inter, JetBrains_Mono } from "next/font/google";
import "./globals.css";
import { AppShell } from "@/components/app-shell";
import { AuthProvider } from "@/components/auth-provider";
import { SignInHero } from "@/components/sign-in-hero";
import { getSessionUser } from "@/lib/auth";

export const dynamic = "force-dynamic";

const inter = Inter({
  subsets: ["latin"],
  weight: ["400", "500", "600"],
  variable: "--font-inter",
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  weight: ["400", "500", "600"],
  variable: "--font-jetbrains-mono",
});

export const metadata: Metadata = {
  title: "False Positive Killer — Security Alert Verification",
  description:
    "Verify static-analysis SARIF alerts against local source code with deterministic checks and human sign-off.",
};

export default async function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  const user = await getSessionUser();

  return (
    <html
      lang="en"
      className={`${inter.variable} ${jetbrainsMono.variable}`}
      suppressHydrationWarning
    >
      <body className="min-h-screen font-sans antialiased selection:bg-[#7394AC]/30">
        {user ? (
          <AuthProvider user={user}>
            <AppShell user={user}>{children}</AppShell>
          </AuthProvider>
        ) : (
          <SignInHero />
        )}
      </body>
    </html>
  );
}
