"use client";

import Link from "next/link";
import { useOpenStep } from "@vietcorners/core/navigation";

export function OpenLink({ href, label }: { href: string; label: string }) {
  return (
    <Link replace href={href} {...useOpenStep(href)}>
      {label}
    </Link>
  );
}
