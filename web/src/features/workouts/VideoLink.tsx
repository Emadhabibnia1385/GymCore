import { fill, t } from "@/strings";
import { videoUrl } from "./video";

/** An exercise's name that opens its how-to videos on YouTube. */
export function VideoLink({ name }: { name: string }) {
	return (
		<a href={videoUrl(name)} target="_blank" rel="noopener noreferrer" dir="auto" aria-label={fill(t.workouts.video, { name })} className="inline-flex min-w-0 max-w-full items-center gap-2 rounded-field py-1 font-semibold outline-none hover:underline focus-visible:ring-2 focus-visible:ring-accent">
			<span className="min-w-0">{name}</span>
			<svg viewBox="0 0 20 14" aria-hidden className="h-3.5 w-5 shrink-0">
				<rect width="20" height="14" rx="4" className="fill-accent" />
				<path d="M8 4v6l5-3z" className="fill-accent-foreground" />
			</svg>
		</a>
	);
}
