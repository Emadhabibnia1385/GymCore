import { useEffect, useRef, useState } from "react";

const KEY = "gymcore-rest";
const read = () => Number(localStorage.getItem(KEY)) || 0;

/** The rest between sets, kept as the moment it ends: a locked phone or a closed tab loses nothing. */
export function useRest() {
	const [end, setEnd] = useState(read);
	const [now, setNow] = useState(() => Date.now());
	const sound = useRef<AudioContext | null>(null);
	const left = Math.ceil((end - now) / 1000);
	const isOn = end > 0 && left > -20; // after the end it says «next set» for a while

	useEffect(() => {
		if (!isOn) return;
		const timer = setInterval(() => setNow(Date.now()), 250);
		return () => clearInterval(timer);
	}, [isOn]);
	const isOver = left <= 0;
	const wasRunning = useRef(false);
	useEffect(() => {
		if (isOn && isOver && wasRunning.current) {
			navigator.vibrate?.([200, 100, 200]);
			beep(sound.current);
		}
		wasRunning.current = isOn && !isOver;
	}, [isOn, isOver]);

	const set = (moment: number) => {
		try { localStorage.setItem(KEY, String(moment)); } catch { /* it still counts on this screen */ }
		setNow(Date.now());
		setEnd(moment);
	};
	return {
		isOn, isOver, left: Math.max(0, left),
		start: (seconds: number) => {
			sound.current ??= typeof AudioContext === "undefined" ? null : new AudioContext(); // a phone allows sound only from a press
			set(Date.now() + seconds * 1000);
		},
		add: (seconds: number) => set(Math.max(Date.now(), end) + seconds * 1000),
		stop: () => set(0),
	};
}

function beep(context: AudioContext | null) {
	if (!context) return;
	const [tone, volume] = [context.createOscillator(), context.createGain()];
	tone.frequency.value = 880;
	volume.gain.value = 0.2;
	tone.connect(volume).connect(context.destination);
	tone.start();
	tone.stop(context.currentTime + 0.35);
}

/** The screen stays on while a workout is open; the phone drops it when the page is hidden. */
export function useAwake() {
	useEffect(() => {
		let lock: WakeLockSentinel | undefined;
		const ask = () => {
			if (document.visibilityState === "visible") void navigator.wakeLock?.request("screen").then((got) => { lock = got; }, () => undefined);
		};
		ask();
		document.addEventListener("visibilitychange", ask);
		return () => {
			document.removeEventListener("visibilitychange", ask);
			void lock?.release();
		};
	}, []);
}
