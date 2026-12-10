"use client";

import Link from "next/link";
import { useTabStep } from "@vietcorners/core/navigation";

function Tab({ href, label }: { href: string; label: string }) {
  return (
    <Link replace href={href} {...useTabStep(href)}>
      {label}
    </Link>
  );
}

export function Tabs() {
  return (
    <div className="demo-tabs">
      <Tab href="/" label="Home" />
      <Tab href="/settings" label="Settings" />
    </div>
  );
}
