"use client";

import Link from "next/link";
import { useOpenStep } from "@vietcorners/core/navigation";

export function Row({ href, label }: { href: string; label: string }) {
  return (
    <Link replace href={href} {...useOpenStep(href)} className="demo-row">
      {label}
    </Link>
  );
}
