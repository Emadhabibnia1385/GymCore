import { tv } from "tailwind-variants";

// The coach's own wordmark: x, y, width, height of its blocks. The PDF sheets draw the same ones
// (app/services/workout_pdf.py).
const BLOCKS = [
	[0, 0, 324, 101], [0, 101, 101, 11], [0, 111, 324, 101], [223, 212, 101, 11], [0, 223, 324, 101],
	[335, 111, 324, 101], [335, 212, 101, 11], [335, 223, 213, 101], [558, 212, 101, 112],
	[670, 111, 324, 101], [670, 212, 101, 112],
	[1005, 111, 324, 101], [1005, 212, 101, 112], [1117, 212, 101, 112], [1228, 212, 101, 112],
	[1340, 111, 324, 101], [1340, 212, 101, 11], [1340, 223, 213, 101], [1563, 212, 101, 112],
	[1898, 0, 101, 111], [1675, 111, 324, 101], [1675, 212, 101, 11], [1675, 223, 324, 101],
] as const;

const mark = tv({
	base: "w-auto max-w-full",
	variants: {
		size: { menu: "h-5", hero: "h-11", poster: "h-9 self-start lg:h-16" },
		tone: { accent: "text-accent", onAccent: "text-accent-foreground" },
	},
	defaultVariants: { tone: "accent" },
});

export function SarmadWordmark({ size, tone, name }: { size: "menu" | "hero" | "poster"; tone?: "accent" | "onAccent"; name: string }) {
	return (
		<svg viewBox="0 0 2000 324" role="img" aria-label={name} fill="currentColor" shapeRendering="crispEdges" className={mark({ size, tone })}>
			{BLOCKS.map(([x, y, width, height]) => <rect key={`${x}-${y}`} x={x} y={y} width={width} height={height} />)}
		</svg>
	);
}
