import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, ErrorState, LinkList, Notice, PageHeader, PageSkeleton, RadioGroupField, SectionCard, StatusChip, TextAreaField, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { answerHealth, type HealthBody, type MyHealth, myContractsQuery, myHealthQuery } from "./api";
import { HealthAnswers } from "./HealthAnswers";
import { STATUS_TONES } from "./tones";

const p = t.papers;

/** The athlete's own papers: the health questionnaire and their contracts. */
export function HealthPage() {
	const health = useQuery(myHealthQuery);
	const contracts = useQuery(myContractsQuery);
	const [again, setAgain] = useState(false);
	if (health.isPending || contracts.isPending) return <PageSkeleton />;
	if (health.isError || contracts.isError) return <ErrorState as="h1" onRetry={() => { void health.refetch(); void contracts.refetch(); }} />;
	const { waiting, latest } = health.data;
	const isFilling = again || waiting || !latest;
	return (
		<div className="flex flex-col gap-4">
			<PageHeader title={p.title} description={p.hintStudent} />
			{contracts.data.length ? (
				<LinkList title={p.contracts} items={contracts.data.map((row) => ({ id: String(row.id), label: row.title, description: row.signed ?? fill(p.sentOn, { date: row.date }), value: <StatusChip size="sm" tone={STATUS_TONES[row.status]} label={p.status[row.status]} />, href: `/contracts/${row.id}` }))} />
			) : null}
			{isFilling ? <HealthForm data={health.data} onDone={() => setAgain(false)} /> : (
				<SectionCard title={p.health} description={latest.date ? fill(p.answeredOn, { date: latest.date }) : undefined} actions={<Button size="sm" variant="secondary" onPress={() => setAgain(true)}>{p.again}</Button>}>
					{latest.old ? <Notice tone="info">{p.old}</Notice> : null}
					<HealthAnswers form={latest} />
				</SectionCard>
			)}
		</div>
	);
}

function HealthForm({ data, onDone }: { data: MyHealth; onDone: () => void }) {
	const queryClient = useQueryClient();
	const before = data.latest;
	// Each question is answered afresh: an old «no» may not be true today.
	const [answers, setAnswers] = useState<Record<string, string>>({});
	const [body, setBody] = useState<Omit<HealthBody, "yes">>({ details: before?.details ?? null, injuries: before?.injuries ?? null, medicines: before?.medicines ?? null, emergency_name: before?.emergency_name ?? null, emergency_phone: before?.emergency_phone ?? null });
	const change = (next: Partial<HealthBody>) => setBody((now) => ({ ...now, ...next }));
	const yes = data.questions.filter((question) => answers[question.code] === "yes").map((question) => question.code);
	const left = data.questions.filter((question) => !answers[question.code]).length;
	const save = useMutation({
		mutationFn: () => answerHealth({ ...body, details: yes.length ? body.details : null, yes }),
		onSuccess: async (next) => {
			queryClient.setQueryData(myHealthQuery.queryKey, next);
			await queryClient.invalidateQueries({ queryKey: ["me", "waiting"] });
			onDone();
		},
	});
	return (
		<SectionCard title={p.health} description={p.healthHint}>
			<div className="flex max-w-3xl flex-col gap-5">
				<Notice tone="info">{p.healthNotDoctor}</Notice>
				{data.questions.map((question) => (
					<RadioGroupField key={question.code} className="flex-row flex-wrap gap-x-8 [&>:first-child]:basis-full [&>*]:m-0" label={question.text} value={answers[question.code] ?? ""} onChange={(value) => setAnswers((now) => ({ ...now, [question.code]: value }))} options={[{ value: "no", label: p.no }, { value: "yes", label: p.yes }]} />
				))}
				{yes.length ? <TextAreaField label={p.details} value={body.details ?? ""} onChange={(details) => change({ details: details || null })} rows={3} maxLength={2000} isRequired /> : null}
				<TextAreaField label={p.injuries} value={body.injuries ?? ""} onChange={(injuries) => change({ injuries: injuries || null })} rows={2} maxLength={2000} />
				<TextAreaField label={p.medicines} value={body.medicines ?? ""} onChange={(medicines) => change({ medicines: medicines || null })} rows={2} maxLength={2000} />
				<div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
					<TextField label={p.emergencyName} value={body.emergency_name ?? ""} onChange={(name) => change({ emergency_name: name || null })} maxLength={80} />
					<TextField label={p.emergencyPhone} dir="ltr" inputMode="tel" value={body.emergency_phone ?? ""} onChange={(phone) => change({ emergency_phone: phone || null })} maxLength={30} />
				</div>
				{save.isError ? <Notice tone="danger" role="alert">{save.error.message}</Notice> : null}
				{left ? <p className="text-sm text-muted" aria-live="polite">{fill(p.unanswered, { n: formatNumber(left) })}</p> : null}
				<Button size="lg" isDisabled={left > 0 || (yes.length > 0 && !body.details?.trim())} isPending={save.isPending} onPress={() => save.mutate()}>{p.submit}</Button>
			</div>
		</SectionCard>
	);
}
