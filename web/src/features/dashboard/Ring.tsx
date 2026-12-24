const RADIUS = 52;
const AROUND = 2 * Math.PI * RADIUS;

/** What is left of a course as a ring that empties, with the figure in its middle. */
export function Ring({ left, total, unit, label }: { left: number; total: number; unit: string; label: string }) {
	const share = total > 0 ? Math.min(1, Math.max(0, left / total)) : 0;
	return (
		<div role="img" aria-label={label} className="relative size-36 shrink-0 lg:size-40">
			<svg viewBox="0 0 120 120" aria-hidden className="size-full -rotate-90">
				<circle cx="60" cy="60" r={RADIUS} fill="none" strokeWidth="11" className="stroke-surface-tertiary" />
				{share > 0 ? <circle cx="60" cy="60" r={RADIUS} fill="none" strokeWidth="11" strokeLinecap="round" strokeDasharray={AROUND} strokeDashoffset={AROUND * (1 - share)} className="stroke-accent transition-[stroke-dashoffset] duration-700 motion-reduce:transition-none" /> : null}
			</svg>
			<span aria-hidden className="absolute inset-0 flex flex-col items-center justify-center">
				<span className="text-4xl font-black leading-none tabular-nums">{new Intl.NumberFormat("fa-IR").format(left)}</span>
				<span className="mt-1 text-xs text-muted">{unit}</span>
			</span>
		</div>
	);
}
