import { Link } from "@tanstack/react-router";
import type { Me } from "@/features/auth";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";

const s = t.subscription;
/** From this many days before the end, every page says so. */
const SOON = 5;

/** For the coach only, and only when there is something to do about the subscription. */
export function SubscriptionBanner({ panel }: { panel: Me["panel"] }) {
	if (!panel) return null;
	const { access, days_left: left } = panel;
	const isStopped = access !== "open";
	const text = access === "closed" ? s.bannerClosed : isStopped ? s.bannerReadOnly : left === null || left > SOON ? null : left < 0 ? s.bannerLate : left === 0 ? s.bannerLast : fill(s.bannerEnding, { n: formatNumber(left) });
	if (!text) return null;
	return (
		<div role="status" className={`flex flex-wrap items-center justify-center gap-x-3 px-page py-2 text-sm ${isStopped ? "bg-danger-soft text-danger-soft-foreground" : "bg-warning-soft text-warning-soft-foreground"}`}>
			<span>{text}</span>
			<Link to="/subscription" className="font-medium underline underline-offset-4">{s.bannerAction}</Link>
		</div>
	);
}
