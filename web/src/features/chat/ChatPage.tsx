import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { Button, ConfirmDialog, ConversationList, EmptyState, ErrorState, Modal, Notice, PageHeader, PageSkeleton, RowActions, SplitView, StatusChip } from "@nyxon/nasim";
import { useEffect, useRef, useState } from "react";
import { coachWaitingQuery } from "@/features/waiting";
import { StudentPicker } from "@/features/workouts";
import { formatNumber } from "@/shared/format";
import { PersonAvatar } from "@/shared/PersonAvatar";
import { t } from "@/strings";
import { type ChatRow, chatsQuery, openTalk, type Side, switchChat } from "./api";
import { FormsDialog } from "./FormsDialog";
import { GroupDialog } from "./GroupDialog";
import { Thread } from "./Thread";

const c = t.chat;

type Props = { side: Side; chat: number | null; form?: string; onOpen: (id: number | null) => void };

/** Every conversation of one person: for the coach all of them, for an athlete their own and groups. */
export function ChatPage({ side, chat, form, onOpen }: Props) {
	const queryClient = useQueryClient();
	const { data, isPending, isError, refetch } = useQuery(chatsQuery(side));
	const forms = useQuery({ ...coachWaitingQuery, enabled: side === "coach" }).data?.forms ?? 0;
	const [open, setOpen] = useState<"talk" | "group" | "forms" | "off" | null>(null);
	const turn = useMutation({
		mutationFn: switchChat,
		onSuccess: async () => { setOpen(null); await queryClient.invalidateQueries(); },
	});
	// «ask the coach about this exercise» comes here with its name: the private conversation, at once.
	const isAsked = useRef(false);
	const direct = data?.rows.find((row) => row.kind === "DIRECT")?.id;
	useEffect(() => {
		if (side !== "student" || !form || chat !== null || !direct || isAsked.current) return;
		isAsked.current = true;
		onOpen(direct);
	}, [side, form, chat, direct, onOpen]);

	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState as="h1" onRetry={() => void refetch()} />;
	if (!data.on) {
		return (
			<div className="flex flex-col gap-4">
				<PageHeader title={c.title} />
				{turn.isError ? <Notice tone="danger" role="alert">{turn.error.message}</Notice> : null}
				<EmptyState title={c.off} description={side === "coach" ? c.offCoach : c.offStudent} action={side === "coach" ? <Button isPending={turn.isPending} onPress={() => turn.mutate(true)}>{c.turnOn}</Button> : undefined} />
			</div>
		);
	}
	return (
		<>
			<h1 className="sr-only">{c.title}</h1>
			<SplitView
				onBack={() => onOpen(null)}
				placeholder={<EmptyState title={c.pick} />}
				list={
					<ConversationList
						label={c.list}
						selectedId={chat === null ? undefined : String(chat)}
						onSelect={(id) => onOpen(Number(id))}
						items={data.rows.map((row) => ({
							id: String(row.id), title: row.title, excerpt: row.last ?? undefined, at: row.at ?? undefined, unread: row.unread,
							avatar: row.person_id ? <PersonAvatar id={row.person_id} name={row.title} size={40} src={row.avatar ? `/api/admin/students/${row.person_id}/avatar?v=${row.avatar}` : null} /> : undefined,
							status: row.kind === "GROUP" ? <StatusChip size="sm" tone="neutral" label={c.group} /> : undefined,
						}))}
						emptyTitle={c.none}
						emptyDescription={side === "coach" ? c.noneCoach : undefined}
						toolbar={side === "coach" ? (
							<div className="flex flex-wrap items-center gap-2 p-3">
								<Button size="sm" onPress={() => setOpen("talk")}>{c.newTalk}</Button>
								<Button size="sm" variant="secondary" onPress={() => setOpen("group")}>{c.newGroup}</Button>
								{forms ? <Button size="sm" variant="secondary" onPress={() => setOpen("forms")}>{`${c.forms} (${formatNumber(forms)})`}</Button> : null}
								<RowActions label={c.settings} items={[{ id: "off", label: c.turnOff, tone: "danger" }]} onAction={() => setOpen("off")} />
							</div>
						) : undefined}
					/>
				}
				detail={chat === null ? undefined : <Thread key={chat} side={side} id={chat} form={form} onGone={() => onOpen(null)} />}
			/>
			{open === "talk" ? <TalkDialog onClose={() => setOpen(null)} onOpen={(row) => { setOpen(null); onOpen(row.id); }} /> : null}
			{open === "group" ? <GroupDialog id={null} onClose={() => setOpen(null)} onSaved={(id) => { setOpen(null); onOpen(id); }} /> : null}
			{open === "forms" ? <FormsDialog onClose={() => setOpen(null)} /> : null}
			<ConfirmDialog isOpen={open === "off"} onOpenChange={(isOpen) => !isOpen && setOpen(null)} title={c.turnOffTitle} description={c.turnOffBody} confirmLabel={c.turnOff} isPending={turn.isPending} onConfirm={() => turn.mutate(false)} />
		</>
	);
}

function TalkDialog({ onClose, onOpen }: { onClose: () => void; onOpen: (row: ChatRow) => void }) {
	const queryClient = useQueryClient();
	const open = useMutation({
		mutationFn: openTalk,
		onSuccess: async (row) => { await queryClient.invalidateQueries({ queryKey: ["chats"] }); onOpen(row); },
	});
	return (
		<Modal isOpen onOpenChange={(isOpen) => !isOpen && onClose()} isBusy={open.isPending} title={c.newTalk}>
			<div className="flex min-h-64 flex-col gap-4">
				{open.isError ? <Notice tone="danger" role="alert">{open.error.message}</Notice> : null}
				<StudentPicker value={null} onChange={(person) => person && open.mutate(person.id)} />
			</div>
		</Modal>
	);
}

/** In an athlete's page: straight to the conversation with them, while conversations are on. */
export function TalkButton({ person }: { person: number }) {
	const navigate = useNavigate();
	const isOn = useQuery(chatsQuery("coach")).data?.on;
	const open = useMutation({ mutationFn: () => openTalk(person), onSuccess: (row) => navigate({ to: "/chat", search: { c: row.id } }) });
	return isOn ? <Button size="sm" variant="secondary" isPending={open.isPending} onPress={() => open.mutate()}>{c.message}</Button> : null;
}
