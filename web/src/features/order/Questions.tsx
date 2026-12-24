import { SelectField, TextAreaField, TextField } from "@nyxon/nasim";
import type { Answers, OrderForm } from "./api";

type Props = { questions: OrderForm["questions"]; answers: Answers; onChange: (next: Answers) => void };

/** The coach's own questions, each as its kind asks. */
export function Questions({ questions, answers, onChange }: Props) {
	return (
		<div className="flex flex-col gap-5">
			{questions.map((one) => {
				const value = answers[one.id];
				const text = typeof value === "string" ? value : "";
				const picked = Array.isArray(value) ? value : [];
				const set = (next: string | string[]) => onChange({ ...answers, [one.id]: next });
				if (one.kind === "MULTI") {
					return (
						<fieldset key={one.id} className="flex flex-col gap-2">
							<legend className="mb-2 text-sm font-medium">{one.label}{one.required ? " *" : ""}</legend>
							<div className="flex flex-wrap gap-2">
								{one.options.map((option) => {
									const on = picked.includes(option);
									return (
										<button key={option} type="button" aria-pressed={on} onClick={() => set(on ? picked.filter((item) => item !== option) : [...picked, option])} className={`min-h-11 rounded-field border px-3 text-sm outline-none transition-colors focus-visible:ring-2 focus-visible:ring-accent ${on ? "border-accent bg-accent/15 font-medium text-accent" : "border-border text-muted hover:bg-surface-secondary"}`}>{option}</button>
									);
								})}
							</div>
						</fieldset>
					);
				}
				if (one.kind === "CHOICE") return <SelectField key={one.id} label={one.label} isRequired={one.required} value={text || null} onChange={(next) => set(String(next ?? ""))} options={one.options.map((option) => ({ value: option, label: option }))} />;
				if (one.kind === "LONG") return <TextAreaField key={one.id} label={one.label} isRequired={one.required} value={text} onChange={set} rows={3} maxLength={3000} />;
				return <TextField key={one.id} label={one.label} isRequired={one.required} value={text} onChange={set} maxLength={300} />;
			})}
		</div>
	);
}
