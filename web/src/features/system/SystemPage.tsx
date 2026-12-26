import { useQuery } from "@tanstack/react-query";
import { Button, ErrorState, PageHeader, PageSkeleton, SectionCard, StatusChip, type StatusTone } from "@nyxon/nasim";
import { download } from "@/shared/download";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { EXPORT_URL, type Part, systemQuery } from "./api";

const s = t.system;
const TONES: Record<Part["state"], StatusTone> = { ok: "success", off: "neutral", bad: "danger" };

function ago(minutes: number): string {
	if (minutes < 2) return s.now;
	if (minutes < 60) return fill(s.minutes, { n: formatNumber(minutes) });
	if (minutes < 48 * 60) return fill(s.hours, { n: formatNumber(Math.floor(minutes / 60)) });
	return fill(s.days, { n: formatNumber(Math.floor(minutes / 1440)) });
}

/** What the coach would otherwise hear first from a student: a bot that stopped, a message that never came. */
export function SystemPage() {
	const { data, isPending, isError, refetch } = useQuery({ ...systemQuery, refetchInterval: 60_000 });
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState as="h1" onRetry={() => void refetch()} />;
	const more = data.failed_total - data.failed.length;
	return (
		<div className="flex flex-col gap-4">
			<PageHeader title={s.title} description={s.hint} />
			<div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-2">
				<SectionCard title={s.parts} description={`${s.version} ${data.version}`}>
					<ul className="flex flex-col divide-y divide-separator">
						{data.parts.map((part) => (
							<li key={part.key} className="flex items-start justify-between gap-3 py-3 first:pt-0 last:pb-0">
								<span className="flex min-w-0 flex-col gap-1">
									<span className="font-medium">{part.title}</span>
									<span className="text-sm text-muted">{part.detail}</span>
									{part.minutes_ago === null ? null : <span className="text-xs text-muted">{fill(s.last, { when: ago(part.minutes_ago) })}</span>}
								</span>
								<StatusChip size="sm" tone={TONES[part.state]} label={s.states[part.state]} />
							</li>
						))}
					</ul>
				</SectionCard>
				<SectionCard title={s.export} description={s.exportHint}>
					<Button onPress={() => download(EXPORT_URL)}>{s.download}</Button>
				</SectionCard>
			</div>
			<SectionCard title={s.failed} description={data.failed_total ? s.failedHint : undefined}>
				{data.failed_total === 0 ? <p className="text-muted">{s.failedNone}</p> : (
					<ul className="flex flex-col gap-2">
						{data.failed.map((row) => (
							<li key={row.id} className="flex flex-col gap-1 rounded-field border border-border p-3">
								<span className="flex items-center justify-between gap-3">
									<span className="truncate font-medium">{row.student ?? s.someone}</span>
									<span className="shrink-0 text-xs text-muted tabular-nums">{row.date}</span>
								</span>
								<span className="line-clamp-2 text-sm text-muted">{row.text}</span>
							</li>
						))}
						{more > 0 ? <li className="text-sm text-muted">{fill(s.failedMore, { n: formatNumber(more) })}</li> : null}
					</ul>
				)}
			</SectionCard>
		</div>
	);
}
