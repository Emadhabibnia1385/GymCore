import { useMutation, useQuery } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { Button, LtrText, Notice, PageSkeleton, SelectField, TextAreaField, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { formatNumber, formatToman } from "@/shared/format";
import { fill, t } from "@/strings";
import { type About, type Offer, offerQuery, orderPanel, sendStartCode, signUpCoach } from "./api";
import { options } from "./CustomerSheet";
import { planLine } from "./PlansTab";

const s = t.start;
const p = t.platform;

/**
 * A coach orders a panel: it is made at once and leads on to picking a password, or, with `ask`
 * or while signing up is closed, the owner gets the request and calls back.
 */
export function StartForm({ ask, onAsk }: { ask: boolean; onAsk: (ask: boolean) => void }) {
	const { data, isPending, error } = useQuery(offerQuery);
	const navigate = useNavigate();
	const [name, setName] = useState("");
	const [phone, setPhone] = useState("");
	const [slug, setSlug] = useState("");
	const [code, setCode] = useState("");
	const [about, setAbout] = useState<About>({ business: "", city: "", kind: null, size: null, source: "OTHER", wants: "" });
	const sms = useMutation({ mutationFn: () => sendStartCode(phone) });
	const order = useMutation({ mutationFn: () => orderPanel({ name: name.trim(), phone, ...about }) });
	const make = useMutation({
		mutationFn: () => signUpCoach({ name: name.trim(), phone, slug: slug.trim(), code: code.trim(), ...about }),
		// The link opens the new panel once, so it is not left in the memory of this page.
		gcTime: 0,
		onSuccess: ({ url }) => { if (url) window.location.assign(url); },
	});
	if (isPending) return <PageSkeleton />;
	if (error) return <Notice tone="warning" role="alert">{error.message}</Notice>;
	const support = data.support ? <p>{fill(t.subscription.contact, { support: `\u2068${data.support}\u2069` })}</p> : null;
	if (make.data?.url === null) return <Notice tone="info" role="status" title={s.later}>{s.laterBody}{support}</Notice>;
	if (order.isSuccess) return <Notice tone="success" role="status" title={s.ordered}>{fill(s.orderedBody, { phone: `\u2066${phone}\u2069` })}{support}</Notice>;

	const onlyAsks = ask || !data.open;
	const isBuilding = make.isPending || make.isSuccess;
	const isMissing = !name.trim() || phone.trim().length < 10 || (!onlyAsks && (slug.trim().length < 3 || (data.needs_code && code.trim().length < 5)));
	const failed = onlyAsks ? order.error : (make.error ?? sms.error);
	function submit() {
		if (isMissing || isBuilding || order.isPending) return;
		if (onlyAsks) order.mutate();
		else make.mutate();
	}
	return (
		<div className="flex flex-col gap-6">
			<div className="flex flex-col gap-1">
				<h1 className="text-3xl font-bold">{onlyAsks ? s.orderTitle : s.title}</h1>
				<p className="text-muted">{onlyAsks ? s.orderHint : fill(s.hint, { n: formatNumber(data.trial_days) })}</p>
			</div>
			<form className="flex flex-col gap-8" onSubmit={(event) => { event.preventDefault(); submit(); }}>
				<fieldset className="flex flex-col gap-4">
					<legend className="mb-3 font-bold">{s.you}</legend>
					<TextField label={s.name} value={name} onChange={setName} autoComplete="name" maxLength={120} isRequired />
					<TextField label={s.phone} value={phone} onChange={(value) => { setPhone(value); sms.reset(); setCode(""); }} type="tel" dir="ltr" autoComplete="tel" maxLength={20} isRequired />
					{data.needs_code && !onlyAsks ? (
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
				</fieldset>
				{onlyAsks ? null : (
					<fieldset className="flex flex-col gap-4">
						<legend className="mb-3 font-bold">{s.panel}</legend>
						<TextField label={s.slug} value={slug} onChange={(value) => setSlug(value.toLowerCase())} dir="ltr" autoComplete="off" maxLength={30} isRequired description={slug.trim() ? <>{p.address} <LtrText>{`${slug.trim()}.${data.domain}`}</LtrText></> : p.slugHint} />
					</fieldset>
				)}
				<AboutFields about={about} onChange={(more) => setAbout((was) => ({ ...was, ...more }))} offer={data} />
				<div className="flex flex-col gap-3">
					{failed ? <Notice tone="danger" role="alert">{failed.message}</Notice> : null}
					<Button type="submit" size="lg" fullWidth isDisabled={isMissing} isPending={onlyAsks ? order.isPending : isBuilding}>{onlyAsks ? s.order : s.submit}</Button>
					{isBuilding ? <p role="status" className="text-sm text-muted">{s.building}</p> : null}
					{data.open && !isBuilding ? <Button size="lg" fullWidth variant="secondary" onPress={() => onAsk(!ask)}>{ask ? s.makeNow : s.askFirst}</Button> : null}
				</div>
			</form>
			{data.plans.length ? <Plans plans={data.plans} /> : null}
			<div className="flex flex-wrap items-center gap-2 text-sm text-muted">{s.have} <Button size="sm" variant="secondary" onPress={() => void navigate({ to: "/login" })}>{s.enter}</Button></div>
		</div>
	);
}

function AboutFields({ about, onChange, offer }: { about: About; onChange: (more: Partial<About>) => void; offer: Offer }) {
	return (
		<fieldset className="flex flex-col gap-4">
			<legend className="font-bold">{s.gym}</legend>
			<p className="text-sm text-muted">{s.gymHint}</p>
			<TextField label={s.business} value={about.business} onChange={(business) => onChange({ business })} autoComplete="organization" maxLength={120} />
			<SelectField label={s.kind} value={about.kind} onChange={(kind) => onChange({ kind })} options={options(offer.kinds)} />
			<SelectField label={s.size} value={about.size} onChange={(size) => onChange({ size })} options={options(offer.sizes)} />
			<TextField label={s.city} value={about.city} onChange={(city) => onChange({ city })} autoComplete="address-level2" maxLength={60} />
			<SelectField label={s.source} value={about.source === "OTHER" ? null : about.source} onChange={(source) => onChange({ source: source ?? "OTHER" })} options={options(offer.sources)} />
			<TextAreaField label={s.wants} value={about.wants} onChange={(wants) => onChange({ wants })} placeholder={s.wantsHint} rows={3} maxLength={2000} />
		</fieldset>
	);
}

function Plans({ plans }: { plans: Offer["plans"] }) {
	return (
		<section className="flex flex-col gap-3">
			<div>
				<h2 className="font-bold">{s.plans}</h2>
				<p className="text-sm text-muted">{s.plansHint}</p>
			</div>
			<ul className="flex flex-col gap-2">
				{plans.map((plan) => (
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
	);
}
