import { FilterChips } from "@nyxon/nasim";
import { useState } from "react";
import { tv } from "tailwind-variants";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import type { Result, Target } from "./api";
import { type Macro, type Slice, slices } from "./macros";
import { useCountUp } from "./useCountUp";

const n = t.nutrition;
const RANGE = 10; // the coach's own margin around every figure
const GAP = 1.2; // of the ring's 100, between two pieces

const arc = tv({
	base: "fill-none transition-[stroke-dasharray,stroke-dashoffset,stroke-width,opacity] duration-700 ease-out motion-reduce:transition-none",
	variants: {
		macro: { protein: "stroke-protein", carbs: "stroke-carbs", fat: "stroke-fat" },
		state: { rest: "[stroke-width:13]", on: "[stroke-width:16]", off: "opacity-25 [stroke-width:13]" },
	},
});
const card = tv({
	slots: {
		root: "relative flex w-full flex-col gap-3 overflow-hidden rounded-2xl border bg-surface p-4 ps-5 text-start outline-none transition-[border-color,opacity,translate] duration-300 focus-visible:ring-2 focus-visible:ring-accent motion-reduce:transition-none sm:hover:-translate-y-0.5",
		edge: "absolute inset-y-3 start-0 w-1 rounded-e-full",
		bar: "h-full rounded-full transition-[width] duration-700 ease-out motion-reduce:transition-none",
	},
	variants: {
		macro: { protein: { edge: "bg-protein", bar: "bg-protein" }, carbs: { edge: "bg-carbs", bar: "bg-carbs" }, fat: { edge: "bg-fat", bar: "bg-fat" } },
		state: { rest: { root: "border-border" }, on: { root: "border-foreground" }, off: { root: "border-border opacity-60" } },
	},
});

/** The day's calories as a ring and its three macros; tapping one brings it forward. */
export function MacroBoard({ result }: { result: Result }) {
	const [day, setDay] = useState<"training" | "rest">("training");
	const target = (day === "rest" && result.rest) || result.training;
	return (
		<div className="flex flex-col gap-5">
			{result.rest ? <FilterChips label={n.day} value={day} onChange={(value) => setDay(value === "rest" ? "rest" : "training")} options={[{ value: "training", label: n.training }, { value: "rest", label: n.rest }]} /> : null}
			<Board target={target} />
		</div>
	);
}

function Board({ target }: { target: Target }) {
	const [picked, setPicked] = useState<Macro | null>(null);
	const pieces = slices(target);
	const front = pieces.find((one) => one.macro === picked);
	const stateOf = (macro: Macro) => (picked === null ? "rest" : picked === macro ? "on" : "off");
	const value = useCountUp(front ? front.kcal : target.calories);
	return (
		<div className="grid grid-cols-1 items-center gap-6 md:grid-cols-[minmax(0,17rem)_minmax(0,1fr)]">
			<div className="relative mx-auto aspect-square w-full max-w-68">
				<svg viewBox="0 0 120 120" className="size-full -rotate-90" aria-hidden>
					<circle cx="60" cy="60" r="50" className="fill-none stroke-surface-secondary [stroke-width:13]" />
					{pieces.map((piece) => (
						<circle key={piece.macro} cx="60" cy="60" r="50" pathLength={100} strokeDasharray={`${Math.max(0, piece.size - GAP)} 100`} strokeDashoffset={-(piece.from + GAP / 2)} className={arc({ macro: piece.macro, state: stateOf(piece.macro) })} />
					))}
				</svg>
				<div className="absolute inset-0 flex flex-col items-center justify-center gap-1 text-center">
					<span className="text-4xl font-black tabular-nums" aria-hidden>{formatNumber(value)}</span>
					<span className="sr-only" aria-live="polite">{`${formatNumber(target.calories)} ${n.kcalDay}`}</span>
					<span className="text-sm text-muted">{front ? fill(n.fromMacro, { name: n.names[front.macro] }) : n.kcalDay}</span>
				</div>
			</div>
			<ul className="flex flex-col gap-3">
				{pieces.map((piece) => (
					<li key={piece.macro}>
						<MacroCard piece={piece} state={stateOf(piece.macro)} onPick={() => setPicked(picked === piece.macro ? null : piece.macro)} />
					</li>
				))}
			</ul>
		</div>
	);
}

function MacroCard({ piece, state, onPick }: { piece: Slice; state: "rest" | "on" | "off"; onPick: () => void }) {
	const { root, edge, bar } = card({ macro: piece.macro, state });
	const grams = useCountUp(piece.grams);
	return (
		<button type="button" aria-pressed={state === "on"} className={root()} onClick={onPick}>
			<span aria-hidden className={edge()} />
			<span className="flex items-center justify-between gap-3">
				<span className="flex flex-col">
					<span className="font-semibold">{n.names[piece.macro]}</span>
					<span className="text-xs text-muted tabular-nums">{fill(n.share, { percent: formatNumber(piece.percent), kcal: formatNumber(piece.kcal) })}</span>
				</span>
				<span className="flex flex-col items-end">
					<span className="text-2xl font-black tabular-nums" aria-hidden>{`${formatNumber(grams)} ${n.units[piece.macro]}`}</span>
					<span className="sr-only">{`${formatNumber(piece.grams)} ${n.units[piece.macro]}`}</span>
					<span className="text-xs text-muted tabular-nums">{fill(n.range, { from: formatNumber(Math.max(0, piece.grams - RANGE)), to: formatNumber(piece.grams + RANGE) })}</span>
				</span>
			</span>
			<span aria-hidden className="h-1.5 w-full overflow-hidden rounded-full bg-surface-secondary">
				<span className={`block ${bar()}`} style={{ width: `${piece.percent}%` }} />
			</span>
		</button>
	);
}
