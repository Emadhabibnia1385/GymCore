import { useMutation, useQuery } from "@tanstack/react-query";
import { Button, Notice, NumberField, SelectField, TextAreaField, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { packagesQuery } from "@/features/plans/api";
import { t } from "@/strings";
import { type Catalog, type Product, type ProductBody, type Question, type QuestionBody, type QuestionKind, saveRow } from "./api";

const c = t.catalog;
const NONE = "none";
const yesNo = (yes: string, no: string) => [{ value: "1", label: yes }, { value: "0", label: no }];

export function ProductForm({ row, onDone }: { row: Product | null; onDone: (fresh: Catalog) => void }) {
	const packages = useQuery(packagesQuery);
	const [draft, setDraft] = useState<Omit<ProductBody, "price"> & { price: number | null }>(row ?? { title: "", description: null, price: null, package_id: null, days: null, active: true });
	const set = (patch: Partial<typeof draft>) => setDraft((now) => ({ ...now, ...patch }));
	const save = useMutation({ mutationFn: () => saveRow("products", row?.id ?? null, { title: draft.title, description: draft.description, price: draft.price ?? 0, package_id: draft.package_id, days: draft.days, active: draft.active }), onSuccess: onDone });
	return (
		<div className="flex flex-col gap-4">
			{save.isError ? <Notice tone="danger" role="alert">{save.error.message}</Notice> : null}
			<TextField label={c.name} value={draft.title} onChange={(title) => set({ title })} maxLength={200} />
			<NumberField label={c.price} value={draft.price ?? undefined} minValue={1} onChange={(price) => set({ price: price ?? null })} reportWhileTyping hideSteppers />
			<TextAreaField label={c.description} value={draft.description ?? ""} onChange={(description) => set({ description })} rows={3} maxLength={3000} />
			<NumberField label={c.days} description={c.daysHint} value={draft.days ?? undefined} minValue={1} maxValue={730} onChange={(days) => set({ days: days ?? null })} reportWhileTyping hideSteppers />
			<SelectField label={c.package} value={draft.package_id ? String(draft.package_id) : NONE} onChange={(value) => set({ package_id: value === NONE || !value ? null : Number(value) })} options={[{ value: NONE, label: c.noPackage }, ...(packages.data ?? []).map((one) => ({ value: String(one.id), label: one.title }))]} />
			<SelectField label={c.active} value={draft.active ? "1" : "0"} onChange={(value) => set({ active: value === "1" })} options={yesNo(c.active, c.inactive)} />
			<Button size="lg" isDisabled={!draft.title.trim() || !draft.price} isPending={save.isPending} onPress={() => save.mutate()}>{t.common.save}</Button>
		</div>
	);
}

export function QuestionForm({ row, onDone }: { row: Question | null; onDone: (fresh: Catalog) => void }) {
	const [draft, setDraft] = useState<QuestionBody>(row ?? { label: "", kind: "TEXT", options: [], required: false, active: true });
	const [lines, setLines] = useState(row?.options.join("\n") ?? "");
	const set = (patch: Partial<QuestionBody>) => setDraft((now) => ({ ...now, ...patch }));
	const save = useMutation({ mutationFn: () => saveRow("questions", row?.id ?? null, { label: draft.label, kind: draft.kind, required: draft.required, active: draft.active, options: lines.split("\n") }), onSuccess: onDone });
	const listed = draft.kind === "CHOICE" || draft.kind === "MULTI";
	return (
		<div className="flex flex-col gap-4">
			{save.isError ? <Notice tone="danger" role="alert">{save.error.message}</Notice> : null}
			<TextField label={c.label} value={draft.label} onChange={(label) => set({ label })} maxLength={300} />
			<SelectField label={c.kind} value={draft.kind} onChange={(value) => set({ kind: value as QuestionKind })} options={Object.entries(c.kinds).map(([value, label]) => ({ value, label }))} />
			{listed ? <TextAreaField label={c.options} value={lines} onChange={setLines} rows={6} /> : null}
			<SelectField label={c.required} value={draft.required ? "1" : "0"} onChange={(value) => set({ required: value === "1" })} options={yesNo(c.must, c.may)} />
			<SelectField label={c.active} value={draft.active ? "1" : "0"} onChange={(value) => set({ active: value === "1" })} options={yesNo(c.active, c.inactive)} />
			<Button size="lg" isDisabled={!draft.label.trim()} isPending={save.isPending} onPress={() => save.mutate()}>{t.common.save}</Button>
		</div>
	);
}
