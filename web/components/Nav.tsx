"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const NAV: [string, string, string][] = [
  ["/weekly", "Weekly", "M4 5h16v15H4zM4 9h16M9 3v4M15 3v4"],
  ["/redraft", "Redraft", "M5 19V11M12 19V5M19 19v-6"],
  ["/keeper", "Keeper", "M12 3l2.6 5.4 5.9.8-4.3 4.1 1 5.9L12 16.4 6.8 19.2l1-5.9L3.5 9.2l5.9-.8z"],
  ["/trade", "Trade", "M4 8h14l-4-4M20 16H6l4 4"],
];

export default function Nav() {
  const path = usePathname();
  return (
    <nav className="nav">
      {NAV.map(([href, label, d]) => (
        <Link key={href} href={href} className={path.startsWith(href) ? "active" : ""}>
          <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true">
            <path d={d} fill="none" stroke="currentColor" strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />
          </svg>
          <span>{label}</span>
        </Link>
      ))}
    </nav>
  );
}
