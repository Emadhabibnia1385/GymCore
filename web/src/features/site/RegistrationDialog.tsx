import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Button, ConfirmDialog, ErrorState, Modal, Notice, NumberField, PageSkeleton, SelectField, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { packagesQuery } from "@/features/plans/api";
import { type Picked, StudentPicker } from "@/features/workouts";
import { formatToman } from "@/shared/format";
import { fill, t } from "@/strings";
import { accept, approve, joinTo, receiptUrl, registrationQuery, type RegistrationDetail, reject } from "./api";

const s = t.site;
const NONE = "none";

export function RegistrationDialog({ id, onClose }: { id: number; onClose: () => void }) {
	const { data, isPending, isError, refetch } = useQuery(registrationQuery(id));
	return (
		<Modal size="lg" isOpen onOpenChange={(isOpen) => !isOpen && onClose()} title={data?.name ?? s.title}>
			{isPending ? <PageSkeleton /> : isError ? <ErrorState onRetry={() => void refetch()} /> : <Body data={data} />}
		</Modal>
	);
}

function Body({ data }: { data: RegistrationDetail }) {
	const queryClient = useQueryClient();
	const refresh = () => queryClient.invalidateQueries({ queryKey: ["admin"] });
	const join = useMutation({ mutationFn: () => accept(data.id), onSuccess: refresh });
	const facts: [string, string | null][] = [
		[s.form, data.form], [s.phone, data.phone], [s.email, data.email], [s.product, data.product],
		[s.amount, data.amount === null ? null : formatToman(data.amount)], [s.coupon, data.coupon], [s.method, data.payment_method], [s.reason, data.reject_reason],
	];
	const reviewable = data.confirmed && data.order_status !== null && data.order_status !== "FREE" && data.order_status !== "APPROVED" && data.order_status !== "CANCELLED";
	return (
		<div className="flex flex-col gap-5">
			{join.isError ? <Notice tone="danger" role="alert">{join.error.message}</Notice> : null}
			{data.confirmed ? null : (
				<Notice tone="warning" title={data.person_name ? fill(s.matchTitle, { name: data.person_name }) : s.newTitle}>
					<span className="flex flex-col items-start gap-3">
						<span>{data.person_name ? s.matchBody : s.newBody}</span>
						<Button size="sm" isPending={join.isPending} onPress={() => join.mutate()}>{s.accept}</Button>
					</span>
				</Notice>
			)}
			{!data.confirmed || data.made_person ? <Someone key={String(data.confirmed)} data={data} onDone={refresh} /> : null}
			{data.person_id ? <Link to="/students/$id" params={{ id: String(data.person_id) }} className="text-sm text-accent underline">{s.openStudent}</Link> : null}
			<Facts rows={facts} />
			{reviewable ? <Review key={data.order_status} data={data} onDone={refresh} /> : data.has_receipt ? <Receipt id={data.id} /> : null}
			{data.answers.length ? (
				<section className="flex flex-col gap-3">
					<h3 className="font-medium">{s.answers}</h3>
					<Facts rows={data.answers.map((one) => [one.label, Array.isArray(one.value) ? one.value.join("، ") : one.value])} />
				</section>
			) : null}
			{data.files.length ? (
				<section className="flex flex-col gap-2">
					<h3 className="font-medium">{s.files}</h3>
					<p className="text-sm text-muted">{s.fileWarning}</p>
					{data.files.map((file) => <a key={file.url} href={file.url} target="_blank" rel="noopener noreferrer" className="text-sm text-accent underline">{file.label}</a>)}
				</section>
			) : null}
		</div>
	);
}

/** The coach knows whose form this is, though its phone does not say so. */
function Someone({ data, onDone }: { data: RegistrationDetail; onDone: () => Promise<unknown> }) {
	const [student, setStudent] = useState<Picked | null>(null);
	const [asking, setAsking] = useState(false);
	const go = useMutation({ mutationFn: (person: number) => (data.confirmed ? joinTo(data.id, person) : accept(data.id, person)), onSuccess: onDone, onSettled: () => setAsking(false) });
	return (
		<section className="flex flex-col items-start gap-3 rounded-field border border-border p-4">
			<h3 className="font-medium">{s.someone}</h3>
			<p className="text-sm text-muted">{data.confirmed ? s.someoneMerge : s.someoneHint}</p>
			{go.isError ? <Notice tone="danger" role="alert">{go.error.message}</Notice> : null}
			<div className="w-full"><StudentPicker value={student} onChange={setStudent} /></div>
			{student ? <Button size="sm" variant="secondary" isDisabled={student.id === data.person_id} onPress={() => setAsking(true)}>{fill(s.joinTo, { name: student.name })}</Button> : null}
			<ConfirmDialog isOpen={asking} onOpenChange={setAsking} title={fill(s.joinTitle, { form: data.name, name: student?.name ?? "" })} description={data.confirmed ? s.joinMergeBody : s.joinBody} confirmLabel={s.accept} isPending={go.isPending} onConfirm={() => { if (student) go.mutate(student.id); }} />
		</section>
	);
}

function Facts({ rows }: { rows: [string, string | null][] }) {
	return (
		<dl className="grid grid-cols-1 gap-3 sm:grid-cols-2">
			{rows.filter(([, value]) => value).map(([label, value], index) => (
				<div key={`${label}-${index}`} className="flex min-w-0 flex-col">
					<dt className="text-xs text-muted">{label}</dt>
					<dd className="break-words text-sm"><bdi>{value}</bdi></dd>
				</div>
			))}
		</dl>
	);
}

function Receipt({ id }: { id: number }) {
	return <a href={receiptUrl(id)} target="_blank" rel="noopener noreferrer"><img src={receiptUrl(id)} alt={s.receiptAlt} className="max-h-80 rounded-field border border-border object-contain" /></a>;
}

function Review({ data, onDone }: { data: RegistrationDetail; onDone: () => Promise<unknown> }) {
	const packages = useQuery(packagesQuery);
	const [amount, setAmount] = useState<number | null>(data.amount);
	const [chosen, setChosen] = useState(data.package_id ? String(data.package_id) : NONE);
	const [days, setDays] = useState<number | null>(data.days);
	const [reason, setReason] = useState("");
	const yes = useMutation({ mutationFn: () => approve(data.id, { amount: amount ?? 0, package_id: chosen === NONE ? null : Number(chosen), days }), onSuccess: onDone });
	const no = useMutation({ mutationFn: () => reject(data.id, reason.trim()), onSuccess: onDone });
	const error = yes.error ?? no.error;
	const options = [{ value: NONE, label: s.noPackage }, ...(packages.data ?? []).filter((one) => one.active && one.items > 0).map((one) => ({ value: String(one.id), label: one.title }))];
	return (
		<section className="flex flex-col gap-4 rounded-field border border-border p-4">
			<h3 className="font-medium">{s.receipt}</h3>
			{error ? <Notice tone="danger" role="alert">{error.message}</Notice> : null}
			{data.has_receipt ? <Receipt id={data.id} /> : <p className="text-sm text-muted">{s.noReceipt}</p>}
			<div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
				<NumberField label={s.paid} value={amount ?? undefined} onChange={(value) => setAmount(value ?? null)} reportWhileTyping hideSteppers />
				<SelectField label={s.package} value={chosen} onChange={(value) => setChosen(String(value ?? NONE))} options={options} />
				<NumberField label={s.days} description={s.daysHint} value={days ?? undefined} minValue={1} maxValue={730} onChange={(value) => setDays(value ?? null)} reportWhileTyping hideSteppers />
			</div>
			<Button isDisabled={!amount || no.isPending} isPending={yes.isPending} onPress={() => yes.mutate()}>{s.approve}</Button>
			{data.order_status === "RECEIPT_SENT" ? (
				<div className="flex flex-col gap-3">
					<TextField label={s.rejectReason} value={reason} onChange={setReason} maxLength={300} />
					<Button variant="secondary" isDisabled={!reason.trim() || yes.isPending} isPending={no.isPending} onPress={() => no.mutate()}>{s.reject}</Button>
				</div>
			) : null}
		</section>
	);
}
