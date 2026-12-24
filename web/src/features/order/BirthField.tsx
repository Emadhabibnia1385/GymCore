import { SelectField } from "@nyxon/nasim";
import { useState } from "react";
import { t } from "@/strings";
import { type BirthParts, isoOf, partsOf, thisYear } from "./birth";

const o = t.order;
const plain = new Intl.NumberFormat("fa-IR", { useGrouping: false });
const range = (from: number, count: number, step = 1) => Array.from({ length: count }, (_, index) => {
	const value = from + index * step;
	return { value: String(value), label: plain.format(value) };
});

/** Three lists: on a phone, and for a year decades ago, quicker than a calendar. */
export function BirthField({ value, onChange }: { value: string | null; onChange: (iso: string | null) => void }) {
	const [parts, setParts] = useState<BirthParts>(() => partsOf(value));
	const pick = (patch: Partial<BirthParts>) => {
		const next = { ...parts, ...patch };
		setParts(next);
		onChange(isoOf(next));
	};
	const field = (key: keyof BirthParts, label: string, options: { value: string; label: string }[]) => (
		<SelectField label={label} placeholder="—" isRequired value={parts[key] ? String(parts[key]) : null} onChange={(next) => pick({ [key]: next ? Number(next) : null })} options={options} />
	);
	const impossible = parts.year && parts.month && parts.day && !isoOf(parts);
	return (
		<fieldset className="flex flex-col gap-2 sm:col-span-2">
			<legend className="mb-2 text-sm font-medium">{t.body.birth}</legend>
			<div className="grid grid-cols-3 gap-2">
				{field("day", o.day, range(1, 31))}
				{field("month", o.month, o.months.map((label, index) => ({ value: String(index + 1), label })))}
				{field("year", o.year, range(thisYear() - 5, 95, -1))}
			</div>
			{impossible ? <p role="alert" className="text-sm text-danger">{o.badDay}</p> : null}
		</fieldset>
	);
}
