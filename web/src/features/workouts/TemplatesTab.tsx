import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { Button, ConfirmDialog, EmptyState, ErrorState, LtrText, Modal, Notice, PageSkeleton, RowActions, SectionCard, TextAreaField, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { addSamples, applyTemplate, deleteTemplate, editTemplate, removeTemplateDay, type Template, templatesQuery } from "@/features/selling/api";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { type Picked, StudentPicker } from "./StudentPicker";

const m = t.templates;
type Asking = { row: Template; what: "use" | "edit" | "remove" };

/** Programs without a student: written once, used for many. */
export function TemplatesTab() {
	const queryClient = useQueryClient();
	const { data, isPending, isError, refetch } = useQuery(templatesQuery);
	const [asking, setAsking] = useState<Asking | null>(null);
	const [dropping, setDropping] = useState<{ id: number; index: number; title: string } | null>(null);
	const refresh = () => queryClient.invalidateQueries({ queryKey: templatesQuery.queryKey });
	const had = data?.length ?? 0;
	const samples = useMutation({ mutationFn: async () => (await addSamples()).length > had, onSuccess: refresh });
	const dropDay = useMutation({ mutationFn: ({ id, index }: { id: number; index: number }) => removeTemplateDay(id, index), onSuccess: refresh, onSettled: () => setDropping(null) });
	const remove = useMutation({ mutationFn: deleteTemplate, onSuccess: refresh, onSettled: () => setAsking(null) });
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState onRetry={() => void refetch()} />;
	const error = samples.error ?? dropDay.error ?? remove.error;
	const more = <Button size="sm" variant="secondary" isPending={samples.isPending} onPress={() => samples.mutate()}>{m.samples}</Button>;
	return (
		<div className="flex flex-col gap-4">
			{error ? <Notice tone="danger" role="alert">{error.message}</Notice> : null}
			{samples.data === false ? <Notice tone="info" role="status">{m.allSamples}</Notice> : null}
			{data.length === 0 ? <EmptyState title={m.none} description={m.noneHint} action={more} /> : (
				<>
					<div className="flex flex-wrap items-center justify-between gap-3"><p className="text-sm text-muted">{m.hint}</p>{more}</div>
					<ul className="grid grid-cols-1 items-start gap-4 lg:grid-cols-2">
						{data.map((row) => (
							<li key={row.id}>
								<SectionCard title={row.title} description={row.note ?? undefined} actions={<RowActions label={fill(m.actionsOf, { name: row.title })} items={[{ id: "edit", label: m.edit }, { id: "remove", label: m.remove, tone: "danger" }]} onAction={(what) => setAsking({ row, what: what as Asking["what"] })} />}>
									<div className="flex flex-col gap-3">
										<ol className="flex flex-col gap-2">
											{row.days.map((day, index) => (
												<li key={`${index}-${day.title}`} className="flex items-start justify-between gap-3 rounded-field border border-border p-3">
													<details className="min-w-0">
														<summary className="cursor-pointer font-medium">{day.title} <span className="text-sm text-muted">{fill(m.items, { n: formatNumber(day.items) })}</span></summary>
														<ul className="mt-2 flex flex-col gap-1 text-sm text-muted">{day.exercises.map((name, at) => <li key={`${at}-${name}`}><LtrText>{name}</LtrText></li>)}</ul>
													</details>
													{row.days.length > 1 ? <Button size="sm" variant="ghost" onPress={() => setDropping({ id: row.id, index, title: day.title })}>{m.dropDay}</Button> : null}
												</li>
											))}
										</ol>
										<Button className="self-start" onPress={() => setAsking({ row, what: "use" })}>{m.use}</Button>
									</div>
								</SectionCard>
							</li>
						))}
					</ul>
				</>
			)}
			<ConfirmDialog isOpen={dropping !== null} onOpenChange={(isOpen) => !isOpen && setDropping(null)} tone="danger" title={fill(m.dropTitle, { name: dropping?.title ?? "" })} description={m.removeBody} confirmLabel={m.dropDay} isPending={dropDay.isPending} onConfirm={() => { if (dropping) dropDay.mutate(dropping); }} />
			{asking?.what === "use" ? <UseDialog row={asking.row} onClose={() => setAsking(null)} /> : null}
			{asking?.what === "edit" ? <EditDialog row={asking.row} onClose={() => setAsking(null)} onSaved={() => { setAsking(null); void refresh(); }} /> : null}
			<ConfirmDialog isOpen={asking?.what === "remove"} onOpenChange={(isOpen) => !isOpen && setAsking(null)} tone="danger" title={fill(m.removeTitle, { name: asking?.row.title ?? "" })} description={m.removeBody} confirmLabel={m.remove} isPending={remove.isPending} onConfirm={() => { if (asking) remove.mutate(asking.row.id); }} />
		</div>
	);
}

function UseDialog({ row, onClose }: { row: Template; onClose: () => void }) {
	const queryClient = useQueryClient();
	const navigate = useNavigate();
	const [student, setStudent] = useState<Picked | null>(null);
	const use = useMutation({ mutationFn: (person: number) => applyTemplate(row.id, person), onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin", "workouts"] }) });
	const footer = use.data && student
		? <Button onPress={() => void navigate({ to: "/plans/student/$id", params: { id: String(student.id) } })}>{m.seeDrafts}</Button>
		: <Button isDisabled={!student} isPending={use.isPending} onPress={() => { if (student) use.mutate(student.id); }}>{m.useGo}</Button>;
	return (
		<Modal isOpen onOpenChange={(isOpen) => !isOpen && onClose()} title={fill(m.useTitle, { name: row.title })} description={m.useHint} isBusy={use.isPending} footer={footer}>
			<div className="flex min-h-64 flex-col gap-4">
				{use.isError ? <Notice tone="danger" role="alert">{use.error.message}</Notice> : null}
				{use.data ? <Notice tone="success" role="status"><span className="whitespace-pre-line">{use.data.message}</span></Notice> : <StudentPicker value={student} onChange={setStudent} />}
			</div>
		</Modal>
	);
}

function EditDialog({ row, onClose, onSaved }: { row: Template; onClose: () => void; onSaved: () => void }) {
	const [title, setTitle] = useState(row.title);
	const [note, setNote] = useState(row.note ?? "");
	const save = useMutation({ mutationFn: () => editTemplate(row.id, { title, note }), onSuccess: onSaved });
	return (
		<Modal isOpen onOpenChange={(isOpen) => !isOpen && onClose()} title={m.edit} isBusy={save.isPending} footer={<Button isDisabled={!title.trim()} isPending={save.isPending} onPress={() => save.mutate()}>{t.common.save}</Button>}>
			<div className="flex flex-col gap-4">
				{save.isError ? <Notice tone="danger" role="alert">{save.error.message}</Notice> : null}
				<TextField label={m.title} value={title} onChange={setTitle} maxLength={150} isRequired />
				<TextAreaField label={m.note} value={note} onChange={setNote} rows={2} maxLength={1000} />
			</div>
		</Modal>
	);
}
