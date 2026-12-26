import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { Button, ConfirmDialog, ErrorState, ImageViewer, Modal, Notice, PageHeader, PageSkeleton, TextAreaField } from "@nyxon/nasim";
import { useEffect, useState } from "react";
import { myWaitingQuery } from "@/features/waiting";
import { exerciseImage, SECTIONS, tickItem, type Exercise } from "@/features/workouts/api";
import { formatNumber } from "@/shared/format";
import { ScrollChips } from "@/shared/ScrollChips";
import { fill, t } from "@/strings";
import { discardTraining, finishTraining, type Live, liveQuery } from "./api";
import { LiveItem } from "./LiveItem";
import { RestBar } from "./RestBar";
import { useLog } from "./useLog";
import { useAwake, useRest } from "./useRest";

const r = t.training;
const EFFORTS = Array.from({ length: 10 }, (_, index) => ({ value: String(index + 1), label: formatNumber(index + 1) }));

export function LivePage({ workout }: { workout: number }) {
	const query = useQuery(liveQuery(workout));
	if (query.isPending) return <PageSkeleton />;
	if (query.isError) return <ErrorState as="h1" title={query.error.message} onRetry={() => void query.refetch()} />;
	return <Session key={query.data.id} live={query.data} />;
}

function Session({ live }: { live: Live }) {
	useAwake();
	const queryClient = useQueryClient();
	const navigate = useNavigate();
	const log = useLog(live);
	const rest = useRest();
	const hasChat = useQuery(myWaitingQuery).data?.chat ?? false;
	const minutes = useMinutes(live.started);
	const [zoomed, setZoomed] = useState<Exercise | null>(null);
	const [ending, setEnding] = useState(false);
	const [discarding, setDiscarding] = useState(false);
	const id = live.workout.id;
	const leave = async () => {
		rest.stop();
		await queryClient.invalidateQueries({ queryKey: ["me"] });
	};
	const tick = useMutation({
		mutationFn: ({ item, done }: { item: number; done: boolean }) => tickItem(id, item, done),
		onSuccess: (_, { item, done }) => queryClient.setQueryData(liveQuery(id).queryKey, (now) => now && { ...now, done: done ? [...now.done, item] : now.done.filter((one) => one !== item) }),
	});
	const discard = useMutation({
		mutationFn: () => discardTraining(live.id),
		onSuccess: async () => {
			await leave();
			await navigate({ to: "/programs/workout/$id", params: { id: String(id) }, replace: true });
		},
	});
	const picture = zoomed ? exerciseImage(zoomed) : null;
	const volume = log.shown.reduce((sum, set) => sum + (set.weight ?? 0) * set.reps, 0);
	return (
		<div className="flex flex-col gap-4 pb-24">
			<PageHeader title={live.workout.title} backHref={`/programs/workout/${id}`} description={r.startHint} />
			<div className="sticky top-(--nasim-header-height,0px) z-10 -mx-4 flex flex-wrap items-center justify-between gap-2 border-b border-border bg-background px-4 py-3 text-sm sm:mx-0 sm:rounded-2xl sm:border sm:bg-surface">
				<span className="flex flex-wrap gap-x-4 gap-y-1 font-medium tabular-nums">
					<span>{fill(r.elapsed, { n: formatNumber(minutes) })}</span>
					<span>{fill(r.sets, { n: formatNumber(log.shown.length) })}</span>
					{volume ? <span>{fill(r.volume, { n: formatNumber(Math.round(volume)) })}</span> : null}
				</span>
				<Button size="sm" onPress={() => setEnding(true)}>{r.finish}</Button>
			</div>
			{log.isOffline ? <Notice tone="warning" role="status">{r.offline}</Notice> : null}
			{log.error ? <Notice tone="danger" role="alert">{log.error}</Notice> : null}
			{tick.isError ? <Notice tone="danger" role="alert">{t.workouts.view.failed}</Notice> : null}
			{SECTIONS.map((section) => {
				const items = live.workout.item_list.filter((item) => item.section === section);
				return items.length === 0 ? null : (
					<section key={section} className="flex flex-col gap-3">
						<h2 className="text-lg font-semibold">{t.workouts.build.sections[section]}</h2>
						<ol className="grid grid-cols-1 items-start gap-3 xl:grid-cols-2">
							{items.map((item) => (
								<LiveItem
									key={item.id}
									item={item}
									slots={live.plan[item.id] ?? []}
									last={live.last}
									shown={log.shown}
									done={live.done.includes(item.id)}
									onLog={(op, seconds) => { log.log(op); if (seconds) rest.start(seconds); }}
									onTick={(done) => tick.mutate({ item: item.id, done })}
									onAsk={hasChat ? (name) => void navigate({ to: "/chat", search: { form: name } }) : undefined}
									onZoom={setZoomed}
								/>
							))}
						</ol>
					</section>
				);
			})}
			<div className="flex flex-wrap justify-between gap-3">
				<Button onPress={() => setEnding(true)}>{r.finish}</Button>
				<Button variant="danger-soft" onPress={() => setDiscarding(true)}>{r.discard}</Button>
			</div>
			{discard.isError ? <Notice tone="danger" role="alert">{discard.error.message}</Notice> : null}
			<RestBar rest={rest} />
			{ending ? <Finish live={live} waiting={log.waiting} onClose={() => setEnding(false)} onDone={leave} /> : null}
			<ConfirmDialog isOpen={discarding} onOpenChange={setDiscarding} tone="danger" title={r.discardTitle} description={r.discardBody} confirmLabel={r.discard} isPending={discard.isPending} onConfirm={() => discard.mutate()} />
			{zoomed && picture ? <ImageViewer isOpen onOpenChange={(isOpen) => !isOpen && setZoomed(null)} src={picture} title={zoomed.name} /> : null}
		</div>
	);
}

function Finish({ live, waiting, onClose, onDone }: { live: Live; waiting: number; onClose: () => void; onDone: () => Promise<void> }) {
	const navigate = useNavigate();
	const [effort, setEffort] = useState("");
	const [note, setNote] = useState("");
	const finish = useMutation({
		mutationFn: () => finishTraining(live.id, { effort: effort ? Number(effort) : null, note: note.trim() || null }),
		onSuccess: async (ended) => {
			await onDone();
			await navigate({ to: "/training/$id", params: { id: String(ended.id) }, search: { fresh: true }, replace: true });
		},
	});
	return (
		<Modal isOpen onOpenChange={(open) => !open && onClose()} isBusy={finish.isPending} title={r.finishTitle} footer={<Button isDisabled={waiting > 0} isPending={finish.isPending} onPress={() => finish.mutate()}>{r.finish}</Button>}>
			<div className="flex flex-col gap-4">
				{waiting ? <Notice tone="warning" role="status">{fill(r.waiting, { n: formatNumber(waiting) })}</Notice> : null}
				{finish.isError ? <Notice tone="danger" role="alert">{finish.error.message}</Notice> : null}
				<div className="flex flex-col gap-2">
					<span className="font-medium">{r.effort}</span>
					<ScrollChips inset="card" label={r.effort} value={effort} onChange={setEffort} options={EFFORTS} />
					<span className="text-sm text-muted">{r.effortHint}</span>
				</div>
				<TextAreaField label={r.note} value={note} onChange={setNote} rows={3} maxLength={500} />
			</div>
		</Modal>
	);
}

function useMinutes(started: string): number {
	const [now, setNow] = useState(() => Date.now());
	useEffect(() => {
		const timer = setInterval(() => setNow(Date.now()), 15_000);
		return () => clearInterval(timer);
	}, []);
	return Math.max(0, Math.floor((now - Date.parse(started)) / 60_000));
}
