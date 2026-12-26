import { useMutation, useQuery } from "@tanstack/react-query";
import { Button, DateField, Notice, NumberField, SelectField, SwitchField, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { catalogQuery } from "@/features/catalog/api";
import { AmountField } from "@/shared/AmountField";
import { t } from "@/strings";
import { type Code, type CodeBody, saveCode } from "./api";

const g = t.growth;
const ANY = "any";
const EMPTY: CodeBody = { code: "", title: null, percent: 10, amount: null, product_id: null, expires_on: null, max_uses: null, new_only: false, active: true };

export function CodeForm({ row, onDone }: { row: Code | null; onDone: () => Promise<void> }) {
	const catalog = useQuery(catalogQuery);
	const [draft, setDraft] = useState<CodeBody>(() => row ? { code: row.code, title: row.title, percent: row.percent, amount: row.amount, product_id: row.product_id, expires_on: row.expires_on, max_uses: row.max_uses, new_only: row.new_only, active: row.active } : EMPTY);
	const [kind, setKind] = useState(row?.amount ? "amount" : "percent");
	const set = (patch: Partial<CodeBody>) => setDraft((now) => ({ ...now, ...patch }));
	const byPercent = kind === "percent";
	const save = useMutation({
		mutationFn: () => saveCode(row?.id ?? null, { ...draft, title: draft.title?.trim() || null, percent: byPercent ? draft.percent : null, amount: byPercent ? null : draft.amount }),
		onSuccess: onDone,
	});
	return (
		<div className="flex flex-col gap-4">
			{save.isError ? <Notice tone="danger" role="alert">{save.error.message}</Notice> : null}
			<TextField label={g.codeField} value={draft.code} onChange={(code) => set({ code: code.toUpperCase() })} dir="ltr" maxLength={40} autoComplete="off" isRequired />
			<SelectField label={g.kind} value={kind} onChange={(value) => setKind(String(value ?? "percent"))} options={[{ value: "percent", label: g.percent }, { value: "amount", label: g.amount }]} />
			{byPercent
				? <NumberField label={g.percentField} value={draft.percent ?? undefined} minValue={1} maxValue={90} onChange={(percent) => set({ percent: percent ?? null })} reportWhileTyping hideSteppers />
				: <AmountField label={t.common.amount} value={draft.amount ?? undefined} onChange={(amount) => set({ amount: amount ?? null })} />}
			<SelectField label={g.product} value={draft.product_id ? String(draft.product_id) : ANY} onChange={(value) => set({ product_id: value === ANY || !value ? null : Number(value) })} options={[{ value: ANY, label: g.anyProduct }, ...(catalog.data?.products ?? []).map((one) => ({ value: String(one.id), label: one.title }))]} />
			<DateField label={g.expires} value={draft.expires_on ?? ""} onChange={(value) => set({ expires_on: value || null })} />
			<NumberField label={g.maxUses} value={draft.max_uses ?? undefined} minValue={1} onChange={(value) => set({ max_uses: value ?? null })} reportWhileTyping hideSteppers />
			<TextField label={g.codeTitle} value={draft.title ?? ""} onChange={(title) => set({ title })} maxLength={150} />
			<SwitchField label={g.newOnly} value={draft.new_only} onChange={(new_only) => set({ new_only })} />
			<SwitchField label={g.active} value={draft.active} onChange={(active) => set({ active })} />
			<Button size="lg" isDisabled={draft.code.trim().length < 3 || !(byPercent ? draft.percent : draft.amount)} isPending={save.isPending} onPress={() => save.mutate()}>{t.common.save}</Button>
		</div>
	);
}
