import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { Button, ConfirmDialog, LtrText, Notice, SelectField, TextAreaField, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { DatePick, isoDay } from "@/shared/DatePick";
import { formatToman } from "@/shared/format";
import { fill, t } from "@/strings";
import { type Choice, type Customer, type CustomerBody, type Customers, noteCustomer, overviewQuery, PLATFORM, removeCustomer, saveCustomer } from "./api";
import { CoachForm } from "./CoachForm";

const c = t.customers;
const ASKED = ["NEW", "TALKING", "LOST"]; // what the owner may set; with a panel the subscription says it

export const options = (rows: Choice[]) => rows.map((row) => ({ value: row.id, label: row.label }));

/** Somebody new, or one person: call, write down what was said, when to call next, make the panel. */
export function CustomerSheet({ row, options: lists, onClose }: { row?: Customer; options: Customers; onClose: () => void }) {
	const queryClient = useQueryClient();
	const navigate = useNavigate();
	const refresh = () => queryClient.invalidateQueries({ queryKey: PLATFORM });
	const [making, setMaking] = useState(false);
	const [removing, setRemoving] = useState(false);
	const domain = useQuery({ ...overviewQuery, enabled: making }).data?.domain ?? "";
	const remove = useMutation({ mutationFn: () => removeCustomer(row?.id ?? 0), onSuccess: async () => { setRemoving(false); onClose(); await refresh(); } });

	if (making && row) return <CoachForm lead={row} domain={domain} onClose={onClose} />;
	return (
		<div className="flex flex-col gap-6">
			{row ? (
				<div className="flex flex-col gap-3">
					<p className="text-sm text-muted">{[fill(c.since, { date: row.date }), row.paid ? fill(c.paid, { amount: formatToman(row.paid) }) : ""].filter(Boolean).join("، ")}</p>
					<div className="flex flex-wrap gap-2">
						{row.phone ? <a href={`tel:${row.phone}`} className="inline-flex min-h-11 items-center gap-2 rounded-field border border-border px-4 font-medium outline-none hover:bg-surface-secondary focus-visible:ring-2 focus-visible:ring-focus">{c.call} <LtrText>{row.phone}</LtrText></a> : null}
						{row.coach_id ? <Button onPress={() => void navigate({ to: "/coaches/$id", params: { id: String(row.coach_id) } })}>{c.openCoach}</Button> : <Button onPress={() => setMaking(true)}>{c.make}</Button>}
					</div>
				</div>
			) : null}
			{row ? <Notes row={row} onDone={refresh} /> : null}
			<Details row={row} lists={lists} onDone={async () => { await refresh(); onClose(); }} />
			{row && !row.coach_id ? (
				<>
					<Button variant="danger-soft" onPress={() => setRemoving(true)}>{c.remove}</Button>
					{remove.isError ? <Notice tone="danger" role="alert">{remove.error.message}</Notice> : null}
					<ConfirmDialog isOpen={removing} onOpenChange={setRemoving} title={fill(c.removeTitle, { name: row.name })} description={c.removeBody} confirmLabel={c.remove} tone="danger" isPending={remove.isPending} onConfirm={() => remove.mutate()} />
				</>
			) : null}
		</div>
	);
}

function Notes({ row, onDone }: { row: Customer; onDone: () => Promise<unknown> }) {
	const [text, setText] = useState("");
	const add = useMutation({ mutationFn: () => noteCustomer(row.id, text), onSuccess: async () => { setText(""); await onDone(); } });
	return (
		<section className="flex flex-col gap-3">
			<h3 className="font-bold">{c.notes}</h3>
			{add.isError ? <Notice tone="danger" role="alert">{add.error.message}</Notice> : null}
			<TextAreaField label={c.note} value={text} onChange={setText} rows={2} maxLength={2000} />
			<Button variant="secondary" isDisabled={!text.trim()} isPending={add.isPending} onPress={() => add.mutate()}>{c.noteAdd}</Button>
			{row.notes.length ? (
				<ul className="flex flex-col gap-3">
					{row.notes.map((note, index) => (
						<li key={row.notes.length - index} className="flex flex-col gap-1 border-s-2 border-border ps-3">
							<span className="whitespace-pre-wrap">{note.text}</span>
							<span className="text-xs text-muted">{note.actor}، {note.date}</span>
						</li>
					))}
				</ul>
			) : <p className="text-sm text-muted">{c.notesNone}</p>}
		</section>
	);
}

function Details({ row, lists, onDone }: { row?: Customer; lists: Customers; onDone: () => Promise<unknown> }) {
	const [body, setBody] = useState<CustomerBody>(() => ({
		name: row?.name ?? "", phone: row?.phone ?? "", business: row?.business ?? "", city: row?.city ?? "", kind: row?.kind ?? null, size: row?.size ?? null, source: row?.source ?? "OTHER", wants: row?.wants ?? "",
		stage: row && ASKED.includes(row.stage) ? row.stage : "NEW", lost_reason: row?.lost_reason ?? "", follow_up_on: row?.follow_up_on ?? null,
	}));
	const set = (more: Partial<CustomerBody>) => setBody((was) => ({ ...was, ...more }));
	const save = useMutation({ mutationFn: () => saveCustomer(row?.id ?? null, body), onSuccess: onDone });
	const hasPanel = Boolean(row?.coach_id);
	return (
		<div className="flex flex-col gap-4">
			{hasPanel ? <p className="text-sm text-muted">{c.inPanel}</p> : (
				<>
					<TextField label={c.name} value={body.name} onChange={(name) => set({ name })} maxLength={120} isRequired />
					<TextField label={c.phone} value={body.phone ?? ""} onChange={(phone) => set({ phone })} type="tel" dir="ltr" maxLength={20} autoComplete="off" />
					<SelectField label={c.stage} value={body.stage} onChange={(stage) => set({ stage: stage ?? "NEW" })} options={ASKED.map((value) => ({ value, label: c.stages[value] ?? value }))} />
					{body.stage === "LOST" ? <TextField label={c.lostReason} value={body.lost_reason ?? ""} onChange={(lost_reason) => set({ lost_reason })} maxLength={300} /> : null}
				</>
			)}
			{body.stage === "LOST" ? null : (
				<div className="flex flex-col gap-2">
					<DatePick label={c.next} value={body.follow_up_on ?? ""} onChange={(day) => set({ follow_up_on: day || null })} shortcuts={false} />
					<div className="flex flex-wrap gap-2">
						{[[c.in1, 1], [c.in3, 3], [c.in7, 7]].map(([label, days]) => <Button key={days} size="sm" variant="secondary" onPress={() => set({ follow_up_on: isoDay(Number(days)) })}>{label}</Button>)}
						{body.follow_up_on ? <Button size="sm" variant="ghost" onPress={() => set({ follow_up_on: null })}>{c.clearNext}</Button> : null}
					</div>
					<p className="text-sm text-muted">{c.nextHint}</p>
				</div>
			)}
			<div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
				<TextField label={c.business} value={body.business} onChange={(business) => set({ business })} maxLength={120} />
				<TextField label={c.city} value={body.city} onChange={(city) => set({ city })} maxLength={60} />
				<SelectField label={c.kind} value={body.kind} onChange={(kind) => set({ kind })} options={options(lists.kinds)} />
				<SelectField label={c.size} value={body.size} onChange={(size) => set({ size })} options={options(lists.sizes)} />
				<SelectField label={c.source} value={body.source} onChange={(source) => set({ source: source ?? "OTHER" })} options={options(lists.sources)} />
			</div>
			<TextAreaField label={c.wants} value={body.wants} onChange={(wants) => set({ wants })} rows={2} maxLength={2000} />
			{save.isError ? <Notice tone="danger" role="alert">{save.error.message}</Notice> : null}
			<Button size="lg" isDisabled={!body.name.trim()} isPending={save.isPending} onPress={() => save.mutate()}>{t.common.save}</Button>
		</div>
	);
}
