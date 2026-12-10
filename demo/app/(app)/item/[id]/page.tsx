import { OpenLink } from "../../OpenLink";

export default async function ItemPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;

  return (
    <div className="demo-page">
      <h2>Item {id}</h2>
      <p>This screen slid in from the right. The back arrow slides it out again, to the screen it was opened from.</p>
      <OpenLink href={`/item/${Number(id) + 1}`} label="Next item →" />
    </div>
  );
}
