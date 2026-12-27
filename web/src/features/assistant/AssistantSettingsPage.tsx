import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, EmptyState, ErrorState, LinkButton, Notice, NumberField, PageHeader, PageSkeleton, SecretField, SectionCard, SelectField, StatusChip, SwitchField, TextAreaField, TextField } from "@nyxon/nasim";
import { useState } from "react";
import TrashIcon from "~icons/solar/trash-bin-minimalistic-linear";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { addNote, type Config, type ConfigChange, configQuery, notesQuery, type Provider, removeNote, saveConfig, testConfig, type Usage } from "./api";

const s = t.assistantSetup;

export function AssistantSettingsPage() {
	const { data, isPending, isError, refetch } = useQuery(configQuery);
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState as="h1" onRetry={() => void refetch()} />;
	return (
		<div className="flex flex-col gap-4">
			<PageHeader title={s.title} description={s.hint} actions={<LinkButton href="/assistant" variant="secondary">{s.talk}</LinkButton>} />
			<div className="grid grid-cols-1 items-start gap-4 xl:grid-cols-2">
				<Form config={data} />
				<div className="flex min-w-0 flex-col gap-4">
					<SectionCard title={s.usage}>
						<dl className="flex flex-col gap-4">
							<UsageRow label={s.coach} usage={data.coach_usage} />
							<UsageRow label={s.student} usage={data.student_usage} />
						</dl>
					</SectionCard>
					<Notes />
				</div>
			</div>
		</div>
	);
}

const choices = ({ provider, model, student_model, base_url, name, rules, students, daily, monthly }: Config): ConfigChange => ({ provider, model, student_model, base_url, name, rules, students, daily, monthly });

function Form({ config }: { config: Config }) {
	const queryClient = useQueryClient();
	const [form, setForm] = useState<ConfigChange>(() => choices(config));
	const [secret, setSecret] = useState(0); // a saved key closes its field
	const save = useMutation({
		mutationFn: () => saveConfig(form),
		onSuccess: (saved) => {
			queryClient.setQueryData(configQuery.queryKey, saved);
			setForm(choices(saved));
			setSecret((n) => n + 1);
			for (const side of ["coach", "student"]) void queryClient.invalidateQueries({ queryKey: ["assistant", side], exact: true });
		},
	});
	const test = useMutation({ mutationFn: testConfig });
	const set = (change: Partial<ConfigChange>) => { save.reset(); test.reset(); setForm((now) => ({ ...now, ...change })); };
	const isChanged = JSON.stringify(form) !== JSON.stringify(choices(config));
	const own = form.provider === "anthropic";
	return (
		<div className="flex min-w-0 flex-col gap-4">
			<SectionCard title={s.service} description={s.serviceHint} actions={<StatusChip tone={config.ready ? "success" : "warning"} label={config.ready ? s.ready : s.off} />}>
				<div className="flex flex-col gap-4">
					<SelectField label={s.provider} value={form.provider} onChange={(value) => set({ provider: (value ?? "anthropic") as Provider })} options={(["anthropic", "openai"] as const).map((value) => ({ value, label: s.providers[value] }))} />
					<SecretField key={secret} label={s.key} description={s.keyFrom[form.provider]} isSet={config.has_key} maskedHint={`••••${config.key_hint}`} value={form.key} onChange={(key) => set({ key })} />
					<TextField label={s.model} description={own ? <Default model={config.default_model} /> : s.modelTyped} value={form.model} onChange={(model) => set({ model })} dir="ltr" maxLength={100} />
					<TextField label={s.studentModel} description={own ? <Default model={config.default_student_model} /> : s.studentModelTyped} value={form.student_model} onChange={(student_model) => set({ student_model })} dir="ltr" maxLength={100} />
					<TextField label={s.address} description={s.addressHint} value={form.base_url} onChange={(base_url) => set({ base_url })} dir="ltr" inputMode="url" maxLength={300} />
				</div>
			</SectionCard>
			<SectionCard title={s.voice} description={s.voiceHint} actions={<StatusChip tone={config.has_voice_key ? "success" : "neutral"} label={config.has_voice_key ? s.voiceReady : s.off} />}>
				<div className="flex flex-col gap-4">
					<SecretField key={secret} label={s.voiceKey} description={s.voiceKeyFrom} isSet={config.has_voice_key} maskedHint={`••••${config.voice_key_hint}`} value={form.voice_key} onChange={(voice_key) => set({ voice_key })} />
					<Notice tone="info">{s.voicePaid}</Notice>
				</div>
			</SectionCard>
			<SectionCard title={s.manner}>
				<div className="flex flex-col gap-4">
					<TextField label={s.name} description={s.nameHint} value={form.name} onChange={(name) => set({ name })} maxLength={60} />
					<TextAreaField label={s.rules} description={s.rulesHint} value={form.rules} onChange={(rules) => set({ rules })} rows={5} maxLength={3000} />
				</div>
			</SectionCard>
			<SectionCard title={s.students} description={s.studentsHint}>
				<div className="flex flex-col gap-4">
					<SwitchField label={s.open} value={form.students} onChange={(students) => set({ students })} />
					<NumberField label={s.daily} value={form.daily} onChange={(daily) => set({ daily: daily ?? 1 })} minValue={1} maxValue={500} />
					<NumberField label={s.monthly} description={s.monthlyHint} value={form.monthly} onChange={(monthly) => set({ monthly: monthly ?? 1 })} minValue={1} maxValue={1_000_000} />
				</div>
			</SectionCard>
			{save.isError ? <Notice tone="danger" role="alert">{save.error.message}</Notice> : null}
			{save.isSuccess && !isChanged && test.isIdle ? <Notice tone="success" role="status">{s.saved}</Notice> : null}
			{test.isError ? <Notice tone="danger" role="alert">{test.error.message}</Notice> : null}
			{test.isSuccess ? <Notice tone="success" role="status">{test.data.message}</Notice> : null}
			<div className="flex flex-wrap items-center gap-3">
				<Button size="lg" isDisabled={!isChanged} isPending={save.isPending} onPress={() => save.mutate()}>{t.common.save}</Button>
				<Button size="lg" variant="secondary" isDisabled={!config.ready || isChanged} isPending={test.isPending} onPress={() => { save.reset(); test.mutate(); }}>{s.test}</Button>
				{config.ready && isChanged ? <span className="text-sm text-muted">{s.testFirst}</span> : null}
			</div>
		</div>
	);
}

/** In the code font: the panel's own would draw the digits of a model's name in Persian. */
function Default({ model }: { model: string }) {
	return <>{s.modelDefault} <code dir="ltr" className="font-mono">{model}</code></>;
}

function UsageRow({ label, usage }: { label: string; usage: Usage }) {
	const cached = usage.tokens_in ? usage.tokens_cached / usage.tokens_in : 0;
	return (
		<div className="flex flex-col gap-1">
			<dt className="flex justify-between gap-2 font-medium"><span>{label}</span><span className="tabular-nums">{fill(s.questions, { n: formatNumber(usage.questions) })}</span></dt>
			<dd className="text-sm text-muted tabular-nums">{fill(s.tokens, { input: formatNumber(usage.tokens_in), cached: new Intl.NumberFormat("fa-IR", { style: "percent" }).format(cached), output: formatNumber(usage.tokens_out) })}</dd>
		</div>
	);
}

function Notes() {
	const queryClient = useQueryClient();
	const { data, isError, refetch } = useQuery(notesQuery);
	const [text, setText] = useState("");
	const onSuccess = (rows: NonNullable<typeof data>) => queryClient.setQueryData(notesQuery.queryKey, rows);
	const add = useMutation({ mutationFn: addNote, onSuccess: (rows) => { onSuccess(rows); setText(""); } });
	const remove = useMutation({ mutationFn: removeNote, onSuccess });
	const error = add.error ?? remove.error;
	return (
		<SectionCard title={s.notes} description={s.notesHint}>
			<div className="flex flex-col gap-4">
				{error ? <Notice tone="danger" role="alert">{error.message}</Notice> : null}
				{isError ? <ErrorState onRetry={() => void refetch()} /> : null}
				{data?.length === 0 ? <EmptyState title={s.noNotes} description={s.noNotesHint} /> : null}
				{data?.length ? (
					<ul className="flex flex-col divide-y divide-separator">
						{data.map((note) => (
							<li key={note.id} className="flex items-center justify-between gap-2 py-2">
								<span className="flex min-w-0 flex-col"><span className="break-words">{note.text}</span><span className="text-xs text-muted">{note.date}</span></span>
								<Button isIconOnly variant="ghost" className="size-11 shrink-0" aria-label={s.removeNote} isPending={remove.isPending && remove.variables === note.id} onPress={() => remove.mutate(note.id)}><TrashIcon /></Button>
							</li>
						))}
					</ul>
				) : null}
				<TextField label={s.newNote} value={text} onChange={setText} maxLength={400} />
				<Button className="self-start" variant="secondary" isDisabled={!text.trim()} isPending={add.isPending} onPress={() => add.mutate(text)}>{s.addNote}</Button>
			</div>
		</SectionCard>
	);
}
