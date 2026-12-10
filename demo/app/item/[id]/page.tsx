import Link from "next/link";
import { GO_BACK } from "@vietcorners/core/transitions";

export default async function ItemPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;

  return (
    <div className="demo-page">
      <Link href="/" transitionTypes={GO_BACK}>
        Back
      </Link>
      <h2>Item {id}</h2>
      <p>This screen slid in from the right. Back slides it out again.</p>
    </div>
  );
}
