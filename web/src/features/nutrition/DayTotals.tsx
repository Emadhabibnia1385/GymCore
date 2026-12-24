import { tv } from "tailwind-variants";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import type { Target } from "./api";
import { MACROS } from "./macros";
import type { Sums } from "./week";

const n = t.nutrition;
const meter = tv({ base: "block h-full rounded-full transition-[width] duration-500 ease-out motion-reduce:transition-none", variants: { figure: { calories: "bg-accent", protein: "bg-protein", carbs: "bg-carbs", fat: "bg-fat" } } });

/** What the day holds beside what it should hold. */
export function DayTotals({ sums, target }: { sums: Sums; target: Target }) {
	const figures = [{ key: "calories" as const, value: sums.kcal }, ...MACROS.map((key) => ({ key, value: sums[key] }))];
	return (
		<dl className="grid grid-cols-2 gap-x-5 gap-y-3 lg:grid-cols-4">
			{figures.map(({ key, value }) => (
				<div key={key} className="flex flex-col gap-1.5">
					<dt className="text-xs text-muted">{n.names[key]}</dt>
					<dd className="flex flex-col gap-1.5">
						<span className="flex flex-wrap items-baseline gap-x-1.5 tabular-nums"><strong className="text-lg">{formatNumber(Math.round(value))}</strong><span className="text-xs text-muted">{fill(n.week.of, { n: formatNumber(target[key]), unit: n.units[key] })}</span></span>
						<span aria-hidden className="h-1.5 overflow-hidden rounded-full bg-surface-secondary"><span className={meter({ figure: key })} style={{ width: `${Math.min(100, (value / (target[key] || 1)) * 100)}%` }} /></span>
					</dd>
				</div>
			))}
		</dl>
	);
}
