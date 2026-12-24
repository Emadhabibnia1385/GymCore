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
	const debt = data.debts.reduce((sum, row) => sum + row.left, 0);
	const next = data.next.reduce((sum, row) => sum + (row.amount ?? 0), 0);
	const lines = [debt ? fill(p.homeDebt, { amount: formatToman(debt) }) : null, next ? fill(p.homeNext, { amount: formatToman(next) }) : null].filter(Boolean);
	if (lines.length === 0) return null;
	return (
		<Link to="/payments" className="flex items-center justify-between gap-3 rounded-2xl border border-accent bg-accent/10 p-4 outline-none focus-visible:ring-2 focus-visible:ring-accent">
			<span className="flex flex-col font-medium">{lines.map((line) => <span key={line}>{line}</span>)}</span>
			<span className="shrink-0 rounded-field bg-accent px-3 py-1.5 text-sm font-medium text-accent-foreground">{p.homeGo}</span>
		</Link>
	);
}
