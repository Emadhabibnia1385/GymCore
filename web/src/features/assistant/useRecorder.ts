import { useEffect, useRef, useState } from "react";
import { hear, type Side } from "./api";

// A recording the server turns into words with the coach's Gemini key. Used instead of the browser's
// own dictation (useDictation.ts) once there is one: it works in every browser and knows the gym's names.
const LONGEST = 5 * 60_000; // as long as the server takes
const BITS = 24_000; // speech needs little: five minutes stay near one megabyte

/** `onText` gets what was said, once, after the recording ends. */
export function useRecorder({ side, onText, onError }: { side: Side; onText: (text: string) => void; onError: (reason: "blocked" | "failed", message?: string) => void }) {
	const [state, setState] = useState<"off" | "recording" | "hearing">("off");
	const current = useRef<{ recorder: MediaRecorder; isDropped: boolean } | null>(null);
	const isStarting = useRef(false);
	const isGone = useRef(false);
	const drop = () => {
		if (!current.current) return;
		current.current.isDropped = true;
		current.current.recorder.stop();
	};
	useEffect(() => {
		isGone.current = false;
		return () => { isGone.current = true; drop(); };
	}, []);

	async function start() {
		if (current.current || isStarting.current) return;
		isStarting.current = true;
		const stream = await navigator.mediaDevices.getUserMedia({ audio: true }).catch(() => null);
		isStarting.current = false;
		if (!stream) { onError("blocked"); return; }
		const end = () => { for (const track of stream.getTracks()) track.stop(); };
		if (isGone.current) { end(); return; } // the page was left while the browser asked for the microphone
		const recorder = new MediaRecorder(stream, { audioBitsPerSecond: BITS });
		const mine = { recorder, isDropped: false };
		const parts: Blob[] = [];
		const timer = setTimeout(() => recorder.stop(), LONGEST);
		recorder.ondataavailable = ({ data }) => { parts.push(data); };
		recorder.onstop = async () => {
			clearTimeout(timer);
			end();
			current.current = null;
			if (mine.isDropped) { setState("off"); return; }
			setState("hearing");
			try {
				onText((await hear(side, new Blob(parts, { type: recorder.mimeType }))).text);
			} catch (failure) {
				onError("failed", failure instanceof Error ? failure.message : undefined);
			} finally {
				setState("off");
			}
		};
		current.current = mine;
		recorder.start();
		setState("recording");
	}

	return {
		isSupported: "MediaRecorder" in window && Boolean(navigator.mediaDevices),
		isListening: state === "recording",
		isHearing: state === "hearing",
		start: () => void start(),
		stop: () => current.current?.recorder.stop(),
		drop,
	};
}
