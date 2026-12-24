import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, ErrorState, Notice, PageHeader, PageSkeleton, SectionCard, SwitchField, TextAreaField, TextField } from "@nyxon/nasim";
import { type ReactNode, useState } from "react";
import { t } from "@/strings";
import { ACCENTS, DEFAULT_ACCENT } from "@/theme/accents";
import { type Brand, type BrandChange, brandQuery, type ContactKind, saveBrand, type Section } from "./api";
import { BrandCard } from "./BrandCard";

const a = t.appearance;
const SECTIONS = Object.keys(a.sections) as Section[];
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
					<LoginCard key={`${brand.login_title}|${brand.login_text}`} brand={brand} />
					<ContactsCard key={JSON.stringify(brand.contacts)} brand={brand} />
				</div>
			</div>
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

function ContactsCard({ brand }: { brand: Brand }) {
	const save = useSave();
	const [typed, setTyped] = useState<Partial<Record<ContactKind, string>>>(() => Object.fromEntries(brand.contacts.map((contact) => [contact.kind, contact.label])));
	return (
		<Card title={a.contacts} hint={a.contactsHint} save={save}>
			<div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
				{KINDS.map((kind) => <TextField key={kind} label={t.contacts.kinds[kind]} value={typed[kind] ?? ""} onChange={(value) => setTyped((now) => ({ ...now, [kind]: value }))} dir="ltr" maxLength={300} placeholder={a.contactExamples[kind]} />)}
			</div>
			<Button isPending={save.isPending} onPress={() => save.mutate({ contacts: typed })}>{t.common.save}</Button>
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
