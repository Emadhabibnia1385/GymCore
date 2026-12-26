import { useEffect, useRef, useState } from "react";

// Persian dictation with the browser's own speech recognition (Chrome, Edge, Safari). The browser
// turns the voice into words, in Chrome through Google's service; the panel only gets the words.
type Heard = { results: ArrayLike<ArrayLike<{ transcript: string }>> };
type Recognizer = {
	lang: string;
	continuous: boolean;
	interimResults: boolean;
	onresult: ((event: Heard) => void) | null;
	onerror: ((event: { error: string }) => void) | null;
	onend: (() => void) | null;
	start(): void;
	stop(): void;
	abort(): void;
};
type Speech = { SpeechRecognition?: new () => Recognizer; webkitSpeechRecognition?: new () => Recognizer };

const recognizer = () => {
	const speech = window as unknown as Speech;
	return speech.SpeechRecognition ?? speech.webkitSpeechRecognition;
};

/** `onText` gets everything heard since the start, again and again as it becomes clearer. */
export function useDictation({ onText, onError }: { onText: (text: string) => void; onError: (reason: "blocked" | "failed") => void }) {
	const [isListening, setListening] = useState(false);
	const current = useRef<Recognizer | null>(null);
	useEffect(() => () => current.current?.abort(), []);
	return {
		isSupported: recognizer() !== undefined,
		isListening,
		start() {
			const Recognition = recognizer();
			if (!Recognition || current.current) return;
			const heard = new Recognition();
			heard.lang = "fa-IR";
			heard.continuous = true;
			heard.interimResults = true;
			heard.onresult = ({ results }) => onText(Array.from(results, (result) => result[0]?.transcript.trim()).filter(Boolean).join(" "));
			heard.onerror = ({ error }) => {
				if (error === "no-speech" || error === "aborted") return;
				onError(error === "not-allowed" || error === "service-not-allowed" ? "blocked" : "failed");
			};
			heard.onend = () => { current.current = null; setListening(false); };
			current.current = heard;
			try {
				heard.start();
				setListening(true);
			} catch {
				current.current = null;
				onError("failed");
			}
		},
		stop: () => current.current?.stop(),
		/** Sent: what is still being heard belongs to no message. */
		drop: () => { if (current.current) { current.current.onresult = null; current.current.abort(); } },
	};
}
