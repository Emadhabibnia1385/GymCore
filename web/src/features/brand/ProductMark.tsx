/** GymCore's dumbbell, until the product has a logo of its own: this file, app/services/pdf_sheet.py and public/icons are
 * the only places that draw it. Decorative: the name stands beside it. */
export function ProductMark({ className }: { className?: string }) {
	return (
		<svg viewBox="0 0 320 160" aria-hidden fill="currentColor" className={className}>
			<rect width="48" height="160" rx="14" />
			<rect x="272" width="48" height="160" rx="14" />
			<rect x="56" y="32" width="36" height="96" rx="12" />
			<rect x="228" y="32" width="36" height="96" rx="12" />
			<rect x="92" y="68" width="136" height="24" rx="12" />
		</svg>
	);
}
