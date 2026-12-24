import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Button, SectionCard, StatusChip } from "@nyxon/nasim";
import { useState } from "react";
import { formatNumber, formatToman } from "@/shared/format";
import { fill, t } from "@/strings";
import { type Ending, endingQuery } from "./api";
import { NextPriceSheet, type PriceTarget } from "./NextPriceSheet";

const p = t.pay;
const left = (row: Ending) => (row.days_left === null ? fill(p.sessionsLeft, { n: formatNumber(row.remaining ?? 0) }) : row.days_left <= 0 ? p.lastDay : fill(p.daysLeft, { n: formatNumber(row.days_left) }));

/** Courses near their end: agree on the next period's price before they are over. */
export function EndingList() {
	const { data } = useQuery(endingQuery);
	const [target, setTarget] = useState<PriceTarget | null>(null);
	if (!data?.length) return null;
	return (
		<SectionCard title={p.ending} description={p.endingHint}>
			<ul className="flex flex-col gap-3">
				{data.map((row) => (
					<li key={row.course_id} className="flex flex-wrap items-center justify-between gap-3 rounded-field border border-border p-4">
						<span className="flex min-w-0 flex-col">
							<Link to="/courses/$id" params={{ id: String(row.course_id) }} className="font-medium underline-offset-4 hover:underline">{row.student}</Link>
							<span className="text-sm text-muted">{row.class_title} · {left(row)}</span>
							<span className="text-sm text-muted">{fill(p.nowPrice, { amount: formatToman(row.tuition + row.gym_fee) })}</span>
						</span>
						<span className="flex flex-wrap items-center gap-2">
							<StatusChip size="sm" tone={row.next_tuition === null ? "warning" : "success"} label={row.next_tuition === null ? p.noPrice : fill(p.nextPrice, { amount: formatToman(row.next_tuition + (row.next_gym_fee ?? 0)) })} />
							<Button size="sm" variant={row.next_tuition === null ? "primary" : "secondary"} aria-label={`${p.setPrice} ${row.student}`} onPress={() => setTarget({ courseId: row.course_id, name: row.student, tuition: row.next_tuition ?? row.tuition, gymFee: row.next_gym_fee ?? row.gym_fee, term: row.days_left !== null })}>{p.setPrice}</Button>
						</span>
					</li>
				))}
			</ul>
			<NextPriceSheet target={target} onClose={() => setTarget(null)} />
		</SectionCard>
	);
}
