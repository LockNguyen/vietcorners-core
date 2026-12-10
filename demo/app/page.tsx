import Link from "next/link";
import { GO_FORWARD } from "@vietcorners/core/transitions";

// Forty rows, so the canvas has something to scroll.
const ITEM_NUMBERS = Array.from({ length: 40 }, (_, index) => index + 1);

export default function HomePage() {
  return (
    <>
      {ITEM_NUMBERS.map((number) => (
        <Link key={number} href={`/item/${number}`} transitionTypes={GO_FORWARD} className="demo-row">
          Item {number}
        </Link>
      ))}
    </>
  );
}
