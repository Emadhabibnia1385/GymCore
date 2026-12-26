import { NumberField, SectionCard, StatCard, TrendChip } from "@nyxon/nasim";
import { useState } from "react";
import { formatNumber, formatToman } from "@/shared/format";
import { fill, t } from "@/strings";
import type { Base } from "./api";
import { simulate } from "./simulate";

const p = t.insights.pricing;

/** What a month would look like after a change of price, and how many may leave before it hurts. */
export function Simulator({ base }: { base: Base }) {
	const [price, setPrice] = useState<number | undefined>(10);
	const [leave, setLeave] = useState<number | undefined>(5);
	const after = simulate(base, price ?? 0, leave ?? 0);
	return (
		<SectionCard title={p.simTitle} description={fill(p.simHint, { months: formatNumber(base.months) })}>
			<div className="flex flex-col gap-4">
				<div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
					<NumberField label={p.simPrice} value={price} onChange={setPrice} minValue={-90} maxValue={300} step={1} reportWhileTyping />
					<NumberField label={p.simLeave} value={leave} onChange={setLeave} minValue={0} maxValue={100} step={1} reportWhileTyping />
				</div>
				<div className="grid grid-cols-1 gap-3 sm:grid-cols-2" aria-live="polite">
					<StatCard label={p.simIncome} value={formatToman(after.income)} hint={fill(p.simNow, { amount: formatToman(base.income) })} trend={base.income > 0 ? <TrendChip change={(after.income - base.income) / base.income} /> : undefined} />
					<StatCard label={p.simNet} value={formatToman(after.net)} hint={fill(p.simNow, { amount: formatToman(base.net) })} trend={base.net > 0 ? <TrendChip change={(after.net - base.net) / base.net} /> : undefined} />
				</div>
				{after.even > 0 ? <p className="text-sm text-muted">{fill(p.simEven, { n: formatNumber(after.even) })}</p> : null}
			</div>
		</SectionCard>
	);
}
