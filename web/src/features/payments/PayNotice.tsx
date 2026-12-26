import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { useSections } from "@/features/brand";
import { formatToman } from "@/shared/format";
import { fill, t } from "@/strings";
import { myPaymentsQuery } from "./api";

const p = t.pay;

/** One line on the student's first page when there is something to pay; otherwise nothing. */
export function PayNotice() {
	const { data } = useQuery(myPaymentsQuery);
	const isShown = useSections();
	if (!data || !isShown("payments")) return null;
	// What a receipt was already sent for is not asked for again: that is how one pays twice.
	const waits = (course: number, next: boolean) => data.receipts.some((row) => row.status === "WAITING" && row.course_id === course && row.for_next === next);
	const debt = data.debts.filter((row) => !waits(row.course_id, false)).reduce((sum, row) => sum + row.left, 0);
	const next = data.next.filter((row) => !waits(row.course_id, true)).reduce((sum, row) => sum + (row.amount ?? 0), 0);
	const lines = [debt ? fill(p.homeDebt, { amount: formatToman(debt) }) : null, next ? fill(p.homeNext, { amount: formatToman(next) }) : null].filter(Boolean);
	if (lines.length === 0) {
		if (!data.receipts.some((row) => row.status === "WAITING")) return null;
		return <Link to="/payments" className="rounded-2xl border border-border bg-surface p-4 text-sm text-muted outline-none focus-visible:ring-2 focus-visible:ring-accent">{p.waiting}</Link>;
	}
	return (
		<Link to="/payments" className="flex items-center justify-between gap-3 rounded-2xl border border-accent bg-accent/10 p-4 outline-none focus-visible:ring-2 focus-visible:ring-accent">
			<span className="flex flex-col font-medium">{lines.map((line) => <span key={line}>{line}</span>)}</span>
			<span className="shrink-0 rounded-field bg-accent px-3 py-1.5 text-sm font-medium text-accent-foreground">{p.homeGo}</span>
		</Link>
	);
}
