import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, CopyField, ErrorState, Notice, NumberField, SectionCard, SwitchField, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { GatewayConnection } from "@/features/selling";
import { t } from "@/strings";
import { connectPlatformGateway, disconnectPlatformGateway, overviewQuery, PLATFORM, platformGatewayQuery, type PlatformSettings, saveSettings, settingsQuery, switchPlatformGateway } from "./api";

const p = t.platform;

export function SettingsTab() {
	const { data, isPending, isError, refetch } = useQuery(settingsQuery);
	if (isPending) return null;
	if (isError) return <ErrorState onRetry={() => void refetch()} />;
	return (
		<div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-2">
			<Form saved={data} />
			<PlatformGateway />
		</div>
	);
}

/** Where coaches pay for their subscription: the owner's gateway, apart from their own gym's. */
function PlatformGateway() {
	const queryClient = useQueryClient();
	const { data } = useQuery(platformGatewayQuery);
	if (!data) return null;
	return (
		<GatewayConnection
			data={data}
			calls={{ connect: connectPlatformGateway, turn: switchPlatformGateway, disconnect: disconnectPlatformGateway }}
			onSaved={(saved) => { queryClient.setQueryData(platformGatewayQuery.queryKey, saved); void queryClient.invalidateQueries({ queryKey: overviewQuery.queryKey }); }}
			turnOn={p.gatewayOn}
			turnOnHint={p.gatewayOnHint}
			removeBody={p.gatewayRemove}
		/>
	);
}

function Form({ saved }: { saved: PlatformSettings }) {
	const queryClient = useQueryClient();
	const [draft, setDraft] = useState(saved);
	const set = (change: Partial<PlatformSettings>) => setDraft((now) => ({ ...now, ...change }));
	const save = useMutation({ mutationFn: () => saveSettings(draft), onSuccess: () => queryClient.invalidateQueries({ queryKey: PLATFORM }) });
	const days = (key: "trial_days" | "grace_days" | "close_days" | "signup_daily") => ({
		value: draft[key] === "" ? undefined : Number(draft[key]),
		onChange: (value: number | undefined) => set({ [key]: value === undefined || Number.isNaN(value) ? "" : String(value) }),
		minValue: 0, maxValue: 365, reportWhileTyping: true, hideSteppers: true,
	});
	return (
		<SectionCard title={p.tabs.settings}>
			<div className="flex flex-col gap-4">
				{save.isError ? <Notice tone="danger" role="alert">{save.error.message}</Notice> : null}
				{save.isSuccess ? <Notice tone="success" role="status">{p.saved}</Notice> : null}
				<SwitchField label={p.sales} description={p.salesHint} value={draft.sales_open === "1"} onChange={(isOn) => set({ sales_open: isOn ? "1" : "0" })} />
				<SwitchField label={p.signup} description={p.signupHint} value={draft.signup_open === "1"} onChange={(isOn) => set({ signup_open: isOn ? "1" : "0" })} />
				{draft.signup_open === "1" ? <NumberField label={p.signupDaily} description={p.signupDailyHint} {...days("signup_daily")} /> : null}
				{saved.signup_open === "1" ? <CopyField label={p.signupLink} value={`${window.location.origin}/start`} /> : null}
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
