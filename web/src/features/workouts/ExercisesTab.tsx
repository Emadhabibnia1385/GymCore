import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, ConfirmDialog, type DataColumn, FileField, ListPage, Modal, MultiSelect, Notice, RowActions, StatusChip, TextField } from "@nyxon/nasim";
import { type ListOptions, useListState, useLocalList } from "@nyxon/nasim/list";
import { useState } from "react";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { createExercise, deleteExercise, exercisesQuery, patchExercise, setExerciseImage, type Exercise } from "./api";
import { ExercisePicture } from "./ExercisePicture";
import { GroupSelects } from "./GroupFilter";
import { ALL_GROUPS, EQUIPMENT, type Equipment, type Groups, inGroups, MUSCLES, type Muscle } from "./groups";
import { EndPictures } from "./EndPictures";
import { MAX_SIZE, PICTURES } from "./pictureRules";
import { videoUrl } from "./video";

const b = t.workouts.bank;
type Row = Omit<Exercise, "id"> & { id: string; status: "moving" | "picture" | "blank" | "off" };
const STATUS = {
	moving: { tone: "success", label: b.moving },
	picture: { tone: "info", label: b.withPicture },
	blank: { tone: "warning", label: b.withoutPicture },
	off: { tone: "neutral", label: b.off },
} as const;

const LIST: ListOptions = { pageSize: 20, pageSizes: [20, 50, 100], sort: { column: "name", direction: "ascending" }, filters: { status: null } };
const searchText = (row: Row) => row.name;
const COLUMNS: DataColumn<Row>[] = [
	{
		id: "name",
		header: b.name,
		isRowHeader: true,
		allowsSorting: true,
		cell: (row) => (
			<span className="flex items-center gap-3">
				<ExercisePicture exercise={{ ...row, id: Number(row.id) }} />
				<span className="min-w-0 font-medium" dir="auto">{row.name}</span>
			</span>
		),
	},
	{ id: "groups", header: b.groups, cell: (row) => <span className="text-sm text-muted">{[...row.muscles.map((code) => b.muscles[code]), ...row.equipment.map((code) => b.equipment[code])].join("، ") || b.noGroup}</span> },
	{ id: "used", header: b.used, align: "end", allowsSorting: true, cardSummary: true, cell: (row) => formatNumber(row.used) },
	{ id: "status", header: t.workouts.state, cardSummary: true, cell: (row) => <StatusChip size="sm" {...STATUS[row.status]} /> },
];

export function ExercisesTab() {
	const queryClient = useQueryClient();
	const query = useQuery(exercisesQuery);
	const [editing, setEditing] = useState<Row | "new" | null>(null);
	const [bulk, setBulk] = useState(false);
	const [removing, setRemoving] = useState<Row | null>(null);
	const list = useListState(LIST);
	const [groups, setGroups] = useState<Groups>(ALL_GROUPS);
	const all: Row[] = (query.data ?? []).filter((row) => inGroups(row, groups)).map((row) => ({ ...row, id: String(row.id), status: !row.active ? "off" : row.moving ? "moving" : row.image ? "picture" : "blank" }));
	const { rows, total } = useLocalList(all, list.params, { searchText });
	const refresh = () => queryClient.invalidateQueries({ queryKey: exercisesQuery.queryKey });
	const toggle = useMutation({ mutationFn: (row: Row) => patchExercise(Number(row.id), { active: !row.active }), onSuccess: refresh });
	const remove = useMutation({ mutationFn: (row: Row) => deleteExercise(Number(row.id)), onSuccess: async () => { setRemoving(null); await refresh(); } });
	const count = (status: Row["status"]) => all.filter((row) => row.status === status).length;

	return (
		<div className="flex flex-col gap-4">
			{toggle.isError ? <Notice tone="danger" role="alert">{toggle.error.message}</Notice> : null}
			<GroupSelects value={groups} onChange={(next) => { setGroups(next); list.setPage(1); }} />
			<ListPage
				list={list}
				label={b.title}
				search={b.search}
				columns={COLUMNS}
				rows={query.data ? rows : undefined}
				total={total}
				isPending={query.isPending}
				isError={query.isError}
				refetch={() => query.refetch()}
				tabs={[{ id: "all", label: t.workouts.all, count: all.length }, { id: "moving", label: b.moving, count: count("moving") }, { id: "picture", label: b.withPicture, count: count("picture") }, { id: "blank", label: b.withoutPicture, count: count("blank") }, ...(count("off") ? [{ id: "off", label: b.off, count: count("off") }] : [])]}
				actions={<div className="flex gap-2"><Button variant="secondary" onPress={() => setBulk(true)}>{b.bulk}</Button><Button onPress={() => setEditing("new")}>{b.add}</Button></div>}
				emptyTitle={b.none}
				onRowAction={(id) => setEditing(all.find((row) => row.id === id) ?? null)}
				rowActions={(row) => (
					<RowActions
						label={fill(t.workouts.actionsOf, { name: row.name })}
						items={[{ id: "edit", label: t.common.edit }, { id: "video", label: t.workouts.videoOpen }, { id: "toggle", label: row.active ? b.turnOff : b.turnOn }, ...(row.used ? [] : [{ id: "remove", label: t.common.delete, tone: "danger" as const }])]}
						onAction={(action) => (action === "edit" ? setEditing(row) : action === "video" ? window.open(videoUrl(row.name), "_blank", "noopener") : action === "toggle" ? toggle.mutate(row) : setRemoving(row))}
					/>
				)}
			/>
			{editing ? <ExerciseDialog row={editing === "new" ? null : editing} onClose={() => setEditing(null)} onSaved={refresh} /> : null}
			{bulk ? <BulkDialog existing={query.data ?? []} onClose={() => setBulk(false)} onSaved={refresh} /> : null}
			<ConfirmDialog isOpen={removing !== null} onOpenChange={(isOpen) => !isOpen && setRemoving(null)} tone="danger" title={b.removeTitle} description={b.removeBody} confirmLabel={t.manage.deleteGo} isPending={remove.isPending} onConfirm={() => { if (removing) remove.mutate(removing); }}>
				{remove.isError ? <Notice tone="danger" role="alert">{remove.error.message}</Notice> : null}
			</ConfirmDialog>
		</div>
	);
}

function ExerciseDialog({ row, onClose, onSaved }: { row: Row | null; onClose: () => void; onSaved: () => Promise<unknown> }) {
	const [name, setName] = useState(row?.name ?? "");
	const [muscles, setMuscles] = useState<string[]>(row?.muscles ?? []);
	const [equipment, setEquipment] = useState<string[]>(row?.equipment ?? []);
	const [files, setFiles] = useState<File[]>([]);
	const [ends, setEnds] = useState<Exercise | null>(row ? { ...row, id: Number(row.id) } : null);
	const [made, setMade] = useState<number | null>(row ? Number(row.id) : null);
	const save = useMutation({
		mutationFn: async () => {
			const groups = { muscles: muscles as Muscle[], equipment: equipment as Equipment[] };
			// A failed picture must not create the exercise a second time on the next press.
			const id = made ?? (await createExercise(name.trim(), groups)).id;
			setMade(id);
			if (made) await patchExercise(id, { name: name.trim(), ...groups });
			if (files[0]) await setExerciseImage(id, files[0]);
		},
		onSettled: onSaved,
		onSuccess: onClose,
	});
	return (
		<Modal isOpen onOpenChange={(isOpen) => !isOpen && onClose()} title={row ? b.edit : b.add} isBusy={save.isPending} footer={<Button isDisabled={!name.trim()} isPending={save.isPending} onPress={() => save.mutate()}>{t.common.save}</Button>}>
			<div className="flex flex-col gap-4">
				{save.isError ? <Notice tone="danger" role="alert">{save.error.message}</Notice> : null}
				{row?.image ? <ExercisePicture size="lg" exercise={{ ...row, id: Number(row.id) }} /> : null}
				<TextField label={b.name} value={name} onChange={setName} maxLength={150} isRequired />
				<MultiSelect label={b.muscle} value={muscles} onChange={setMuscles} options={MUSCLES.map((value) => ({ value, label: b.muscles[value] }))} />
				<MultiSelect label={b.tool} value={equipment} onChange={setEquipment} options={EQUIPMENT.map((value) => ({ value, label: b.equipment[value] }))} />
				<FileField label={b.picture} description={b.pictureHint} acceptedTypes={PICTURES} maxSize={MAX_SIZE} value={files} onChange={setFiles} />
				{ends ? <EndPictures exercise={ends} onChange={(next) => { setEnds(next); void onSaved(); }} /> : null}
			</div>
		</Modal>
	);
}

const nameOf = (file: File) => file.name.replace(/\.[^.]+$/, "").replace(/[-_]+/g, " ").replace(/\s+/g, " ").trim();

function BulkDialog({ existing, onClose, onSaved }: { existing: Exercise[]; onClose: () => void; onSaved: () => Promise<unknown> }) {
	const [files, setFiles] = useState<File[]>([]);
	const [done, setDone] = useState(0);
	const upload = useMutation({
		mutationFn: async () => {
			const known = new Map(existing.map((one) => [one.name.toLowerCase(), one.id]));
			const failed: { file: File; error: string }[] = [];
			setDone(0);
			for (const file of files) {
				const name = nameOf(file);
				try {
					const id = known.get(name.toLowerCase()) ?? (await createExercise(name)).id;
					known.set(name.toLowerCase(), id);
					await setExerciseImage(id, file);
				} catch (error) {
					failed.push({ file, error: error instanceof Error ? error.message : t.errors.generic });
				}
				setDone((n) => n + 1);
			}
			return { saved: files.length - failed.length, failed };
		},
		onSuccess: ({ failed }) => setFiles(failed.map((one) => one.file)),
		onSettled: onSaved,
	});
	return (
		<Modal isOpen onOpenChange={(isOpen) => !isOpen && onClose()} title={b.bulk} description={b.bulkHint} isBusy={upload.isPending} footer={<Button isDisabled={files.length === 0} isPending={upload.isPending} onPress={() => upload.mutate()}>{upload.isPending ? fill(b.bulkProgress, { done: formatNumber(done), total: formatNumber(files.length) }) : b.bulkGo}</Button>}>
			<div className="flex flex-col gap-4">
				{upload.data ? <Notice tone={upload.data.failed.length ? "warning" : "success"} role="status">{fill(b.bulkDone, { n: formatNumber(upload.data.saved) })}</Notice> : null}
				{upload.data?.failed.length ? <ul className="flex flex-col gap-1 text-sm text-danger">{upload.data.failed.map(({ file, error }) => <li key={file.name}>{fill(b.bulkFailed, { name: file.name, error })}</li>)}</ul> : null}
				<FileField label={b.bulkFiles} description={b.pictureHint} acceptedTypes={PICTURES} maxSize={MAX_SIZE} maxFiles={200} value={files} onChange={setFiles} />
			</div>
		</Modal>
	);
}
