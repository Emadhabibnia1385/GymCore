// The coach's square S, as in the PDF sheets (app/services/workout_pdf.py). Decorative: the wordmark carries the name.
const BLOCKS = [[0, 0, 1920, 600], [0, 600, 600, 60], [0, 660, 1920, 600], [1320, 1260, 600, 60], [0, 1320, 1920, 600]] as const;

export function SarmadIcon({ className }: { className?: string }) {
	return (
		<svg viewBox="0 0 1920 1920" aria-hidden fill="currentColor" shapeRendering="crispEdges" className={className}>
			{BLOCKS.map(([x, y, width, height]) => <rect key={`${x}-${y}`} x={x} y={y} width={width} height={height} />)}
		</svg>
	);
}
