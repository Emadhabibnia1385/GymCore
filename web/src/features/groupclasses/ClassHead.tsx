import { StatusChip } from "@nyxon/nasim";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import type { GroupClass, MyClass } from "./api";

const g = t.groupClasses;

/** What, when, where and how full: the same for the coach and the athletes. */
export function ClassHead({ row }: { row: GroupClass | MyClass }) {
	const free = row.capacity - row.booked;
	return (
		<div className="flex min-w-0 flex-col gap-1">
			<span className="flex flex-wrap items-center gap-2">
				<h3 className="text-lg font-semibold">{row.title}</h3>
				{row.cancelled ? <StatusChip size="sm" tone="danger" label={g.cancelled} /> : row.started ? <StatusChip size="sm" tone="neutral" label={g.started} /> : <StatusChip size="sm" tone={free > 0 ? "success" : "warning"} label={free > 0 ? fill(g.free, { n: formatNumber(free) }) : g.full} />}
			</span>
			<span className="text-sm">{fill(g.when, { weekday: row.weekday, date: row.date })}</span>
			<span className="text-sm text-muted">{fill(g.time, { start: digits(row.start), minutes: formatNumber(row.minutes) })}{row.place ? ` · ${row.place}` : ""}</span>
			{row.waiting ? <span className="text-sm text-muted">{fill(g.queueLength, { n: formatNumber(row.waiting) })}</span> : null}
			{row.note ? <p className="whitespace-pre-line text-sm text-muted">{row.note}</p> : null}
		</div>
	);
}

export const digits = (text: string) => text.replace(/\d/g, (digit) => "۰۱۲۳۴۵۶۷۸۹".charAt(Number(digit)));
