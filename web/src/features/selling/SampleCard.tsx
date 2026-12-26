import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { type PageBase, type Sample, sampleUrl } from "./api";

const c = t.coachPage;

/** A before-and-after, drawn the same for the athlete who is asked and for strangers. */
export function SampleCard({ sample, base }: { sample: Sample; base: PageBase }) {
	const weights = { before: sample.weight_before, after: sample.weight_after };
	return (
		<figure className="flex flex-col gap-3">
			<div className="grid grid-cols-2 gap-2">
				{(["before", "after"] as const).map((side) => (
					<div key={side} className="flex flex-col gap-1">
						{sample.photos ? <img src={sampleUrl(base, sample.id, side)} alt={fill(c.photoOf, { side: c[side], name: sample.name })} loading="lazy" className="aspect-3/4 w-full rounded-field bg-surface-secondary object-cover" /> : null}
						<span className="text-center text-sm text-muted">{c[side]}{weights[side] === null ? "" : ` · ${fill(c.kilo, { n: formatNumber(weights[side]) })}`}</span>
					</div>
				))}
			</div>
			<figcaption className="flex flex-col gap-1">
				<span className="font-medium">{sample.name} · {fill(c.inDays, { n: formatNumber(sample.days) })}</span>
				<span className="text-sm">{sample.caption}</span>
			</figcaption>
		</figure>
	);
}
