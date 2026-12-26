import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BottomSheet, Button, EmptyState, ErrorState, Notice, NumberField, SectionCard, StatusChip, SwitchField, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { AmountField } from "@/shared/AmountField";
import { formatNumber, formatToman } from "@/shared/format";
import { fill, t } from "@/strings";
import { type Plan, plansQuery, PLATFORM, savePlan } from "./api";

const p = t.platform;

/** «۳۰ روز · تا ۵۰ ورزشکار» */
export function planLine(plan: Pick<Plan, "days" | "athletes">): string {
	return `${fill(p.days, { n: formatNumber(plan.days) })} · ${plan.athletes === null ? p.noLimit : fill(p.upTo, { n: formatNumber(plan.athletes) })}`;
}

export function PlansTab() {
	const { data, isPending, isError, refetch } = useQuery(plansQuery);
	const [open, setOpen] = useState<Plan | "new" | null>(null);
	if (isPending) return null;
	if (isError) return <ErrorState onRetry={() => void refetch()} />;
	return (
		<SectionCard title={p.tabs.plans} description={p.plansHint} actions={data.length ? <Button size="sm" onPress={() => setOpen("new")}>{p.planNew}</Button> : undefined}>
			{data.length === 0 ? <EmptyState title={p.plansNone} description={p.plansNoneHint} action={{ label: p.planNew, onPress: () => setOpen("new") }} /> : (
				<ul className="grid grid-cols-1 gap-3 lg:grid-cols-2">
					{data.map((plan) => (
						<li key={plan.id} className="flex items-center justify-between gap-3 rounded-field border border-border p-4">
							<span className="flex min-w-0 flex-col gap-1">
								<span className="font-medium">{plan.title}</span>
								<span className="text-sm text-muted">{planLine(plan)}</span>
								<span className="font-bold tabular-nums">{formatToman(plan.price)}</span>
								{plan.active ? null : <StatusChip size="sm" tone="neutral" label={p.planOff} />}
							</span>
							<Button size="sm" variant="secondary" aria-label={`${p.edit} ${plan.title}`} onPress={() => setOpen(plan)}>{p.edit}</Button>
						</li>
					))}
				</ul>
			)}
			<BottomSheet isOpen={open !== null} onOpenChange={(isOpen) => !isOpen && setOpen(null)} title={open === "new" ? p.planNew : p.planEdit}>
				{open ? <PlanForm key={open === "new" ? "new" : open.id} plan={open === "new" ? null : open} onDone={() => setOpen(null)} /> : null}
			</BottomSheet>
		</SectionCard>
	);
}

function PlanForm({ plan, onDone }: { plan: Plan | null; onDone: () => void }) {
	const queryClient = useQueryClient();
	const [title, setTitle] = useState(plan?.title ?? "");
	const [description, setDescription] = useState(plan?.description ?? "");
	const [price, setPrice] = useState(plan?.price);
	const [days, setDays] = useState<number | undefined>(plan?.days ?? 30);
	const [athletes, setAthletes] = useState<number | undefined>(plan?.athletes ?? undefined);
	const [active, setActive] = useState(plan?.active ?? true);
	const save = useMutation({
		mutationFn: () => savePlan(plan?.id ?? null, { title: title.trim(), description: description.trim() || null, price: price ?? 0, days: days ?? 0, athletes: athletes ?? null, active }),
		onSuccess: async () => { await queryClient.invalidateQueries({ queryKey: PLATFORM }); onDone(); },
	});
	return (
		<div className="flex flex-col gap-4">
			{save.isError ? <Notice tone="danger" role="alert">{save.error.message}</Notice> : null}
			<TextField label={p.planTitle} value={title} onChange={setTitle} maxLength={120} isRequired />
			<TextField label={p.planText} value={description} onChange={setDescription} maxLength={300} />
			<AmountField label={p.planPrice} value={price} onChange={setPrice} />
			<NumberField label={p.planDays} value={days} onChange={setDays} minValue={1} maxValue={730} reportWhileTyping hideSteppers />
			<NumberField label={p.planAthletes} description={p.planAthletesHint} value={athletes} onChange={setAthletes} minValue={1} reportWhileTyping hideSteppers />
			<SwitchField label={p.planActive} value={active} onChange={setActive} />
			<Button size="lg" isDisabled={!title.trim() || !price || !days} isPending={save.isPending} onPress={() => save.mutate()}>{t.common.save}</Button>
		</div>
	);
}
