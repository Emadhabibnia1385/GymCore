import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, ConfirmDialog, EmptyState, ErrorState, LtrText, Notice, PageHeader, PageSkeleton, SectionCard, SelectField, StatusChip, SwitchField, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { FigureField } from "@/shared/FigureField";
import { fill, t } from "@/strings";
import { connectSms, disconnectSms, type Sms, type SmsName, smsQuery, switchSms, testSms } from "./api";
import { SMS_TONE } from "./tone";

const s = t.sms;

/** The coach's own SMS panel, for athletes who have neither bot. */
export function SmsPage() {
	const { data, isPending, isError, refetch } = useQuery(smsQuery);
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState as="h1" onRetry={() => void refetch()} />;
	return (
		<div className="flex flex-col gap-4">
			<PageHeader title={s.title} description={s.hint} />
			{data.problem ? <Notice tone="danger" role="alert">{fill(s.problem, { why: data.problem })}</Notice> : null}
			<div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-2">
				<div className="flex min-w-0 flex-col gap-4">
					<Connection data={data} />
					{data.key_end ? <><Limits key={data.daily} data={data} /><Test /></> : null}
				</div>
				<SectionCard title={s.recent}>
					{data.rows.length === 0 ? <EmptyState title={s.none} /> : (
						<ul className="flex flex-col gap-3">
							{data.rows.map((row) => (
								<li key={row.id} className="flex flex-col gap-2 rounded-field border border-border p-3">
									<div className="flex items-start justify-between gap-3">
										<span className="flex min-w-0 flex-col"><span className="font-medium">{row.name}</span><span className="text-sm text-muted">{row.date} · {fill(s.parts, { n: row.parts })}</span></span>
										<StatusChip size="sm" tone={SMS_TONE[row.status]} label={row.status_label} />
									</div>
									<p className="whitespace-pre-line break-words text-sm">{row.text}</p>
									{row.error ? <Notice tone="warning">{row.error}</Notice> : null}
								</li>
							))}
						</ul>
					)}
				</SectionCard>
			</div>
		</div>
	);
}

function Connection({ data }: { data: Sms }) {
	const queryClient = useQueryClient();
	const [provider, setProvider] = useState<SmsName>(data.provider || "kavenegar");
	const [key, setKey] = useState("");
	const [line, setLine] = useState(data.line);
	const [isChanging, setChanging] = useState(false);
	const [isRemoving, setRemoving] = useState(false);
	const save = useMutation({ mutationFn: connectSms, onSuccess: async () => { setKey(""); setChanging(false); await queryClient.invalidateQueries({ queryKey: smsQuery.queryKey }); } });
	const remove = useMutation({ mutationFn: disconnectSms, onSuccess: (saved) => { save.reset(); setLine(""); queryClient.setQueryData(smsQuery.queryKey, saved); }, onSettled: () => setRemoving(false) });
	const error = save.error ?? remove.error;
	return (
		<SectionCard title={s.connection} actions={<StatusChip size="sm" tone={data.on ? "success" : "neutral"} label={data.on ? t.gateway.on : t.gateway.off} />}>
			<div className="flex flex-col gap-4">
				{error ? <Notice tone="danger" role="alert">{error.message}</Notice> : null}
				{save.data ? <Notice tone="success" role="status">{save.data.message}</Notice> : null}
				{data.key_end && !isChanging ? (
					<>
						<p>{s.names[data.provider as SmsName]} · {s.line} <LtrText>{data.line}</LtrText></p>
						<div className="flex flex-wrap gap-2">
							<Button size="sm" variant="secondary" onPress={() => setChanging(true)}>{t.gateway.change}</Button>
							<Button size="sm" variant="danger-soft" onPress={() => setRemoving(true)}>{t.gateway.remove}</Button>
						</div>
					</>
				) : (
					<>
						<SelectField label={s.provider} value={provider} onChange={(value) => setProvider(value as SmsName)} options={(["kavenegar", "smsir"] as const).map((value) => ({ value, label: s.names[value] }))} />
						<ol className="flex list-decimal flex-col gap-2 ps-5 text-sm text-muted">{s.steps.map((step) => <li key={step}>{step}</li>)}</ol>
						<TextField label={s.key} value={key} onChange={setKey} type="password" dir="ltr" autoComplete="off" maxLength={300} />
						<TextField label={s.line} description={s.lineHint} value={line} onChange={setLine} dir="ltr" inputMode="numeric" maxLength={30} />
						<div className="flex flex-wrap gap-2">
							<Button isDisabled={key.trim().length < 10 || !line.trim()} isPending={save.isPending} onPress={() => save.mutate({ provider, key: key.trim(), line: line.trim() })}>{t.gateway.connect}</Button>
							{isChanging ? <Button variant="secondary" onPress={() => { setChanging(false); setKey(""); }}>{t.common.cancel}</Button> : null}
						</div>
					</>
				)}
			</div>
			<ConfirmDialog isOpen={isRemoving} onOpenChange={setRemoving} tone="danger" title={s.removeTitle} description={s.removeBody} confirmLabel={t.gateway.remove} isPending={remove.isPending} onConfirm={() => remove.mutate()} />
		</SectionCard>
	);
}

function Limits({ data }: { data: Sms }) {
	const queryClient = useQueryClient();
	const [daily, setDaily] = useState<number | null>(data.daily);
	const save = useMutation({ mutationFn: switchSms, onSuccess: (saved) => queryClient.setQueryData(smsQuery.queryKey, saved) });
	return (
		<SectionCard title={s.sending} description={s.sendingHint}>
			<div className="flex flex-col gap-4">
				{save.isError ? <Notice tone="danger" role="alert">{save.error.message}</Notice> : null}
				<SwitchField label={s.turnOn} value={save.isPending ? save.variables.on : data.on} onChange={(on) => save.mutate({ on, daily: data.daily })} />
				<FigureField label={s.daily} value={daily} onChange={setDaily} min={1} max={5000} />
				<p className="text-sm text-muted">{fill(s.dailyHint, { n: data.today })}</p>
				{daily && daily !== data.daily ? <Button size="sm" className="self-start" isPending={save.isPending} onPress={() => save.mutate({ on: data.on, daily })}>{t.common.save}</Button> : null}
			</div>
		</SectionCard>
	);
}

function Test() {
	const [phone, setPhone] = useState("");
	const send = useMutation({ mutationFn: () => testSms(phone.trim()) });
	return (
		<SectionCard title={s.test} description={s.testHint}>
			<div className="flex flex-col gap-4">
				{send.isError ? <Notice tone="danger" role="alert">{send.error.message}</Notice> : null}
				{send.data ? <Notice tone="success" role="status">{send.data.message}</Notice> : null}
				<TextField label={s.phone} value={phone} onChange={setPhone} dir="ltr" inputMode="tel" maxLength={40} />
				<Button size="sm" className="self-start" isDisabled={phone.trim().length < 10} isPending={send.isPending} onPress={() => send.mutate()}>{s.sendTest}</Button>
			</div>
		</SectionCard>
	);
}
