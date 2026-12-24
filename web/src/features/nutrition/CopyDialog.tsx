import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { Button, Modal, Notice, SwitchField } from "@nyxon/nasim";
import { useState } from "react";
import { bodyQuery } from "@/features/body";
import { type Picked, StudentPicker } from "@/features/workouts";
import { fill, t } from "@/strings";
import { nutritionQuery, type NutritionPlan, rulesQuery, saveNutrition, saveWeek, weeksQuery } from "./api";
import { startDraft, toBody } from "./form";
import { scaleWeek } from "./scale";
import { targetOf } from "./WeekBars";

const w = t.nutrition.week;

/** The same week for another student, or this one's next month, as an unsent plan on their own calories. */
export function CopyDialog({ plan, onClose }: { plan: NutritionPlan; onClose: () => void }) {
	const queryClient = useQueryClient();
	const navigate = useNavigate();
	const [student, setStudent] = useState<Picked | null>(null);
	const [fit, setFit] = useState(true);
	const copy = useMutation({
		mutationFn: async (to: Picked) => {
			const [plans, body, rules] = await Promise.all([queryClient.fetchQuery(nutritionQuery(to.id)), queryClient.fetchQuery(bodyQuery(to.id)), queryClient.fetchQuery(rulesQuery)]);
			const last = plans[0];
			// Figures the coach has just worked out and not used yet are what this week is for.
			let made = last && !last.week && !last.sent ? last : null;
			if (!made) {
				const draft = startDraft(body.profile, body.measurements, last, rules);
				const request = toBody(last ? draft : { ...draft, training: plan.training, hasRest: plan.rest !== null, rest: plan.rest ?? draft.rest });
				if (!request) throw new Error(fill(w.copyMissing, { name: to.name }));
				made = await saveNutrition(to.id, request);
			}
			const { id, result } = made;
			await saveWeek(id, { title: plan.title, note: plan.note, week: fit && plan.week ? scaleWeek(plan.week, (day) => targetOf(day, result).calories) : plan.week });
			return id;
		},
		onSuccess: async (id) => {
			await Promise.all([["admin", "nutrition"], weeksQuery.queryKey].map((queryKey) => queryClient.invalidateQueries({ queryKey })));
			onClose();
			await navigate({ to: "/plans/nutrition/$id", params: { id: String(id) } });
		},
	});
	return (
		<Modal isOpen onOpenChange={(isOpen) => !isOpen && onClose()} title={w.copyTitle} description={w.copyHint} isBusy={copy.isPending} footer={<Button isDisabled={!student} isPending={copy.isPending} onPress={() => student && copy.mutate(student)}>{t.workouts.copyGo}</Button>}>
			<div className="flex min-h-64 flex-col gap-4">
				{copy.isError ? <Notice tone="danger" role="alert">{copy.error.message}</Notice> : null}
				<StudentPicker value={student} onChange={setStudent} />
				<SwitchField label={w.fit} description={w.fitHint} value={fit} onChange={setFit} />
			</div>
		</Modal>
	);
}
