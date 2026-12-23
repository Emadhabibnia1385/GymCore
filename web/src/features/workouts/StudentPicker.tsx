import { useQuery } from "@tanstack/react-query";
import { Button, SearchPicker } from "@nyxon/nasim";
import { studentsQuery } from "@/features/students/api";
import { fill, t } from "@/strings";

const w = t.workouts;
export type Picked = { id: number; name: string };

/** One student, found by name. */
export function StudentPicker({ value, onChange }: { value: Picked | null; onChange: (person: Picked | null) => void }) {
	const students = useQuery(studentsQuery(null, ""));
	if (value) {
		return (
			<div className="flex items-center justify-between gap-3 rounded-field border border-border bg-surface-secondary p-3">
				<span className="min-w-0 truncate font-medium">{fill(w.chosen, { name: value.name })}</span>
				<Button size="sm" variant="secondary" onPress={() => onChange(null)}>{w.change}</Button>
			</div>
		);
	}
	return (
		<SearchPicker
			label={w.student}
			placeholder={w.studentSearch}
			items={(students.data?.rows ?? []).map((row) => ({ id: String(row.id), label: row.name, description: row.phone ?? undefined, image: "" }))}
			onPick={(row) => onChange({ id: Number(row.id), name: row.label })}
		/>
	);
}
