import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { BottomSheet, Button, ErrorState, Notice, PageHeader, PageSkeleton, SectionCard, TextAreaField, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { meQuery } from "@/features/auth";
import { fill, t } from "@/strings";
import { contactsQuery, createContact, moveContact, patchContact, saveSetting, settingsQuery, type Contact, type Setting } from "./api";

const s = t.settings;

export function SettingsPage() {
	const queryClient = useQueryClient();
	const settings = useQuery(settingsQuery);
	const contacts = useQuery(contactsQuery);
	const me = useQuery(meQuery).data;
	const panel = me?.panel;
	const only = me?.only_platform ?? false; // no gym here: only what the platform itself uses
	const [editing, setEditing] = useState<Setting | null>(null);
	const [link, setLink] = useState<Contact | "new" | null>(null);
	const refresh = () => queryClient.invalidateQueries({ queryKey: ["admin"] });
	const toggle = useMutation({ mutationFn: (row: Setting) => saveSetting(row.key, row.value === "1" ? "0" : "1"), onSuccess: refresh });
	const activate = useMutation({ mutationFn: (row: Contact) => patchContact(row.id, { active: !row.active }), onSuccess: refresh });
	const move = useMutation({ mutationFn: ({ id, direction }: { id: number; direction: -1 | 1 }) => moveContact(id, direction), onSuccess: refresh });

	if (settings.isPending || contacts.isPending) return <PageSkeleton />;
	if (settings.isError || contacts.isError) return <ErrorState as="h1" onRetry={() => { void settings.refetch(); void contacts.refetch(); }} />;
	const error = toggle.error ?? activate.error ?? move.error;

	return (
		<div className="flex flex-col gap-4">
			<PageHeader title={s.title} description={s.hint} />
			{error ? <Notice tone="danger" role="alert">{error.message}</Notice> : null}
			<div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
				{[
					...(panel ? [{ to: "/subscription", title: t.subscription.title, hint: t.subscription.settingsHint }, { to: "/channels", title: t.channels.title, hint: t.channels.settingsHint }] : []),
					{ to: "/appearance", title: t.appearance.title, hint: t.appearance.settingsHint },
					{ to: "/assistant-settings", title: t.assistantSetup.title, hint: t.assistantSetup.settingsHint },
					{ to: "/coach-page", title: t.coachPage.title, hint: t.coachPage.settingsHint },
					{ to: "/gateway", title: t.gateway.title, hint: t.gateway.settingsHint },
					{ to: "/sms", title: t.sms.title, hint: t.sms.settingsHint },
					{ to: "/website", title: t.website.title, hint: t.website.settingsHint },
					{ to: "/connections", title: t.connections.title, hint: t.connections.settingsHint },
					{ to: "/nutrition-rules", title: t.rules.title, hint: t.rules.settingsHint },
					{ to: "/banners", title: t.banners.title, hint: t.banners.settingsHint },
					{ to: "/classes", title: t.nav.classes, hint: s.classesHint },
					{ to: "/catalog", title: t.catalog.title, hint: t.catalog.settingsHint },
					{ to: "/messages", title: t.nav.messages, hint: s.messagesHint },
					{ to: "/system", title: t.system.title, hint: t.system.settingsHint },
				].filter((item) => !only || ["/appearance", "/sms", "/banners", "/system"].includes(item.to)).map((item) => (
					<Link key={item.to} to={item.to} className="flex flex-col gap-1 rounded-2xl border border-border bg-surface p-4 outline-none hover:bg-surface-secondary focus-visible:ring-2 focus-visible:ring-accent">
						<span className="font-semibold">{item.title}</span>
						<span className="text-sm text-muted">{item.hint}</span>
					</Link>
				))}
			</div>
			<div className="grid grid-cols-1 items-start gap-4 xl:grid-cols-2">
			{only ? null : <SectionCard title={s.title}>
				<ul className="flex flex-col gap-2">
					{settings.data.map((row) => (
						<li key={row.key}>
							{row.kind === "toggle" ? (
								<button type="button" className="flex min-h-14 w-full items-center justify-between gap-3 rounded-field border border-border bg-surface p-4 text-start hover:bg-surface-secondary" onClick={() => toggle.mutate(row)}>
									<span>{row.label}</span>
									<span className={row.value === "1" ? "text-sm font-medium text-accent" : "text-sm text-muted"}>{row.value === "1" ? s.on : s.off}</span>
								</button>
							) : (
								<button type="button" className="flex min-h-14 w-full items-center justify-between gap-3 rounded-field border border-border bg-surface p-4 text-start hover:bg-surface-secondary" onClick={() => setEditing(row)}>
									<span className="shrink-0">{row.label}</span>
									<span className="min-w-0 truncate text-sm text-muted" dir={row.kind === "text" || row.kind === "long" ? "auto" : "ltr"}>{row.value || "—"}</span>
								</button>
							)}
						</li>
					))}
				</ul>
			</SectionCard>}
			<div className="flex min-w-0 flex-col gap-4">
			<SectionCard title={s.contacts} description={s.contactsHint}>
				<ul className="flex flex-col gap-2">
					{contacts.data.map((row, index) => (
						<li key={row.id} className="flex flex-col gap-2 rounded-field border border-border bg-surface p-3">
							<button type="button" className="flex items-center justify-between gap-3 text-start" onClick={() => setLink(row)}>
								<span className={row.active ? "" : "text-muted"}>{`${row.icon ?? ""} ${row.label}`.trim()}</span>
								<span className="min-w-0 truncate text-xs text-muted" dir="ltr">{row.url}</span>
							</button>
							<div className="flex flex-wrap gap-2">
								<Button size="sm" variant="secondary" isPending={activate.isPending && activate.variables?.id === row.id} onPress={() => activate.mutate(row)}>{row.active ? s.active : s.inactive}</Button>
								<Button size="sm" variant="secondary" isDisabled={index === 0} onPress={() => move.mutate({ id: row.id, direction: -1 })}>{s.up}</Button>
								<Button size="sm" variant="secondary" isDisabled={index === contacts.data.length - 1} onPress={() => move.mutate({ id: row.id, direction: 1 })}>{s.down}</Button>
							</div>
						</li>
					))}
				</ul>
				<Button className="mt-3" variant="secondary" onPress={() => setLink("new")}>{s.addContact}</Button>
			</SectionCard>
			</div>
			</div>

			<SettingSheet setting={editing} onClose={() => setEditing(null)} />
			<ContactSheet contact={link} onClose={() => setLink(null)} />
		</div>
	);
}

function SettingSheet({ setting, onClose }: { setting: Setting | null; onClose: () => void }) {
	return (
		<BottomSheet isOpen={setting !== null} onOpenChange={(open) => !open && onClose()} title={setting ? fill(s.editValue, { label: setting.label }) : ""}>
			{setting ? <SettingForm key={setting.key} setting={setting} onClose={onClose} /> : null}
		</BottomSheet>
	);
}

function SettingForm({ setting, onClose }: { setting: Setting; onClose: () => void }) {
	const queryClient = useQueryClient();
	const [value, setValue] = useState(setting.value);
	const save = useMutation({
		mutationFn: () => saveSetting(setting.key, value),
		onSuccess: async () => {
			await queryClient.invalidateQueries({ queryKey: ["admin", "settings"] });
			onClose();
		},
	});
	const ltr = setting.kind === "number" || setting.kind === "link";
	return (
		<div className="flex flex-col gap-4">
			{save.isError ? <Notice tone="danger" role="alert">{save.error.message}</Notice> : null}
			{setting.kind === "long" ? (
				<TextAreaField label={s.value} value={value} onChange={setValue} rows={8} maxLength={4000} />
			) : (
				<TextField label={s.value} value={value} onChange={setValue} dir={ltr ? "ltr" : undefined} inputMode={setting.kind === "number" ? "numeric" : undefined} />
			)}
			<Button size="lg" isPending={save.isPending} onPress={() => save.mutate()}>{t.common.save}</Button>
		</div>
	);
}

function ContactSheet({ contact, onClose }: { contact: Contact | "new" | null; onClose: () => void }) {
	return (
		<BottomSheet isOpen={contact !== null} onOpenChange={(open) => !open && onClose()} title={contact === "new" ? s.addContact : (contact?.label ?? "")}>
			{contact ? <ContactForm key={contact === "new" ? contact : contact.id} contact={contact === "new" ? null : contact} onClose={onClose} /> : null}
		</BottomSheet>
	);
}

function ContactForm({ contact, onClose }: { contact: Contact | null; onClose: () => void }) {
	const queryClient = useQueryClient();
	const [label, setLabel] = useState(contact?.label ?? "");
	const [url, setUrl] = useState(contact?.url ?? "");
	const save = useMutation({
		mutationFn: () => (contact ? patchContact(contact.id, { label, url }) : createContact({ label: label.trim(), url: url.trim() })),
		onSuccess: async () => {
			await queryClient.invalidateQueries({ queryKey: ["admin", "contacts"] });
			onClose();
		},
	});
	return (
		<div className="flex flex-col gap-4">
			{save.isError ? <Notice tone="danger" role="alert">{save.error.message}</Notice> : null}
			<TextField label={s.label} value={label} onChange={setLabel} maxLength={120} />
			<TextField label={s.url} description={s.urlHint} value={url} onChange={setUrl} dir="ltr" />
			<Button size="lg" isDisabled={!label.trim() || !/^(https?:\/\/|tel:|mailto:)\S+$/.test(url.trim())} isPending={save.isPending} onPress={() => save.mutate()}>{t.common.save}</Button>
		</div>
	);
}
