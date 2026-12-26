import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, ConfirmDialog, DateField, ErrorState, Modal, Notice, NumberField, PageSkeleton, SectionCard, SelectField, TextAreaField, TextField } from "@nyxon/nasim";
import { useRef, useState } from "react";
import { isoDay } from "@/shared/DatePick";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { bodyQuery, type BodyProfile, deleteMeasurement, type Measurement, photoUrl, removePhoto, saveMeasurement, saveProfile, setPhoto, type Size, SIZES, type Sizes, unitOf } from "./api";
import { ProfileFacts, ProgressView } from "./ProgressView";

const b = t.body;
const PICTURES = "image/png,image/jpeg,image/webp";

/** The coach's view of one student's body: the profile, the measurements and their photos. */
export function BodyTab({ id }: { id: number }) {
	const queryClient = useQueryClient();
	const query = useQuery(bodyQuery(id));
	const [profileOpen, setProfileOpen] = useState(false);
	const [editing, setEditing] = useState<number | "new" | null>(null);
	const [removing, setRemoving] = useState<Measurement | null>(null);
	const refresh = () => queryClient.invalidateQueries({ queryKey: bodyQuery(id).queryKey });
	const remove = useMutation({ mutationFn: (row: Measurement) => deleteMeasurement(row.id), onSuccess: async () => { setRemoving(null); await refresh(); } });
	if (query.isPending) return <PageSkeleton />;
	if (query.isError) return <ErrorState onRetry={() => void query.refetch()} />;
	const data = query.data;
	return (
		<div className="flex flex-col gap-4">
			<SectionCard title={b.profile} actions={<Button size="sm" variant="secondary" onPress={() => setProfileOpen(true)}>{b.edit}</Button>}>
				<ProfileFacts profile={data.profile} />
			</SectionCard>
			<ProgressView data={data} base="/api/admin" onEdit={(row) => setEditing(row.id)} onDelete={setRemoving} action={<Button size="sm" onPress={() => setEditing("new")}>{b.add}</Button>} />
			{profileOpen ? <ProfileDialog id={id} profile={data.profile} onClose={() => setProfileOpen(false)} onSaved={refresh} /> : null}
			{editing !== null ? <MeasurementDialog person={id} row={data.measurements.find((one) => one.id === editing) ?? null} onClose={() => setEditing(null)} onSaved={refresh} /> : null}
			<ConfirmDialog isOpen={removing !== null} onOpenChange={(isOpen) => !isOpen && setRemoving(null)} tone="danger" title={b.removeTitle} description={b.removeBody} confirmLabel={t.manage.deleteGo} isPending={remove.isPending} onConfirm={() => { if (removing) remove.mutate(removing); }}>
				{remove.isError ? <Notice tone="danger" role="alert">{remove.error.message}</Notice> : null}
			</ConfirmDialog>
		</div>
	);
}

function ProfileDialog({ id, profile, onClose, onSaved }: { id: number; profile: BodyProfile; onClose: () => void; onSaved: () => Promise<unknown> }) {
	const [draft, setDraft] = useState(profile);
	const set = (patch: Partial<BodyProfile>) => setDraft((now) => ({ ...now, ...patch }));
	const save = useMutation({
		mutationFn: () => {
			const { age: _age, ...body } = draft;
			return saveProfile(id, body);
		},
		onSuccess: async () => { await onSaved(); onClose(); },
	});
	return (
		<Modal isOpen onOpenChange={(isOpen) => !isOpen && onClose()} title={b.edit} isBusy={save.isPending} footer={<Button isPending={save.isPending} onPress={() => save.mutate()}>{t.common.save}</Button>}>
			<div className="flex flex-col gap-4">
				{save.isError ? <Notice tone="danger" role="alert">{save.error.message}</Notice> : null}
				<div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
					<SelectField label={b.gender} value={draft.gender} onChange={(value) => set({ gender: value as BodyProfile["gender"] })} options={[{ value: "MALE", label: b.male }, { value: "FEMALE", label: b.female }]} />
					<DateField label={b.birth} value={draft.birth_date ?? ""} maxValue={isoDay(0)} onChange={(value) => set({ birth_date: value || null })} />
					<NumberField label={b.height} value={draft.height_cm ?? undefined} onChange={(value) => set({ height_cm: value ?? null })} hideSteppers />
					<TextField label={b.job} value={draft.job ?? ""} onChange={(job) => set({ job })} maxLength={150} />
				</div>
				<TextField label={b.goal} value={draft.goal ?? ""} onChange={(goal) => set({ goal })} maxLength={300} />
				<TextField label={b.injuries} value={draft.injuries ?? ""} onChange={(injuries) => set({ injuries })} maxLength={500} />
				<TextAreaField label={b.description} value={draft.description ?? ""} onChange={(description) => set({ description })} rows={3} maxLength={3000} />
			</div>
		</Modal>
	);
}

const sizesOf = (row: Measurement | null) => Object.fromEntries(SIZES.map((size) => [size, row?.[size] ?? null])) as Sizes;

function MeasurementDialog({ person, row, onClose, onSaved }: { person: number; row: Measurement | null; onClose: () => void; onSaved: () => Promise<unknown> }) {
	const [date, setDate] = useState(row?.iso ?? isoDay(0));
	const [sizes, setSizes] = useState(() => sizesOf(row));
	const [files, setFiles] = useState<Record<number, File>>({});
	const [made, setMade] = useState<number | null>(row?.id ?? null);
	const save = useMutation({
		mutationFn: async () => {
			// A failed photo must not record the day twice on the next press.
			const saved = await saveMeasurement(person, made, { ...sizes, measured_on: date });
			setMade(saved.id);
			for (const [slot, file] of Object.entries(files)) await setPhoto(saved.id, Number(slot), file);
		},
		onSettled: onSaved,
		onSuccess: onClose,
	});
	const drop = useMutation({ mutationFn: (slot: number) => removePhoto(row!.id, slot), onSuccess: onSaved });
	const error = save.error ?? drop.error;
	return (
		<Modal size="lg" isOpen onOpenChange={(isOpen) => !isOpen && onClose()} title={row ? b.editOne : b.add} isBusy={save.isPending} footer={<Button isDisabled={!SIZES.some((size) => sizes[size] !== null)} isPending={save.isPending} onPress={() => save.mutate()}>{t.common.save}</Button>}>
			<div className="flex flex-col gap-5">
				{error ? <Notice tone="danger" role="alert">{error.message}</Notice> : null}
				<DateField label={b.date} value={date} maxValue={isoDay(0)} onChange={(value) => setDate(value || date)} isRequired />
				<div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
					{SIZES.map((size: Size) => (
						<NumberField key={size} label={`${b.fields[size]} (${unitOf(size)})`} value={sizes[size] ?? undefined} onChange={(value) => setSizes((now) => ({ ...now, [size]: value ?? null }))} reportWhileTyping formatOptions={{ maximumFractionDigits: 2 }} hideSteppers />
					))}
				</div>
				<fieldset className="flex flex-col gap-2">
					<legend className="text-sm font-medium">{b.photos}</legend>
					<p className="text-sm text-muted">{b.photosHint}</p>
					<div className="grid grid-cols-3 gap-3">
						{[1, 2, 3].map((slot) => {
							const saved = row?.photos.find((photo) => photo.slot === slot);
							return <PhotoSlot key={slot} slot={slot} file={files[slot]} src={saved && row ? photoUrl("/api/admin", row.id, saved) : null} onPick={(file) => setFiles((now) => ({ ...now, [slot]: file }))} onRemove={saved ? () => drop.mutate(slot) : undefined} />;
						})}
					</div>
				</fieldset>
			</div>
		</Modal>
	);
}

export function PhotoSlot({ slot, name, file, src, onPick, onRemove }: { slot: number; /** What the photo shows; its number when left out. */ name?: string; file: File | undefined; src: string | null; onPick: (file: File) => void; onRemove?: () => void }) {
	const input = useRef<HTMLInputElement>(null);
	const n = formatNumber(slot);
	return (
		<div className="flex flex-col gap-2">
			<button type="button" aria-label={fill(b.photoAdd, { n: name ?? n })} onClick={() => input.current?.click()} className="flex h-32 items-center justify-center overflow-hidden rounded-field border border-dashed border-border bg-surface-secondary p-1 text-center text-xs text-muted outline-none focus-visible:ring-2 focus-visible:ring-accent">
				{file ? <span className="line-clamp-3 break-all" dir="auto">{file.name}</span> : src ? <img src={src} alt="" className="h-full w-full object-cover" /> : name ?? fill(b.photo, { n })}
			</button>
			{src && !file && onRemove ? <Button size="sm" variant="danger-soft" aria-label={fill(b.photoRemove, { n })} onPress={onRemove}>{t.common.delete}</Button> : null}
			<input ref={input} type="file" accept={PICTURES} className="sr-only" tabIndex={-1} aria-hidden onChange={(event) => { const picked = event.target.files?.[0]; if (picked) onPick(picked); event.target.value = ""; }} />
		</div>
	);
}
