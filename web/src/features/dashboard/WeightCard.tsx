import { Link } from "@tanstack/react-router";
import { SectionCard, Sparkline } from "@nyxon/nasim";
import { useSections } from "@/features/brand";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import type { Weight } from "./homeApi";

const h = t.home;

function changeText(change: number): string {
	if (change === 0) return h.weightSame;
	return fill(change < 0 ? h.weightDown : h.weightUp, { n: formatNumber(Math.abs(change)) });
}

/** The latest weight and its line. No green or red: losing is not every student's goal. */
export function WeightCard({ weight }: { weight: Weight | null }) {
	const isShown = useSections();
	return (
		<SectionCard title={h.weight} className="h-full" actions={isShown("progress") ? <Link to="/progress" className="text-sm text-accent underline">{h.openProgress}</Link> : undefined}>
			{weight ? (
				<div className="flex h-full flex-col justify-between gap-3">
					<div className="flex flex-col gap-1">
						<p className="text-3xl font-black tabular-nums">{fill(h.kilo, { n: formatNumber(weight.latest) })}</p>
						<p className="text-sm text-muted">{weight.change === null ? fill(h.weightOn, { date: weight.date }) : changeText(weight.change)}</p>
					</div>
					{weight.points.length > 1 ? <Sparkline className="h-24" data={weight.points} summary={fill(h.weightChart, { from: formatNumber(weight.points[0] ?? 0), to: formatNumber(weight.latest) })} /> : null}
				</div>
			) : <p className="text-muted">{h.noWeight}</p>}
		</SectionCard>
	);
}
