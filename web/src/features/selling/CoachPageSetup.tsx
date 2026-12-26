import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, ConfirmDialog, CopyField, EmptyState, ErrorState, Modal, Notice, PageHeader, PageSkeleton, SectionCard, SelectField, StatusChip, SwitchField, TextAreaField, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { bodyQuery, type Measurement } from "@/features/body";
import { type Picked, StudentPicker } from "@/features/workouts/StudentPicker";
import { FilePick } from "@/shared/FilePick";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { askSample, type CoachPageSetup as Setup, coachPageSetupQuery, deleteSample, pictureUrl, removeCoachPicture, saveCoachPage, setCoachPicture, showReview, switchCoachPage } from "./api";
import { SampleCard } from "./SampleCard";

const c = t.coachPage;
const IMAGES = "image/png,image/jpeg,image/webp";

/** The coach writes the public page and opens it; athletes decide about their own part. */
export function CoachPageSetup() {
	const queryClient = useQueryClient();
	const { data, isPending, isError, refetch } = useQuery(coachPageSetupQuery);
	const put = (saved: Setup) => queryClient.setQueryData(coachPageSetupQuery.queryKey, saved);
	const turn = useMutation({ mutationFn: switchCoachPage, onSuccess: put });
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState as="h1" onRetry={() => void refetch()} />;
	return (
		<div className="flex flex-col gap-4">
			<PageHeader title={c.title} description={c.hint} />
			<div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-2">
				<SectionCard title={c.opening} actions={<StatusChip size="sm" tone={data.on ? "success" : "neutral"} label={data.on ? c.open : c.closed} />}>
					<div className="flex flex-col gap-4">
						{turn.isError ? <Notice tone="danger" role="alert">{turn.error.message}</Notice> : null}
						<SwitchField label={c.turnOn} description={c.turnOnHint} value={turn.isPending ? turn.variables : data.on} onChange={(on) => turn.mutate(on)} />
						{data.on && data.link ? <><CopyField label={c.link} value={data.link} /><Button size="sm" variant="secondary" className="self-start" onPress={() => window.open("/c", "_blank", "noopener")}>{c.see}</Button></> : null}
						{data.on && !data.link ? <Notice tone="warning">{c.noAddress}</Notice> : null}
						{data.products ? null : <Notice tone="info">{c.noProducts}</Notice>}
					</div>
				</SectionCard>
				<PictureCard data={data} onSaved={put} />
				<WordsCard data={data} onSaved={put} />
				<ReviewsCard data={data} onSaved={put} />
				<div className="lg:col-span-2"><SamplesCard data={data} onSaved={put} /></div>
			</div>
		</div>
	);
}

type Part = { data: Setup; onSaved: (saved: Setup) => void };

function WordsCard({ data, onSaved }: Part) {
	const [headline, setHeadline] = useState(data.headline);
	const [about, setAbout] = useState(data.about);
	const [points, setPoints] = useState(data.points.join("\n"));
	const save = useMutation({ mutationFn: () => saveCoachPage({ headline, about, points: points.split("\n").filter((one) => one.trim()) }), onSuccess: onSaved });
	return (
		<SectionCard title={c.words}>
			<div className="flex flex-col gap-4">
				{save.isError ? <Notice tone="danger" role="alert">{save.error.message}</Notice> : null}
				{save.isSuccess ? <Notice tone="success" role="status">{c.saved}</Notice> : null}
				<TextField label={c.headline} description={c.headlineHint} value={headline} onChange={setHeadline} maxLength={120} isRequired />
				<TextAreaField label={c.about} description={c.aboutHint} value={about} onChange={setAbout} rows={6} maxLength={2000} />
				<TextAreaField label={c.points} description={c.pointsHint} value={points} onChange={setPoints} rows={4} maxLength={1000} />
				<Button className="self-start" isDisabled={!headline.trim() || !about.trim()} isPending={save.isPending} onPress={() => save.mutate()}>{t.common.save}</Button>
			</div>
		</SectionCard>
	);
}

function PictureCard({ data, onSaved }: Part) {
	const [file, setFile] = useState<File | null>(null);
	const save = useMutation({ mutationFn: setCoachPicture, onSuccess: (saved) => { setFile(null); onSaved(saved); } });
	const remove = useMutation({ mutationFn: removeCoachPicture, onSuccess: onSaved });
	const error = save.error ?? remove.error;
	return (
		<SectionCard title={c.picture}>
			<div className="flex flex-col gap-4">
				{error ? <Notice tone="danger" role="alert">{error.message}</Notice> : null}
				{data.picture ? <img src={pictureUrl("/api/admin/coach-page", data.picture)} alt={c.coachPhoto} className="max-h-56 self-start rounded-2xl" /> : null}
				<FilePick label={c.pictureHint} file={file} onChange={setFile} accept={IMAGES} />
				<div className="flex flex-wrap gap-2">
					<Button size="sm" isDisabled={!file} isPending={save.isPending} onPress={() => { if (file) save.mutate(file); }}>{t.common.save}</Button>
					{data.picture ? <Button size="sm" variant="danger-soft" isPending={remove.isPending} onPress={() => remove.mutate()}>{c.removePicture}</Button> : null}
				</div>
			</div>
		</SectionCard>
	);
}

function ReviewsCard({ data, onSaved }: Part) {
	const show = useMutation({ mutationFn: ({ id, on }: { id: number; on: boolean }) => showReview(id, on), onSuccess: onSaved });
	return (
		<SectionCard title={c.reviews} description={c.reviewsHint}>
			{show.isError ? <Notice tone="danger" role="alert">{show.error.message}</Notice> : null}
			{data.reviews.length === 0 ? <EmptyState title={c.reviewsNone} /> : (
				<ul className="flex flex-col gap-3">
					{data.reviews.map((row) => (
						<li key={row.id} className="flex flex-col gap-3 rounded-field border border-border p-3">
							<p className="whitespace-pre-line text-sm">{row.text}</p>
							<span className="text-sm text-muted">{fill(c.reviewBy, { name: row.name, person: row.person, date: row.date })}</span>
							<SwitchField label={c.showReview} value={show.isPending && show.variables.id === row.id ? show.variables.on : row.shown} onChange={(on) => show.mutate({ id: row.id, on })} />
						</li>
					))}
				</ul>
			)}
		</SectionCard>
	);
}

function SamplesCard({ data, onSaved }: Part) {
	const [isAsking, setAsking] = useState(false);
	const [removing, setRemoving] = useState<number | null>(null);
	const remove = useMutation({ mutationFn: deleteSample, onSuccess: onSaved, onSettled: () => setRemoving(null) });
	return (
		<SectionCard title={c.results} description={c.samplesHint} actions={<Button size="sm" onPress={() => setAsking(true)}>{c.ask}</Button>}>
			{remove.isError ? <Notice tone="danger" role="alert">{remove.error.message}</Notice> : null}
			{data.samples.length === 0 ? <EmptyState title={c.samplesNone} /> : (
				<ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
					{data.samples.map((row) => (
						<li key={row.id} className="flex flex-col gap-3 rounded-field border border-border p-3">
							<div className="flex items-center justify-between gap-2"><span className="font-medium">{row.person}</span><StatusChip size="sm" tone={row.approved ? "success" : "warning"} label={row.approved ? c.approved : c.waiting} /></div>
							<SampleCard sample={row} base="/api/admin/coach-page" />
							<Button size="sm" variant="danger-soft" className="self-start" onPress={() => setRemoving(row.id)}>{c.remove}</Button>
						</li>
					))}
				</ul>
			)}
			{isAsking ? <AskDialog onClose={() => setAsking(false)} onSaved={(saved) => { onSaved(saved); setAsking(false); }} /> : null}
			<ConfirmDialog isOpen={removing !== null} onOpenChange={(isOpen) => !isOpen && setRemoving(null)} tone="danger" title={c.removeTitle} description={c.removeBody} confirmLabel={c.remove} isPending={remove.isPending} onConfirm={() => { if (removing !== null) remove.mutate(removing); }} />
		</SectionCard>
	);
}

function AskDialog({ onClose, onSaved }: { onClose: () => void; onSaved: (saved: Setup) => void }) {
	const [student, setStudent] = useState<Picked | null>(null);
	return student ? <AskAbout student={student} onBack={() => setStudent(null)} onClose={onClose} onSaved={onSaved} /> : (
		<Modal isOpen onOpenChange={(isOpen) => !isOpen && onClose()} title={c.ask} description={c.askHint}>
			<div className="min-h-64"><StudentPicker value={null} onChange={setStudent} /></div>
		</Modal>
	);
}

function AskAbout({ student, onBack, onClose, onSaved }: { student: Picked; onBack: () => void; onClose: () => void; onSaved: (saved: Setup) => void }) {
	const { data, isError, refetch } = useQuery(bodyQuery(student.id));
	const days = [...(data?.measurements ?? [])].sort((a, b) => a.iso.localeCompare(b.iso));
	const [chosen, setChosen] = useState<{ before: string | null; after: string | null }>({ before: null, after: null });
	const [slot, setSlot] = useState<string | null>(null);
	const [weights, setWeights] = useState(true);
	const [caption, setCaption] = useState("");
	const find = (id: string | null) => days.find((row) => String(row.id) === id);
	const before = find(chosen.before) ?? days[0];
	const after = find(chosen.after) ?? days.at(-1);
	const slots = before && after ? before.photos.filter((one) => after.photos.some((other) => other.slot === one.slot)).map((one) => String(one.slot)) : [];
	const photo = slot === "none" ? null : slot && slots.includes(slot) ? slot : (slots[0] ?? null);
	const options = days.map((row: Measurement) => ({ value: String(row.id), label: row.date }));
	const ask = useMutation({
		mutationFn: () => askSample({ before_id: before!.id, after_id: after!.id, caption: caption.trim(), slot: photo ? Number(photo) : null, weights }),
		onSuccess: onSaved,
	});
	const isReady = before && after && before.iso < after.iso && caption.trim() && (photo || weights);
	return (
		<Modal isOpen onOpenChange={(isOpen) => !isOpen && onClose()} title={c.ask} description={c.askHint} isBusy={ask.isPending} footer={<Button isDisabled={!isReady} isPending={ask.isPending} onPress={() => ask.mutate()}>{c.askGo}</Button>}>
			<div className="flex min-h-64 flex-col gap-4">
				{ask.isError ? <Notice tone="danger" role="alert">{ask.error.message}</Notice> : null}
				<StudentPicker value={student} onChange={onBack} />
				{isError ? <ErrorState onRetry={() => void refetch()} /> : !data ? <PageSkeleton /> : days.length < 2 ? <Notice tone="info">{c.needsTwo}</Notice> : (
					<>
						<div className="grid grid-cols-2 gap-3">
							<SelectField label={c.before} value={String(before?.id)} onChange={(value) => setChosen((now) => ({ ...now, before: value }))} options={options} />
							<SelectField label={c.after} value={String(after?.id)} onChange={(value) => setChosen((now) => ({ ...now, after: value }))} options={options} />
						</div>
						{slots.length ? <SelectField label={c.whichPhoto} value={photo ?? "none"} onChange={setSlot} options={[...slots.map((one) => ({ value: one, label: fill(t.body.photo, { n: formatNumber(Number(one)) }) })), { value: "none", label: c.noPhoto }]} /> : <p className="text-sm text-muted">{c.photosMissing}</p>}
						<SwitchField label={c.weights} value={weights} onChange={setWeights} />
						<TextAreaField label={c.caption} description={c.captionHint} value={caption} onChange={setCaption} rows={2} maxLength={300} />
					</>
				)}
			</div>
		</Modal>
	);
}
