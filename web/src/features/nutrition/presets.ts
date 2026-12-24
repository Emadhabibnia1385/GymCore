import type { Rules } from "./api";

/** Published equations a coach can start his own from. */
export const PRESETS: Record<"mifflin" | "harris" | "katch", Pick<Rules["formula"], "male" | "female" | "lean_bmr">> = {
	mifflin: { male: { weight: 10, height: 6.25, age: -5, base: 5 }, female: { weight: 10, height: 6.25, age: -5, base: -161 }, lean_bmr: false },
	// Roza and Shizgal's 1984 revision.
	harris: { male: { weight: 13.397, height: 4.799, age: -5.677, base: 88.362 }, female: { weight: 9.247, height: 3.098, age: -4.33, base: 447.593 }, lean_bmr: false },
	katch: { male: { weight: 21.6, height: 0, age: 0, base: 370 }, female: { weight: 21.6, height: 0, age: 0, base: 370 }, lean_bmr: true },
};
