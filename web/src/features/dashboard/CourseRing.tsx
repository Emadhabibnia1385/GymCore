import { Link } from "@tanstack/react-router";
import { useSections } from "@/features/brand";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import type { Home } from "./homeApi";
import { Ring } from "./Ring";

const h = t.home;
const s = t.student;
const button = "inline-flex min-h-11 flex-1 items-center justify-center rounded-field px-4 text-sm font-bold outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-background";

/** The student's course at a glance: what is left, the next class, and renewing when it runs out. */
export function CourseRing({ data }: { data: Home }) {
	const course = data.active_course;
	const isShown = useSections();
	if (!course) {
		return (
			<section className="flex h-full flex-col justify-center gap-4 rounded-3xl border border-border bg-surface p-5">
				<h2 className="text-xl font-bold">{s.noSubscription}</h2>
				<p className="text-sm text-muted">{s.noSubscriptionHint}</p>
				{isShown("order") ? <Link to="/order" search={{ tab: "class" }} className={`${button} flex-none bg-accent text-accent-foreground`}>{t.course.requestAction}</Link> : null}
			</section>
		);
	}
	const next = data.upcoming[0];
	const left = course.term ? Math.max(0, course.days_left ?? 0) : course.remaining;
	const total = course.term ? (course.days_total ?? 0) : course.total;
	const unit = course.term ? h.daysLeft : h.left;
	const facts: [string, string][] = course.term
		? [[t.course.start, course.start], [t.course.end, course.end ?? "—"]]
		: [
			[s.next, next ? `${next.weekday}${next.time ? ` ${next.time}` : ""}` : "—"],
			[s.rate, data.rate === null ? "—" : `${formatNumber(Math.round(data.rate))}٪`],
			[t.course.allowance, course.allowed_absence > 0 ? fill(t.course.allowanceOf, { used: formatNumber(course.absent_allowed), max: formatNumber(course.allowed_absence) }) : formatNumber(course.absent_allowed)],
		];
	return (
		<section className="flex h-full flex-col justify-between gap-4 rounded-3xl border border-border bg-surface p-5">
			<h2 className="text-lg font-bold">{course.class_title}</h2>
			<div className="flex items-center gap-5">
				<Ring left={left} total={total} unit={unit} label={`${fill(h.ring, { left: formatNumber(left), total: formatNumber(total) })} ${unit}`} />
				<dl className="flex min-w-0 flex-1 flex-col gap-3">
					{facts.map(([label, value]) => (
						<div key={label} className="flex flex-col">
							<dt className="text-xs text-muted">{label}</dt>
							<dd className="font-semibold tabular-nums">{value}</dd>
						</div>
					))}
				</dl>
			</div>
			<div className="flex flex-wrap gap-2">
				{data.renew && isShown("order") ? <Link to="/order" search={{ tab: "class" }} className={`${button} bg-accent text-accent-foreground`}>{h.renew}</Link> : null}
				<Link to="/courses/$id" params={{ id: String(course.id) }} className={`${button} border border-border hover:bg-surface-secondary`}>{course.term ? t.nav.courses : s.openCourse}</Link>
			</div>
		</section>
	);
}
