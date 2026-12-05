import type { Metadata, Viewport } from "next";
import Link from "next/link";
import "./globals.css";

export const metadata: Metadata = {
  title: "FieldSource",
  description: "AFL Fantasy Draft rankings: redraft, keeper, weekly projections and a trade calculator.",
};
export const viewport: Viewport = { width: "device-width", initialScale: 1 };

const NAV = [
  ["/weekly", "Weekly"],
  ["/redraft", "Redraft"],
  ["/keeper", "Keeper"],
  ["/trade", "Trade"],
];

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <header className="top">
          <Link href="/" className="brand">FieldSource</Link>
          <nav>
            {NAV.map(([href, label]) => <Link key={href} href={href}>{label}</Link>)}
          </nav>
        </header>
        <main>{children}</main>
        <footer>Standard AFL Fantasy scoring · 10 teams · 5 DEF, 7 MID, 1 RUC, 5 FWD</footer>
      </body>
    </html>
  );
}
