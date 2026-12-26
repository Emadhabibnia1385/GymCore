import { useQuery } from "@tanstack/react-query";
import { EmptyState, ErrorState, PageHeader, PageSkeleton, ResultState, SectionCard, StatusChip } from "@nyxon/nasim";
import { CardLink } from "@/shared/CardLink";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { type LoggedSet, myTrainingQuery, myTrainingsQuery, type Totals, type Training, trainingsOfQuery } from "./api";
import { setText } from "./figures";

const r = t.training;

/** One finished workout; `fresh`, right after it was finished, says how it went. */
export function TrainingPage({ id, fresh }: { id: number; fresh: boolean }) {
	const { data, isPending, isError, refetch } = useQuery(myTrainingQuery(id));
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState as="h1" onRetry={() => void refetch()} />;
	const { totals } = data;
	const facts = [
		{ label: r.minutes, value: fill(r.minutesOf, { n: formatNumber(totals.minutes) }), numeric: true },
		{ label: r.moves, value: formatNumber(totals.exercises), numeric: true },
		{ label: r.setCount, value: formatNumber(totals.sets), numeric: true },
		totals.volume > 0 && { label: r.volumeLabel, value: fill(r.kilos, { n: formatNumber(Math.round(totals.volume)) }), numeric: true },
		data.effort !== null && { label: r.effortLabel, value: fill(r.effortOf, { n: formatNumber(data.effort) }), numeric: true },
	];
	return (
		<div className="flex flex-col gap-4">
			{fresh ? null : <PageHeader title={data.title} description={data.date} backHref="/programs" />}
			{fresh ? (
				<SectionCard title={data.title}>
					<ResultState as="h1" status="success" title={totals.records ? fill(r.greatRecords, { n: formatNumber(totals.records) }) : r.great} details={facts} action={{ label: r.home, href: "/" }} secondaryAction={{ label: r.backToProgram, href: "/programs" }} />
				</SectionCard>
			) : null}
			<SectionCard title={fill(r.summary, words(totals))}><Moves sets={data.sets} />{data.note ? <p className="mt-4 whitespace-pre-line text-sm text-muted">{data.note}</p> : null}</SectionCard>
		</div>
	);
}

const words = (totals: Totals) => ({ sets: formatNumber(totals.sets), minutes: formatNumber(totals.minutes), volume: formatNumber(Math.round(totals.volume)) });

function Moves({ sets }: { sets: LoggedSet[] }) {
	const names = [...new Set(sets.map((set) => set.name))];
	return (
		<ul className="flex flex-col gap-3">
			{names.map((name) => {
				const mine = sets.filter((set) => set.name === name).sort((a, b) => a.set_no - b.set_no);
				return (
					<li key={name} className="flex flex-col gap-1 border-b border-separator pb-3 last:border-0 last:pb-0">
						<span className="flex flex-wrap items-center gap-2"><span className="font-medium" dir="auto">{name}</span>{mine.some((set) => set.is_record) ? <StatusChip size="sm" tone="success" label={r.record} /> : null}</span>
						<span className="text-sm text-muted tabular-nums">{mine.map(setText).join("، ")}</span>
					</li>
				);
			})}
		</ul>
	);
}

/** The athlete's finished workouts, in their programs page. */
export function MyTrainings() {
	const { data } = useQuery(myTrainingsQuery);
	if (!data?.length) return null;
	return (
		<SectionCard title={r.history}>
			<ul className="flex flex-col gap-2">
				{data.slice(0, 12).map((row) => (
					<li key={row.id}>
						<CardLink to="/training/$id" params={{ id: String(row.id) }}>
							<span className="flex min-w-0 flex-col"><span className="truncate font-medium">{row.title}</span><span className="text-xs text-muted">{fill(r.summary, words(row.totals))}</span></span>
							<span className="shrink-0 text-xs text-muted tabular-nums">{row.date}</span>
						</CardLink>
					</li>
				))}
			</ul>
		</SectionCard>
	);
}

/** In the coach's page of an athlete: what was really lifted. */
export function StudentTrainings({ person }: { person: number }) {
	const { data, isPending, isError, refetch } = useQuery(trainingsOfQuery(person));
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState onRetry={() => void refetch()} />;
	if (data.length === 0) return <EmptyState title={r.historyNone} description={r.historyNoneCoach} />;
	return <div className="flex flex-col gap-4">{data.map((row) => <One key={row.id} row={row} />)}</div>;
}

function One({ row }: { row: Training }) {
	return (
		<SectionCard level={3} title={row.title} description={`${row.date} · ${fill(r.summary, words(row.totals))}`} actions={row.effort ? <StatusChip size="sm" tone={row.effort >= 9 ? "warning" : "neutral"} label={`${r.effortLabel}: ${fill(r.effortOf, { n: formatNumber(row.effort) })}`} /> : null}>
			<Moves sets={row.sets} />
			{row.note ? <p className="mt-3 whitespace-pre-line text-sm">{`${r.noteLabel}: ${row.note}`}</p> : null}
		</SectionCard>
	);
}
