import { addTransitionType, startTransition } from "react";

// The two directions a screen can move, as React transition types. Pass them as `transitionTypes` on a `<Link>`
// or to `router.push/replace`. A navigation with neither (a tab switch, a refresh) changes the screen without moving.
//
//   <Link href="/item/1" transitionTypes={GO_FORWARD}>   the new screen comes in from the right
//   <Link href="/" transitionTypes={GO_BACK}>            this screen leaves to the right
export const GO_FORWARD = ["go-forward"];
export const GO_BACK = ["go-back"];

// The same slide for a change that is not a route change (a step inside one screen): the change runs as a
// transition carrying the types, which is what `ScreenTransition` listens to.
//
//   slide(GO_FORWARD, () => setStep("name"))
export function slide(types: string[], change: () => void) {
  startTransition(() => {
    types.forEach(addTransitionType);
    change();
  });
}
