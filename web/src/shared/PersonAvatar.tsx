import { useState } from "react";
import { TINT, tintStyle } from "@/shared/personColor";

/** A person's photo; without one the athlete drawn for them, and their initial on their own colour when there is neither. */
export function PersonAvatar({ id, name, src, character, size = 40 }: { id: number; name: string; src?: string | null; character?: string | null; size?: number }) {
	const [failed, setFailed] = useState<string | null>(null);
	const box = { width: size, height: size };
	const picture = [src, character].find((url) => url && url !== failed);
	if (picture) return <img src={picture} alt="" aria-hidden onError={() => setFailed(picture)} style={box} className="shrink-0 rounded-full object-cover" />;
	return (
		<span aria-hidden style={{ ...tintStyle(id), ...box, fontSize: size * 0.42 }} className={`flex shrink-0 items-center justify-center rounded-full font-bold ${TINT}`}>
			{name.trim().charAt(0)}
		</span>
	);
}
