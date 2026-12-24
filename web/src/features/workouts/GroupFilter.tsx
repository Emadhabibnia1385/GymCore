import { SelectField } from "@nyxon/nasim";
import { t } from "@/strings";
import { EQUIPMENT, type EquipmentChoice, type Groups, MUSCLES, type MuscleChoice } from "./groups";

const b = t.workouts.bank;
const MUSCLE_OPTIONS = [{ value: "all", label: t.workouts.all }, ...MUSCLES.map((value) => ({ value, label: b.muscles[value] })), { value: "NONE", label: b.noGroup }];
const EQUIPMENT_OPTIONS = [
	{ value: "all", label: b.anyTool },
	{ value: "ANY_MACHINE", label: b.anyMachine },
	{ value: "NO_MACHINE", label: b.noMachine },
	...EQUIPMENT.map((value) => ({ value, label: b.equipment[value] })),
];

/** Two boxes, the muscle and the tool, small enough to stand beside a search box. */
export function GroupSelects({ value, onChange }: { value: Groups; onChange: (value: Groups) => void }) {
	return (
		<div className="grid w-full grid-cols-2 gap-3 md:w-80">
			<SelectField label={b.muscle} value={value.muscle} onChange={(muscle) => onChange({ ...value, muscle: (muscle ?? "all") as MuscleChoice })} options={MUSCLE_OPTIONS} />
			<SelectField label={b.tool} value={value.equipment} onChange={(equipment) => onChange({ ...value, equipment: (equipment ?? "all") as EquipmentChoice })} options={EQUIPMENT_OPTIONS} />
		</div>
	);
}
