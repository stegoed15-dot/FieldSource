"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";

/** Goes back to the list he came from, or to the redraft rankings when opened directly. */
export default function BackLink() {
  const router = useRouter();
  return (
    <Link href="/redraft" className="back" onClick={(e) => {
      if (window.history.length > 1 && sessionStorage.getItem("fs-from-list") === "1") {
        e.preventDefault();
        sessionStorage.removeItem("fs-from-list");
        router.back();
      }
    }}>‹ Back to rankings</Link>
  );
}
