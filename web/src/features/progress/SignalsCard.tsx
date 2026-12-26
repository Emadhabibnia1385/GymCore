import { SectionCard, StatusChip } from "@nyxon/nasim";
import { t } from "@/strings";
import type { Signal } from "./api";

const s = t.progress.signals;

/** What the rules read in the figures, the urgent first; nothing when they say nothing. */
export function SignalsCard({ signals }: { signals: Signal[] }) {
	if (signals.length === 0) return null;
	return (
		<SectionCard title={s.title} description={s.hint}>
			<ul className="flex flex-col divide-y divide-border">
				{signals.map((signal) => (
					<li key={signal.text} className="flex flex-col items-start gap-2 py-3 first:pt-0 last:pb-0 sm:flex-row sm:items-center">
						<span className="sm:w-32 sm:shrink-0"><StatusChip size="sm" tone={signal.tone} label={s.tones[signal.tone]} /></span>
						<p className="min-w-0 break-words">{signal.text}</p>
					</li>
				))}
			</ul>
		</SectionCard>
	);
}
