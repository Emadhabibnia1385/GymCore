import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { EmptyState, ErrorState, PageHeader, PageSkeleton, SectionCard, StatusChip, type StatusTone } from "@nyxon/nasim";
import { BannerSlider, slidesQuery } from "@/features/banners";
import { CheckInCard } from "@/features/checkins";
import { ReferralCard } from "@/features/growth";
import { LeaveCard } from "@/features/insights";
import { PayNotice } from "@/features/payments";
import { ReportNotice } from "@/features/progress";
import { OrdersCard } from "@/features/site";
import { HabitsCard } from "@/features/habits";
import { NextClassCard } from "@/features/groupclasses";
import { HomeNotices } from "@/features/waiting";
import { CardLink } from "@/shared/CardLink";
import { formatNumber } from "@/shared/format";
import { PersonAvatar } from "@/shared/PersonAvatar";
import { fill, t } from "@/strings";
import { CourseRing } from "./CourseRing";
import { type Home, type HomeProgram, homeQuery } from "./homeApi";
import { QuickLinks } from "./QuickLinks";
import { TrainingCard } from "./TrainingCard";
import { WeightCard } from "./WeightCard";

const s = t.student;
const TONES: Record<string, StatusTone> = { PRESENT: "success", ABSENT_UNAUTHORIZED: "danger", ABSENT_ALLOWED: "info", COACH_CANCELLED: "info", HOLIDAY: "neutral", MOVED: "info" };

export function StudentHome() {
	const { data, isPending, isError, refetch } = useQuery(homeQuery);
	// Adverts never hold the page up, and never break it.
	const slides = useQuery(slidesQuery("HOME")).data ?? [];
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState as="h1" onRetry={() => void refetch()} />;
	const classes = data.active_course !== null && !data.active_course.term;

	return (
		<div className="flex flex-col gap-4">
			<div className="flex items-center gap-3">
				<PersonAvatar id={0} name={data.name} size={52} src={data.avatar ? `/api/me/avatar?v=${data.avatar}` : null} character={data.character} />
				<PageHeader title={fill(s.hello, { name: data.name })} description={data.today} />
			</div>
			<PayNotice />
			<ReportNotice />
			<HomeNotices />
			<OrdersCard />
			<CheckInCard />
			<LeaveCard />
			<div className={slides.length ? "grid grid-cols-1 gap-4 lg:grid-cols-3" : "grid grid-cols-1 gap-4 lg:grid-cols-2"}>
				{slides.length ? <div className="min-w-0 lg:col-span-2"><BannerSlider slides={slides} place="HOME" /></div> : null}
				<CourseRing data={data} />
				{slides.length ? null : <TrainingCard training={data.training} week={data.week} />}
			</div>
			<QuickLinks />
			<HabitsCard />
			<NextClassCard />
			<div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
				{slides.length ? <div className="min-w-0 lg:col-span-2"><TrainingCard training={data.training} week={data.week} /></div> : null}
				<WeightCard weight={data.weight} />
				{slides.length ? null : <div className="min-w-0 lg:col-span-2"><Programs data={data} /></div>}
			</div>
			<div className={classes && slides.length ? "grid grid-cols-1 items-start gap-4 lg:grid-cols-3" : "grid grid-cols-1 items-start gap-4 lg:grid-cols-2"}>
				{classes ? <Sessions data={data} /> : null}
				{slides.length ? <Programs data={data} /> : null}
			</div>
			<ReferralCard />
		</div>
	);
}

function Sessions({ data }: { data: Home }) {
	return (
		<>
			<SectionCard title={s.upcoming}>
				{data.upcoming.length === 0 ? <p className="text-muted">{s.noUpcoming}</p> : (
					<ul className="flex flex-col gap-2">
						{data.upcoming.slice(0, 4).map((slot, index) => (
							<Row key={slot.iso} title={slot.weekday} detail={slot.date} strong={index === 0}><span className="tabular-nums">{slot.time || "—"}</span></Row>
						))}
					</ul>
				)}
			</SectionCard>
			<SectionCard title={s.recent}>
				{data.recent.length === 0 ? <p className="text-muted">{s.noRecent}</p> : (
					<ul className="flex flex-col gap-2">
						{data.recent.slice(0, 4).map((slot) => (
							<Row key={slot.iso} title={slot.weekday} detail={slot.date}>
								<StatusChip size="sm" tone={TONES[slot.status] ?? "neutral"} label={slot.session_no ? `${slot.label} · ${fill(t.course.sessionNo, { n: formatNumber(slot.session_no) })}` : slot.label} />
							</Row>
						))}
					</ul>
				)}
			</SectionCard>
		</>
	);
}

function Row({ title, detail, strong, children }: { title: string; detail: string; strong?: boolean; children: React.ReactNode }) {
	return (
		<li className={`flex items-center justify-between gap-3 rounded-field border px-3 py-2 ${strong ? "border-accent bg-accent/10" : "border-border"}`}>
			<span className="flex flex-col">
				<span className="font-medium">{title}</span>
				<span className="text-xs text-muted tabular-nums">{detail}</span>
			</span>
			{children}
		</li>
	);
}

function Programs({ data }: { data: Home }) {
	return (
		<SectionCard title={s.library} description={fill(s.counts, { programs: formatNumber(data.programs), packages: formatNumber(data.packages) })} actions={<Link to="/programs" className="text-sm text-accent underline">{s.all}</Link>}>
			{data.latest_programs.length === 0 ? <EmptyState title={s.noPrograms} /> : (
				<ul className="flex flex-col gap-2">{data.latest_programs.map((program) => <li key={program.id}><Program program={program} /></li>)}</ul>
			)}
		</SectionCard>
	);
}

function Program({ program }: { program: HomeProgram }) {
	const body = (
		<>
			<span className="flex min-w-0 flex-col">
				<span className="truncate font-medium">{program.title}</span>
				<span className="truncate text-xs text-muted">{program.type_title}</span>
			</span>
			<span className="shrink-0 text-xs text-muted tabular-nums">{program.date}</span>
		</>
	);
	if (program.workout_id) return <CardLink to="/programs/workout/$id" params={{ id: String(program.workout_id) }}>{body}</CardLink>;
	if (program.nutrition_id) return <CardLink to="/programs/nutrition/$id" params={{ id: String(program.nutrition_id) }}>{body}</CardLink>;
	return <CardLink to="/programs">{body}</CardLink>;
}
