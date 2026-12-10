import { NotificationsBanner } from "@vietcorners/core/onboarding";
import { Row } from "./Row";

// Forty rows, so the canvas has something to scroll.
const ITEM_NUMBERS = Array.from({ length: 40 }, (_, index) => index + 1);

export default function HomePage() {
  return (
    <>
      <NotificationsBanner />
      {ITEM_NUMBERS.map((number) => (
        <Row key={number} href={`/item/${number}`} label={`Item ${number}`} />
      ))}
    </>
  );
}
