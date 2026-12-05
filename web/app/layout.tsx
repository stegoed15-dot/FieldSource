import type { Metadata, Viewport } from "next";
import Link from "next/link";
import "@fontsource/barlow-condensed/latin-700.css";
import "@fontsource/barlow-condensed/latin-800.css";
import "./globals.css";
import { LogoMark, Wordmark } from "@/components/Logo";
import Nav from "@/components/Nav";
import ThemeToggle, { THEME_SCRIPT } from "@/components/ThemeToggle";

export const metadata: Metadata = {
  title: "FieldSource",
  description: "AFL Fantasy Draft rankings: redraft, keeper, weekly projections and a trade calculator.",
};
export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#0B4D33",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }} />
      </head>
      <body>
        <header className="top">
          <div className="top-inner">
            <Link href="/" className="brand" aria-label="FieldSource home">
              <LogoMark />
              <Wordmark />
            </Link>
            <Nav />
            <ThemeToggle />
          </div>
        </header>
        <main>{children}</main>
        <footer>Standard AFL Fantasy scoring · 10 teams · 5 DEF, 7 MID, 1 RUC, 5 FWD</footer>
      </body>
    </html>
  );
}
