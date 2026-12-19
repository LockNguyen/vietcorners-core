"use client";

import { usePathname, useRouter } from "next/navigation";
import { useCallback } from "react";
import { SCREEN_ID } from "../shell";
import { useBackGesture, useNavigationState } from "./NavigationProvider";
import { backTarget, directionOf, restoresScroll, slideOf } from "./rules";
import { useSwipeBack } from "./useSwipeBack";

// What to spread on the back arrow's `<Link replace scroll={false}>`.
export type BackStep = {
  href: string;
  transitionTypes: string[] | undefined;
  onClick: () => void;
};

// For the top bar. Returns undefined when there is no way back (Home). Otherwise what to spread on
// `<Link replace scroll={false}>`: `scroll={false}` so the screen behind keeps where it was left.
// It also turns on the swipe back and the phone's own back for this screen.
// `backHref` is where a screen opened cold (from a notification) goes back to.
export function useBackStep(backHref?: string): BackStep | undefined {
  const pathname = usePathname();
  const router = useRouter();
  const { screens, trail, stepBack, leaveGuard } = useNavigationState();
  const href = backTarget(screens, pathname, backHref, trail);
  const transitionTypes = href ? slideOf(directionOf(screens, pathname, href, "back")) : undefined;

  // `alreadySlid`: a swipe has already carried this screen off (useSwipeBack), so the change must not slide again.
  const goBack = useCallback(
    (alreadySlid: boolean) => {
      if (!href) return;
      stepBack(href);
      router.replace(href, { transitionTypes: alreadySlid ? undefined : transitionTypes, scroll: false });
    },
    [href, transitionTypes, stepBack, router],
  );
  useSwipeBack(href ? goBack : undefined, href, SCREEN_ID, leaveGuard);
  // The phone's own back takes the same step; on Home, none.
  const phoneBack = useCallback(() => goBack(false), [goBack]);
  useBackGesture(href ? phoneBack : null);

  if (!href) return undefined;
  return { href, transitionTypes, onClick: () => stepBack(href) };
}

// For each bottom-bar link: spread on `<Link replace>`. A tab does not move between main screens, and lands where
// it was left only for the tab the trail started from.
export function useTabStep(href: string) {
  const pathname = usePathname();
  const { screens, trail, restoreOnArrival } = useNavigationState();
  const restores = restoresScroll("tab", href, trail);
  return {
    transitionTypes: slideOf(directionOf(screens, pathname, href, "tab")),
    scroll: !restores,
    onClick: () => {
      if (restores) restoreOnArrival(href);
    },
  };
}

// For any other link on a screen: it moves forward, or not at all to the same screen.
export function useOpenStep(href: string) {
  const pathname = usePathname();
  const { screens } = useNavigationState();
  return { transitionTypes: slideOf(directionOf(screens, pathname, href, "open")) };
}
