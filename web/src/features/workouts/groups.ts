import type { Exercise } from "./api";

/** The codes of app/services/exercises.py, in the order shown. */
export const MUSCLES = ["CHEST", "BACK", "SHOULDERS", "BICEPS", "TRICEPS", "FOREARMS", "ABS", "GLUTES", "QUADS", "HAMSTRINGS", "CALVES", "NECK", "CARDIO", "STRETCH"] as const;
export const EQUIPMENT = ["MACHINE", "CABLE", "BARBELL", "DUMBBELL", "KETTLEBELL", "BAND", "SUSPENSION", "BODYWEIGHT", "OTHER"] as const;
export type Muscle = (typeof MUSCLES)[number];
export type Equipment = (typeof EQUIPMENT)[number];
/** Besides one tool: any machine of the gym, or none of them. NONE is an exercise nobody has grouped yet. */
export type MuscleChoice = "all" | Muscle | "NONE";
export type EquipmentChoice = "all" | "ANY_MACHINE" | "NO_MACHINE" | Equipment;
export type Groups = { muscle: MuscleChoice; equipment: EquipmentChoice };
export const ALL_GROUPS: Groups = { muscle: "all", equipment: "all" };

type Grouped = Pick<Exercise, "muscles" | "equipment">;
const onMachine = (row: Grouped) => row.equipment.includes("MACHINE") || row.equipment.includes("CABLE");

export function inGroups(row: Grouped, { muscle, equipment }: Groups): boolean {
	const trains = muscle === "all" || (muscle === "NONE" ? row.muscles.length === 0 : row.muscles.includes(muscle));
	if (!trains || equipment === "all") return trains;
	if (equipment === "ANY_MACHINE") return onMachine(row);
	// An exercise whose tool is not known is in neither half.
	if (equipment === "NO_MACHINE") return row.equipment.length > 0 && !onMachine(row);
	return row.equipment.includes(equipment);
}
