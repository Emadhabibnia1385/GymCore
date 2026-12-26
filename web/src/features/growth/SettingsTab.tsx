import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, ErrorState, Notice, NumberField, PageSkeleton, SectionCard, SelectField, SwitchField } from "@nyxon/nasim";
import { useState } from "react";
import { AmountField } from "@/shared/AmountField";
import { t } from "@/strings";
import { type GrowthSettings, growthSettingsQuery, saveGrowthSettings } from "./api";

const g = t.growth;

export function SettingsTab() {
	const { data, isPending, isError, refetch } = useQuery(growthSettingsQuery);
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState onRetry={() => void refetch()} />;
	return <Form saved={data} />;
}

function Form({ saved }: { saved: GrowthSettings }) {
	const queryClient = useQueryClient();
	const [draft, setDraft] = useState(saved);
	const set = (patch: Partial<GrowthSettings>) => { save.reset(); setDraft((now) => ({ ...now, ...patch })); };
	const save = useMutation({
		mutationFn: () => saveGrowthSettings(draft),
		onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin"] }),
	});
	return (
		<>
			<div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-2">
				<SectionCard title={g.referral} description={g.referralHint}>
					<div className="flex flex-col gap-4">
						<SwitchField label={g.referralOn} value={draft.referral_on} onChange={(referral_on) => set({ referral_on })} />
						<NumberField label={g.friendPercent} value={draft.friend_percent} minValue={1} maxValue={90} onChange={(value) => set({ friend_percent: value ?? 1 })} />
						<NumberField label={g.rewardPercent} description={g.rewardHint} value={draft.reward_percent} minValue={0} maxValue={90} onChange={(value) => set({ reward_percent: value ?? 0 })} />
					</div>
				</SectionCard>
				<SectionCard title={g.checkin} description={g.checkinHint}>
					<div className="flex flex-col gap-4">
						<SwitchField label={g.checkinOn} value={draft.checkin_on} onChange={(checkin_on) => set({ checkin_on })} />
						<SelectField label={g.checkinDay} value={String(draft.checkin_day)} onChange={(value) => set({ checkin_day: Number(value ?? 6) })} options={t.weekdays.map((label, index) => ({ value: String(index), label }))} />
					</div>
				</SectionCard>
				<SectionCard title={g.other}>
					<div className="flex flex-col gap-4">
						<AmountField label={g.salesGoal} value={draft.sales_goal || undefined} onChange={(value) => set({ sales_goal: value ?? 0 })} />
						<NumberField label={g.quietDays} value={draft.quiet_days} minValue={3} maxValue={90} onChange={(value) => set({ quiet_days: value ?? 14 })} />
					</div>
				</SectionCard>
			</div>
			{save.isError ? <Notice tone="danger" role="alert">{save.error.message}</Notice> : null}
			{save.isSuccess ? <Notice tone="success" role="status">{g.saved}</Notice> : null}
			<div><Button size="lg" isPending={save.isPending} onPress={() => save.mutate()}>{t.common.save}</Button></div>
		</>
	);
}
