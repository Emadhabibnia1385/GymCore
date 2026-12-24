import { SectionCard } from "@nyxon/nasim";
import { Link } from "@tanstack/react-router";
import { useState } from "react";
import { type Picked, StudentPicker } from "@/features/workouts";
import { t } from "@/strings";
import { FoodBank } from "./FoodBank";
import { NutritionTab } from "./NutritionTab";

/** The calculator from the programs page: first who it is for. */
export function NutritionPicker({ person }: { person: Picked | null }) {
	const [student, setStudent] = useState(person);
	return (
		<div className="flex flex-col gap-4">
			<SectionCard title={t.nutrition.title} description={t.nutrition.hint} actions={<Link to="/nutrition-rules" className="text-sm text-accent underline">{t.rules.title}</Link>}>
				<StudentPicker value={student} onChange={setStudent} />
			</SectionCard>
			{student ? <NutritionTab person={student.id} name={student.name} /> : null}
			<FoodBank />
		</div>
	);
}
