import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, CheckboxField, ErrorState, LtrText, Notice, PageHeader, PageSkeleton, SectionCard, StatusChip, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { download } from "@/shared/download";
import { fill, t } from "@/strings";
import { myContractPdf, myContractQuery, signContract } from "./api";
import { STATUS_TONES } from "./tones";

const p = t.papers;

/** One contract as it was sent: read it, then sign under it. */
export function ContractPage({ id }: { id: number }) {
	const queryClient = useQueryClient();
	const { data, isPending, isError, refetch } = useQuery(myContractQuery(id));
	const [name, setName] = useState("");
	const [agrees, setAgrees] = useState(false);
	const sign = useMutation({
		mutationFn: () => signContract(id, name.trim()),
		onSuccess: async (row) => {
			queryClient.setQueryData(myContractQuery(id).queryKey, row);
			await Promise.all([queryClient.invalidateQueries({ queryKey: myContractsKey }), queryClient.invalidateQueries({ queryKey: ["me", "waiting"] })]);
		},
	});
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState as="h1" onRetry={() => void refetch()} />;
	return (
		<div className="mx-auto flex w-full max-w-3xl flex-col gap-4">
			<PageHeader title={data.title} backHref="/health" description={fill(p.sentOn, { date: data.date })} meta={<StatusChip size="sm" tone={STATUS_TONES[data.status]} label={p.status[data.status]} />} actions={<Button size="sm" variant="secondary" onPress={() => download(myContractPdf(id))}>{p.pdf}</Button>} />
			<article className="whitespace-pre-line rounded-2xl border border-border bg-surface p-5 leading-8" dir="auto">{data.body}</article>
			{data.status === "SIGNED" ? (
				<Notice tone="success">
					<p>{data.signed}</p>
					{data.seal ? <p className="mt-1 text-xs">{`${p.seal}: `}<LtrText className="break-all font-mono">{data.seal}</LtrText></p> : null}
				</Notice>
			) : null}
			{data.status === "WAITING" ? (
				<SectionCard title={p.signTitle} description={p.signNote}>
					<div className="flex flex-col gap-4">
						{sign.isError ? <Notice tone="danger" role="alert">{sign.error.message}</Notice> : null}
						<TextField label={p.signName} value={name} onChange={setName} maxLength={120} isRequired />
						<CheckboxField label={p.agree} value={agrees} onChange={setAgrees} />
						<Button size="lg" isDisabled={!agrees || name.trim().length < 3} isPending={sign.isPending} onPress={() => sign.mutate()}>{p.sign}</Button>
					</div>
				</SectionCard>
			) : null}
		</div>
	);
}

const myContractsKey = ["me", "contracts"];
