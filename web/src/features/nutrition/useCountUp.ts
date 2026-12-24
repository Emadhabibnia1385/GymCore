import { useEffect, useRef, useState } from "react";

const DURATION = 600;

/** The number on its way from what it was to what it is; at once for someone who asked for less motion. */
export function useCountUp(target: number): number {
	const [shown, setShown] = useState(target);
	const from = useRef(0); // the first time it counts from zero
	useEffect(() => {
		if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
			from.current = target;
			setShown(target);
			return;
		}
		const start = from.current;
		const began = performance.now();
		let frame = requestAnimationFrame(function step(now) {
			const part = Math.min(1, Math.max(0, now - began) / DURATION);
			from.current = Math.round(start + (target - start) * (1 - (1 - part) ** 3));
			setShown(from.current);
			if (part < 1) frame = requestAnimationFrame(step);
		});
		return () => cancelAnimationFrame(frame);
	}, [target]);
	return shown;
}
