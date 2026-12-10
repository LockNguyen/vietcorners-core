"use client";

import Link from "next/link";
import { useBackStep } from "@vietcorners/core/navigation";

// The back arrow is there on every screen the trail can go back from, and not on Home.
export function TopBar() {
  const back = useBackStep("/");

  return (
    <div className="demo-top">
      {back && (
        <Link replace scroll={false} {...back}>
          ‹ Back
        </Link>
      )}
      <h1 className="demo-title">Core demo</h1>
    </div>
  );
}
