import { useMutation, useQuery } from "@tanstack/react-query";
import { Button, LtrText, Notice, PageSkeleton, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { formatNumber, formatToman } from "@/shared/format";
import { fill, t } from "@/strings";
import { offerQuery, sendStartCode, signUpCoach } from "./api";
import { planLine } from "./PlansTab";

const s = t.start;
const p = t.platform;

/** A coach makes a panel alone: a name, a mobile and an address, then on to it to pick a password. */
export function StartForm() {
	const { data, isPending, error } = useQuery(offerQuery);
	const [name, setName] = useState("");
	const [phone, setPhone] = useState("");
	const [slug, setSlug] = useState("");
	const [code, setCode] = useState("");
	const sms = useMutation({ mutationFn: () => sendStartCode(phone) });
	const make = useMutation({
		mutationFn: () => signUpCoach({ name: name.trim(), phone, slug: slug.trim(), code: code.trim() }),
		// The link opens the new panel once, so it is not left in the memory of this page.
		gcTime: 0,
		onSuccess: ({ url }) => { if (url) window.location.assign(url); },
	});
	if (isPending) return <PageSkeleton />;
	if (error) return <Notice tone="warning" role="alert">{error.message}</Notice>;
	const support = data.support ? <p>{fill(t.subscription.contact, { support: `\u2068${data.support}\u2069` })}</p> : null;
	if (!data.open) return <Notice tone="warning" title={s.closed}>{support}</Notice>;
	if (make.data?.url === null) return <Notice tone="info" role="status" title={s.later}>{s.laterBody}{support}</Notice>;
	const isBuilding = make.isPending || make.isSuccess;
	const isMissing = !name.trim() || phone.trim().length < 10 || slug.trim().length < 3 || (data.needs_code && code.trim().length < 5);
	const failed = make.error ?? sms.error;
	return (
		<div className="flex flex-col gap-6">
			<div className="flex flex-col gap-1">
				<h1 className="text-3xl font-bold">{s.title}</h1>
				<p className="text-muted">{fill(s.hint, { n: formatNumber(data.trial_days) })}</p>
			</div>
			<form className="flex flex-col gap-4" onSubmit={(event) => { event.preventDefault(); if (!isMissing && !isBuilding) make.mutate(); }}>
				{failed ? <Notice tone="danger" role="alert">{failed.message}</Notice> : null}
				<TextField label={s.name} value={name} onChange={setName} autoComplete="name" maxLength={120} isRequired />
				<TextField label={s.slug} value={slug} onChange={(value) => setSlug(value.toLowerCase())} dir="ltr" autoComplete="off" maxLength={30} isRequired description={slug.trim() ? <>{p.address} <LtrText>{`${slug.trim()}.${data.domain}`}</LtrText></> : p.slugHint} />
				<TextField label={s.phone} value={phone} onChange={(value) => { setPhone(value); sms.reset(); setCode(""); }} type="tel" dir="ltr" autoComplete="tel" maxLength={20} isRequired />
				{data.needs_code ? (
					<>
						{sms.isSuccess ? (
							<>
								<Notice tone="success" role="status">{fill(s.codeSent, { phone: `\u2066${phone}\u2069` })}</Notice>
								<TextField label={s.code} value={code} onChange={setCode} dir="ltr" inputMode="numeric" autoComplete="one-time-code" maxLength={5} isRequired />
							</>
						) : null}
						<Button variant="secondary" isDisabled={phone.trim().length < 10} isPending={sms.isPending} onPress={() => sms.mutate()}>{sms.isSuccess ? s.again : s.getCode}</Button>
					</>
				) : null}
				<Button type="submit" size="lg" fullWidth isDisabled={isMissing} isPending={isBuilding}>{s.submit}</Button>
				{isBuilding ? <p role="status" className="text-sm text-muted">{s.building}</p> : null}
			</form>
			{data.plans.length ? (
				<section className="flex flex-col gap-3">
					<div>
						<h2 className="font-bold">{s.plans}</h2>
						<p className="text-sm text-muted">{s.plansHint}</p>
					</div>
					<ul className="flex flex-col gap-2">
						{data.plans.map((plan) => (
							<li key={plan.id} className="flex items-center justify-between gap-3 rounded-field border border-border p-3">
								<span className="flex min-w-0 flex-col">
									<span className="font-medium">{plan.title}</span>
									<span className="text-sm text-muted">{planLine(plan)}</span>
								</span>
								<span className="font-bold tabular-nums">{formatToman(plan.price)}</span>
							</li>
						))}
					</ul>
				</section>
			) : null}
			<p className="text-sm text-muted">{fill(s.have, { host: `\u2066name.${data.domain}\u2069` })}</p>
		</div>
	);
}
