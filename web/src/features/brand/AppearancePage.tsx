import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, ErrorState, Notice, PageHeader, PageSkeleton, SectionCard, SelectField, SwitchField, TextAreaField, TextField } from "@nyxon/nasim";
import { type ReactNode, useState } from "react";
import { t } from "@/strings";
import { ACCENTS, DEFAULT_ACCENT } from "@/theme/accents";
import { type Brand, type BrandChange, brandQuery, type ContactKind, type PdfBack, SAMPLE_PDF, saveBrand, type Section } from "./api";
import { BrandCard, Logo } from "./BrandCard";

const a = t.appearance;
const SECTIONS = Object.keys(a.sections) as Section[];
const MAX_CONTACTS = 8; // what the foot of a PDF has room for
const KINDS = Object.keys(t.contacts.kinds) as ContactKind[];

/** Everything a gym changes to make the panel its own; each card saves by itself. */
export function AppearancePage() {
	const query = useQuery(brandQuery);
	// The kept copy of the last visit is for painting, not for editing.
	if (query.isError) return <ErrorState as="h1" onRetry={() => void query.refetch()} />;
	if (query.isPlaceholderData || !query.data) return <PageSkeleton />;
	const brand = query.data;
	return (
		<div className="flex flex-col gap-4">
			<PageHeader title={a.title} description={a.hint} />
			<div className="grid grid-cols-1 items-start gap-4 xl:grid-cols-2">
				<div className="flex min-w-0 flex-col gap-4">
					<BrandCard />
					<SectionsCard brand={brand} />
				</div>
				<div className="flex min-w-0 flex-col gap-4">
					<AccentCard key={brand.accent} brand={brand} />
					<PdfCard key={JSON.stringify(brand.back)} brand={brand} />
					<LoginCard key={`${brand.login_title}|${brand.login_text}`} brand={brand} />
				</div>
			</div>
			<ContactsCard key={JSON.stringify(brand.contacts)} brand={brand} />
		</div>
	);
}

function useSave() {
	const queryClient = useQueryClient();
	return useMutation({ mutationFn: (change: BrandChange) => saveBrand(change), onSuccess: (next) => queryClient.setQueryData(brandQuery.queryKey, next) });
}

function Card({ title, hint, save, children }: { title: string; hint: string; save: ReturnType<typeof useSave>; children: ReactNode }) {
	return (
		<SectionCard title={title} description={hint}>
			<div className="flex flex-col gap-4">
				{save.isError ? <Notice tone="danger" role="alert">{save.error.message}</Notice> : null}
				{children}
			</div>
		</SectionCard>
	);
}

function AccentCard({ brand }: { brand: Brand }) {
	const save = useSave();
	const now = brand.accent || DEFAULT_ACCENT;
	const [own, setOwn] = useState(now);
	return (
		<Card title={a.accent} hint={a.accentHint} save={save}>
			<ul className="flex flex-wrap gap-2">
				{ACCENTS.map((color, at) => (
					<li key={color}>
						<button type="button" aria-pressed={color === now} aria-label={a.accents[at]} title={a.accents[at]} disabled={save.isPending} onClick={() => save.mutate({ accent: color })} className="flex size-11 cursor-pointer items-center justify-center rounded-full border-2 border-transparent outline-none focus-visible:ring-2 focus-visible:ring-focus aria-pressed:border-foreground">
							<span className="size-8 rounded-full border border-border" style={{ backgroundColor: color }} />
						</button>
					</li>
				))}
			</ul>
			<div className="flex flex-wrap items-center gap-3">
				<label className="flex items-center gap-3 text-sm font-medium">
					{a.accentOwn}
					<input type="color" value={own} onChange={(event) => setOwn(event.target.value)} className="h-11 w-16 cursor-pointer rounded-field border border-border bg-surface p-1" />
				</label>
				<Button variant="secondary" isDisabled={own === now} isPending={save.isPending} onPress={() => save.mutate({ accent: own })}>{a.accentUse}</Button>
			</div>
		</Card>
	);
}

function LoginCard({ brand }: { brand: Brand }) {
	const save = useSave();
	const [title, setTitle] = useState(brand.login_title);
	const [text, setText] = useState(brand.login_text);
	return (
		<Card title={a.login} hint={a.loginHint} save={save}>
			<TextField label={a.loginTitle} value={title} onChange={setTitle} maxLength={120} placeholder={t.login.posterTitle.join(" ")} />
			<TextAreaField label={a.loginText} value={text} onChange={setText} rows={2} maxLength={300} placeholder={t.login.posterText} />
			<Button isDisabled={title.trim() === brand.login_title && text.trim() === brand.login_text} isPending={save.isPending} onPress={() => save.mutate({ login_title: title, login_text: text })}>{t.common.save}</Button>
		</Card>
	);
}

type Row = { id: number; kind: ContactKind; title: string; value: string };

/** The coach's own list, in his order; the foot of every PDF follows it. */
function ContactsCard({ brand }: { brand: Brand }) {
	const save = useSave();
	const [rows, setRows] = useState<Row[]>(() => brand.contacts.map((contact, id) => ({ id, kind: contact.kind, title: contact.title === t.contacts.kinds[contact.kind] ? "" : contact.title, value: contact.label })));
	const patch = (id: number, change: Partial<Row>) => setRows((now) => now.map((row) => (row.id === id ? { ...row, ...change } : row)));
	const move = (at: number, by: 1 | -1) => setRows((now) => {
		const next = [...now];
		const [row] = next.splice(at, 1);
		if (row) next.splice(at + by, 0, row);
		return next;
	});
	return (
		<Card title={a.contacts} hint={a.contactsHint} save={save}>
			<ul className="flex flex-col gap-4">
				{rows.map((row, at) => (
					<li key={row.id} className="grid grid-cols-2 items-end gap-3 rounded-2xl border border-border p-3 lg:grid-cols-[10rem_12rem_1fr_auto]">
							<SelectField label={a.contactKind} options={KINDS.map((kind) => ({ value: kind, label: t.contacts.kinds[kind] }))} value={row.kind} onChange={(kind) => kind && patch(row.id, { kind: kind as ContactKind })} />
							<TextField label={a.contactTitle} value={row.title} onChange={(title) => patch(row.id, { title })} maxLength={30} placeholder={t.contacts.kinds[row.kind]} />
						<TextField className="col-span-2 lg:col-span-1" label={a.contactValue} value={row.value} onChange={(value) => patch(row.id, { value })} dir={row.kind === "address" ? undefined : "ltr"} maxLength={300} placeholder={a.contactExamples[row.kind]} />
						<div className="col-span-2 flex flex-wrap gap-2 lg:col-span-1 lg:pb-1">
							<Button size="sm" variant="secondary" isDisabled={at === 0} onPress={() => move(at, -1)}>{t.settings.up}</Button>
							<Button size="sm" variant="secondary" isDisabled={at === rows.length - 1} onPress={() => move(at, 1)}>{t.settings.down}</Button>
							<Button size="sm" variant="danger-soft" onPress={() => setRows((now) => now.filter((one) => one.id !== row.id))}>{t.common.delete}</Button>
						</div>
					</li>
				))}
			</ul>
			<div className="flex flex-wrap gap-2">
				<Button isPending={save.isPending} onPress={() => save.mutate({ contacts: rows.map(({ kind, title, value }) => ({ kind, title, value })) })}>{t.common.save}</Button>
				<Button variant="secondary" isDisabled={rows.length >= MAX_CONTACTS} onPress={() => setRows((now) => [...now, { id: Math.max(-1, ...now.map((row) => row.id)) + 1, kind: "phone", title: "", value: "" }])}>{a.contactAdd}</Button>
			</div>
		</Card>
	);
}

/** What is faint behind a PDF, and a look at the sheet as it is saved. */
function PdfCard({ brand }: { brand: Brand }) {
	const save = useSave();
	const [back, setBack] = useState<PdfBack>(brand.back);
	const ready = back.kind === "text" ? back.text.trim() !== "" : back.kind !== "image" || brand.back_image;
	return (
		<Card title={a.pdf} hint={a.pdfHint} save={save}>
			<SelectField label={a.pdfBack} options={(Object.keys(a.pdfBacks) as PdfBack["kind"][]).map((value) => ({ value, label: a.pdfBacks[value] }))} value={back.kind} onChange={(kind) => kind && setBack({ ...back, kind: kind as PdfBack["kind"] })} />
			{back.kind === "text" ? <TextField label={a.pdfText} value={back.text} onChange={(text) => setBack({ ...back, text })} maxLength={60} /> : null}
			{back.kind === "image" ? <Logo kind="pdf" brand={brand} label={a.pdfImage} hint={a.pdfImageHint} /> : null}
			{back.kind === "none" ? null : <SelectField label={a.pdfStrength} options={a.pdfStrengths.map((label, at) => ({ value: String(at + 1), label }))} value={String(back.strength)} onChange={(strength) => strength && setBack({ ...back, strength: Number(strength) })} />}
			<div className="flex flex-wrap items-center gap-3">
				<Button isDisabled={!ready} isPending={save.isPending} onPress={() => save.mutate({ back })}>{t.common.save}</Button>
				<a href={SAMPLE_PDF} target="_blank" rel="noopener" className="inline-flex min-h-11 items-center rounded-field px-2 text-sm font-medium text-accent underline outline-none focus-visible:ring-2 focus-visible:ring-focus">{a.pdfSample}</a>
			</div>
			<p className="text-sm text-muted">{a.pdfSampleHint}</p>
		</Card>
	);
}

function SectionsCard({ brand }: { brand: Brand }) {
	const save = useSave();
	const flip = (section: Section, on: boolean) => save.mutate({ hidden: on ? brand.hidden.filter((one) => one !== section) : [...brand.hidden, section] });
	return (
		<Card title={a.student} hint={a.studentHint} save={save}>
			{SECTIONS.map((section) => <SwitchField key={section} label={t.nav[section]} description={a.sections[section]} value={!brand.hidden.includes(section)} isDisabled={save.isPending} onChange={(on) => flip(section, on)} />)}
		</Card>
	);
}
