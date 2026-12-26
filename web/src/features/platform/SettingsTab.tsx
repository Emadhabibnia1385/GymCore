import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, ErrorState, Notice, NumberField, SectionCard, SwitchField, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { t } from "@/strings";
import { PLATFORM, type PlatformSettings, saveSettings, settingsQuery } from "./api";

const p = t.platform;

export function SettingsTab() {
	const { data, isPending, isError, refetch } = useQuery(settingsQuery);
	if (isPending) return null;
	if (isError) return <ErrorState onRetry={() => void refetch()} />;
	return <Form saved={data} />;
}

function Form({ saved }: { saved: PlatformSettings }) {
	const queryClient = useQueryClient();
	const [draft, setDraft] = useState(saved);
	const set = (change: Partial<PlatformSettings>) => setDraft((now) => ({ ...now, ...change }));
	const save = useMutation({ mutationFn: () => saveSettings(draft), onSuccess: () => queryClient.invalidateQueries({ queryKey: PLATFORM }) });
	const days = (key: "trial_days" | "grace_days" | "close_days") => ({
		value: draft[key] === "" ? undefined : Number(draft[key]),
		onChange: (value: number | undefined) => set({ [key]: value === undefined || Number.isNaN(value) ? "" : String(value) }),
		minValue: 0, maxValue: 365, reportWhileTyping: true, hideSteppers: true,
	});
	return (
		<SectionCard title={p.tabs.settings}>
			<div className="flex max-w-xl flex-col gap-4">
				{save.isError ? <Notice tone="danger" role="alert">{save.error.message}</Notice> : null}
				{save.isSuccess ? <Notice tone="success" role="status">{p.saved}</Notice> : null}
				<SwitchField label={p.sales} description={p.salesHint} value={draft.sales_open === "1"} onChange={(isOn) => set({ sales_open: isOn ? "1" : "0" })} />
				<TextField label={p.card} value={draft.card_number} onChange={(card_number) => set({ card_number })} dir="ltr" inputMode="numeric" maxLength={24} autoComplete="off" />
				<TextField label={p.cardName} value={draft.card_name} onChange={(card_name) => set({ card_name })} maxLength={80} autoComplete="off" />
				<TextField label={p.support} description={p.supportHint} value={draft.support} onChange={(support) => set({ support })} dir="ltr" maxLength={80} />
				<NumberField label={p.trialDays} {...days("trial_days")} />
				<NumberField label={p.graceDays} description={p.graceHint} {...days("grace_days")} />
				<NumberField label={p.closeDays} description={p.closeHint} {...days("close_days")} />
				<Button size="lg" isPending={save.isPending} onPress={() => save.mutate()}>{t.common.save}</Button>
			</div>
		</SectionCard>
	);
}
