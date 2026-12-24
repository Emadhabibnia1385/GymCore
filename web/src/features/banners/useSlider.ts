import { useCallback, useEffect, useRef, useState } from "react";

const EVERY = 6000;
const calm = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/** A scroll-snap track that also moves by itself, until the visitor pauses, points at it or asks for less motion. */
export function useSlider(count: number) {
	const track = useRef<HTMLUListElement>(null);
	const [index, setIndex] = useState(0);
	const [playing, setPlaying] = useState(() => !calm());
	const [held, setHeld] = useState(false);

	// Distances, not offsets: the same sum works in both directions of writing.
	const goTo = useCallback((next: number) => {
		const slide = track.current?.children[next];
		if (!track.current || !slide) return;
		const left = slide.getBoundingClientRect().left - track.current.getBoundingClientRect().left;
		track.current.scrollBy({ left, behavior: calm() ? "auto" : "smooth" });
	}, []);

	const onScroll = () => {
		const box = track.current;
		if (box?.clientWidth) setIndex(Math.min(count - 1, Math.round(Math.abs(box.scrollLeft) / box.clientWidth)));
	};

	useEffect(() => {
		if (!playing || held || count < 2) return;
		const timer = setInterval(() => { if (!document.hidden) goTo((index + 1) % count); }, EVERY);
		return () => clearInterval(timer);
	}, [playing, held, count, index, goTo]);

	return { track, index, goTo, onScroll, playing, setPlaying, setHeld };
}
