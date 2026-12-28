"use client";

import { type ReactNode, useEffect, useRef, useState } from "react";
import { type Block, cut, restingPlace, type Screen, screenAt } from "@/lib/screens";

/** What a page is made of. Blocks inside another block belong to it. */
const BLOCK = "section, [data-block]";
/** Room above a block, so it does not stick to the edge of the window. */
const ROOM = 16;
/** A wheel sends many small events. After this long without one, it has stopped. */
const STILL_MS = 100;
const FRAME_MS = 40;
/** The bar at the bottom of a phone covers this much. */
const BAR = 88;

const TYPING = "textarea, select, input:not([type=checkbox], [type=radio], [type=range])";

function pageTop(element: HTMLElement): number {
  let top = 0;
  let step: HTMLElement | null = element;
  // Not the box on the screen, which is still moving while a page slides in.
  for (; step; step = step.offsetParent as HTMLElement | null) top += step.offsetTop;
  return top;
}

function blocksOf(page: HTMLElement): Block[] {
  return [...page.querySelectorAll<HTMLElement>(BLOCK)]
    .filter((block) => block.offsetHeight > 0 && !block.parentElement?.closest(BLOCK))
    .map((block) => ({
      top: Math.max(pageTop(block) - ROOM, 0),
      name: block.dataset.block || block.querySelector("h2, h3")?.textContent || "More",
    }));
}

const viewHeight = () =>
  window.innerHeight - (window.matchMedia("(min-width: 64rem)").matches ? 0 : BAR);

const goTo = (top: number) =>
  window.scrollTo({
    top,
    behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth",
  });

/** Pages scroll one screen at a time, like a magnet, with a dot for each. */
export function Screens({ children }: { children: ReactNode }) {
  const page = useRef<HTMLDivElement>(null);
  const [screens, setScreens] = useState<Screen[]>([]);
  const [current, setCurrent] = useState(0);
  const latest = useRef<Screen[]>([]);

  useEffect(() => {
    let frame = 0;
    const measure = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => {
        if (!page.current) return;
        const next = cut(
          blocksOf(page.current),
          viewHeight(),
          document.documentElement.scrollHeight,
        );
        if (JSON.stringify(next) === JSON.stringify(latest.current)) return;
        latest.current = next;
        setScreens(next);
        setCurrent(screenAt(next, window.scrollY));
      });
    };
    measure();
    const size = new ResizeObserver(measure);
    size.observe(page.current!);
    const content = new MutationObserver(measure);
    content.observe(page.current!, { childList: true, subtree: true });
    window.addEventListener("resize", measure);
    return () => {
      cancelAnimationFrame(frame);
      size.disconnect();
      content.disconnect();
      window.removeEventListener("resize", measure);
    };
  }, []);

  useEffect(() => {
    let timer: ReturnType<typeof setTimeout> | undefined;
    let still: ReturnType<typeof setTimeout> | undefined;
    // Where the page last stood still. A wheel event comes when the page has already moved.
    let from = window.scrollY;
    const onScroll = () => {
      setCurrent(screenAt(latest.current, window.scrollY));
      clearTimeout(still);
      still = setTimeout(() => {
        if (timer === undefined) from = window.scrollY;
      }, STILL_MS);
    };
    const onWheel = (event: WheelEvent) => {
      if (event.ctrlKey) return;
      clearTimeout(still);
      clearTimeout(timer);
      let last = window.scrollY;
      const settle = () => {
        // The browser glides on for a moment, and would undo a move made before it is done.
        if (Math.abs(window.scrollY - last) >= 1) {
          last = window.scrollY;
          timer = setTimeout(settle, FRAME_MS);
          return;
        }
        timer = undefined;
        const rest = restingPlace(latest.current, from, window.scrollY, viewHeight());
        from = window.scrollY;
        if (rest !== undefined) goTo(rest);
      };
      timer = setTimeout(() => {
        last = window.scrollY;
        timer = setTimeout(settle, FRAME_MS);
      }, STILL_MS);
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("wheel", onWheel, { passive: true });
    return () => {
      clearTimeout(timer);
      clearTimeout(still);
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("wheel", onWheel);
    };
  }, []);

  // A finger gets the magnet that is built into the browser, which knows how hard the flick was.
  useEffect(() => {
    const root = document.documentElement;
    const isTyping = () => document.activeElement?.matches(TYPING);
    const update = () =>
      root.classList.toggle("magnetic", latest.current.length > 1 && !isTyping());
    const letGo = () => {
      if (isTyping()) root.classList.remove("magnetic");
    };
    if (!isTyping()) update();
    document.addEventListener("focusin", letGo);
    // Not as soon as the typing is done. The page would jump under a finger on its way to Save.
    document.addEventListener("touchmove", update, { passive: true });
    return () => {
      root.classList.remove("magnetic");
      document.removeEventListener("focusin", letGo);
      document.removeEventListener("touchmove", update);
    };
  }, [screens]);

  return (
    <>
      <div ref={page}>{children}</div>
      {screens.length > 1 && (
        <>
          <div aria-hidden className="pointer-events-none absolute inset-x-0 top-0">
            {screens.map(({ top, end }, place) => (
              <span
                key={place}
                className="absolute w-px snap-start"
                style={{ top, height: end - top }}
              />
            ))}
          </div>
          <nav
            aria-label="Parts of this page"
            className="fixed top-1/2 right-0.5 z-10 -translate-y-1/2 max-lg:pointer-events-none max-lg:hidden lg:right-1"
          >
            <ul>
              {screens.map(({ top, name }, place) => (
                <li key={place}>
                  <button
                    type="button"
                    aria-label={place === 0 ? "Top of the page" : `Jump to part ${place + 1}`}
                    aria-current={place === current || undefined}
                    onClick={() => goTo(top)}
                    className="group relative flex size-6 items-center justify-center"
                  >
                    <span
                      className={`w-2 rounded-full transition-[height,background-color] duration-200 ease-glide ${
                        place === current
                          ? "h-5 bg-accent"
                          : "h-2 bg-line-strong/60 group-hover:bg-line-strong"
                      }`}
                    />
                    <span
                      aria-hidden
                      // Written by the style sheet, so a heading's words are on the page only once.
                      data-name={name || "Top"}
                      className="pointer-events-none absolute right-full mr-1 hidden max-w-64 truncate rounded-sm bg-night px-3 py-1.5 text-sm font-semibold whitespace-nowrap text-white group-hover:block group-focus-visible:block after:content-[attr(data-name)]"
                    />
                  </button>
                </li>
              ))}
            </ul>
          </nav>
          <div
            aria-hidden
            className="pointer-events-none fixed top-1/2 right-1 z-10 grid -translate-y-1/2 gap-1.5 lg:hidden"
          >
            {screens.map((_, place) => (
              <span
                key={place}
                className={`w-1.5 rounded-full transition-[height,background-color] duration-200 ease-glide ${
                  place === current ? "h-4 bg-accent" : "h-1.5 bg-line-strong/60"
                }`}
              />
            ))}
          </div>
        </>
      )}
    </>
  );
}
