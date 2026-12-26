import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { Button, ConfirmDialog, Conversation, type ConversationMessage, ImageViewer, MessageBar, Notice, RowActions } from "@nyxon/nasim";
import { useEffect, useRef, useState } from "react";
import GalleryIcon from "~icons/solar/gallery-add-linear";
import VideoIcon from "~icons/solar/videocamera-record-linear";
import { fill, t } from "@/strings";
import { ApiError } from "@/shared/api";
import { fileOf, leaveGroup, markRead, type Message, olderMessages, sayFile, sayText, type Side, takeBack, type Thread as ThreadData, threadQuery } from "./api";
import { GroupDialog } from "./GroupDialog";
import { mergeMessages } from "./merge";
import { VideoDialog } from "./VideoDialog";
import { VideoView } from "./VideoView";

const c = t.chat;
const MOST_TEXT = 4000;

export function Thread({ side, id, form, onGone }: { side: Side; id: number; form?: string; onGone: () => void }) {
	const queryClient = useQueryClient();
	const navigate = useNavigate();
	const query = useQuery(threadQuery(side, id));
	const [older, setOlder] = useState<{ messages: Message[]; more: boolean } | null>(null);
	const [text, setText] = useState("");
	const [seen, setSeen] = useState<Message | null>(null);
	const [open, setOpen] = useState<"video" | "group" | "takeBack" | "leave" | null>(form ? "video" : null);
	const picker = useRef<HTMLInputElement>(null);
	const chat = query.data?.chat;
	const messages = mergeMessages(older?.messages ?? [], query.data?.messages ?? []);
	const last = messages.at(-1)?.id;

	const took = (thread: ThreadData) => {
		queryClient.setQueryData(threadQuery(side, id).queryKey, thread);
		void queryClient.invalidateQueries({ queryKey: ["chats", side], exact: true });
	};
	const say = useMutation({ mutationFn: (words: string) => sayText(side, id, words), onSuccess: took, onError: (_, words) => setText((now) => now || words) });
	const photo = useMutation({ mutationFn: (file: File) => sayFile(side, id, file, { kind: "photo", text: text.trim() }), onSuccess: (thread) => { setText(""); took(thread); } });
	const more = useMutation({
		mutationFn: () => olderMessages(side, id, messages[0]?.id ?? 0),
		onSuccess: (page) => setOlder((now) => ({ messages: [...page.messages, ...(now?.messages ?? query.data?.messages ?? [])], more: page.older })),
	});
	const lastMine = [...messages].reverse().find((message) => message.mine && !message.removed);
	const back = useMutation({
		mutationFn: () => takeBack(side, id, lastMine?.id ?? 0),
		onSuccess: async () => {
			setOpen(null);
			setOlder(null);
			await queryClient.invalidateQueries({ queryKey: ["chat", side, id] });
		},
	});
	const leave = useMutation({ mutationFn: () => leaveGroup(id), onSuccess: async () => { await queryClient.invalidateQueries({ queryKey: ["chats"] }); onGone(); } });

	// What is on the screen has been read; a hidden tab reads nothing.
	useEffect(() => {
		if (!last) return;
		const read = () => {
			if (document.visibilityState !== "visible") return;
			void markRead(side, id, last).then(() => Promise.all([
				queryClient.invalidateQueries({ queryKey: ["chats", side], exact: true }),
				queryClient.invalidateQueries({ queryKey: [side === "coach" ? "admin" : "me", "waiting"] }),
			]), () => undefined);
		};
		read();
		document.addEventListener("visibilitychange", read);
		return () => document.removeEventListener("visibilitychange", read);
	}, [side, id, last, queryClient]);

	const isGroup = chat?.kind === "GROUP";
	const actions = [
		...(side === "coach" && isGroup ? [{ id: "group", label: c.editGroup }] : []),
		...(side === "coach" && chat?.person_id ? [{ id: "profile", label: c.profile }] : []),
		...(lastMine ? [{ id: "takeBack", label: c.takeBack, tone: "danger" as const }] : []),
		...(side === "student" && isGroup ? [{ id: "leave", label: c.leave, tone: "danger" as const }] : []),
	];
	const gone = query.error instanceof ApiError && query.error.status === 404;
	const failed = say.error ?? photo.error ?? back.error ?? leave.error;
	return (
		<>
			<Conversation
				title={chat?.title ?? c.title}
				description={!chat ? undefined : isGroup ? c.group : side === "student" ? c.private : c.privateCoach}
				messages={query.isPending ? undefined : messages.map((message) => said(message, side, id))}
				isError={query.isError && !query.data}
				onRetry={gone ? onGone : () => void query.refetch()}
				hasOlder={older ? older.more : query.data?.older}
				isLoadingOlder={more.isPending}
				onLoadOlder={() => { if (!more.isPending) more.mutate(); }}
				onOpenAttachment={(_, message) => setSeen(messages.find((one) => one.id === message.id) ?? null)}
				emptyTitle={side === "student" ? c.firstTitle : undefined}
				emptyDescription={side === "student" ? (isGroup ? undefined : c.firstBody) : c.firstBodyCoach}
				themLabel={side === "student" ? undefined : chat?.title}
				actions={actions.length ? <RowActions label={c.more} items={actions} onAction={(key) => { if (key === "profile") void navigate({ to: "/students/$id", params: { id: String(chat?.person_id) } }); else setOpen(key as typeof open); }} /> : null}
				composer={chat && !chat.can_write ? <MessageBar closedNote={chat.closed ? c.closed : c.readOnly} /> : (
					<>
						<MessageBar
							label={c.message}
							sendLabel={c.send}
							value={text}
							onValueChange={setText}
							onSubmit={() => { const words = text.trim(); if (!words || say.isPending) return; setText(""); say.mutate(words); }}
							canSend={text.trim() !== ""}
							isSending={say.isPending || photo.isPending}
							maxLength={MOST_TEXT}
							leading={
								<div className="flex items-center">
									<Button isIconOnly variant="ghost" className="size-11" aria-label={c.attach} isDisabled={photo.isPending} onPress={() => picker.current?.click()}><GalleryIcon /></Button>
									{isGroup ? null : <Button isIconOnly variant="ghost" className="size-11" aria-label={side === "student" ? c.form : c.video} onPress={() => setOpen("video")}><VideoIcon /></Button>}
								</div>
							}
							notice={failed ? <Notice tone="danger" role="alert">{failed.message}</Notice> : null}
						/>
						<input ref={picker} type="file" accept="image/*" className="sr-only" tabIndex={-1} aria-hidden onChange={(event) => { const file = event.target.files?.[0]; event.target.value = ""; if (file) photo.mutate(file); }} />
					</>
				)}
			/>
			{open === "video" && chat && !isGroup ? <VideoDialog side={side} id={id} exercise={form ?? ""} onClose={() => setOpen(null)} onSent={(thread) => { setOpen(null); took(thread); }} /> : null}
			{open === "group" ? <GroupDialog id={id} onClose={() => setOpen(null)} onSaved={() => setOpen(null)} onDeleted={onGone} /> : null}
			<ConfirmDialog isOpen={open === "takeBack"} onOpenChange={(isOpen) => !isOpen && setOpen(null)} tone="danger" title={c.takeBackTitle} description={lastMine?.text ?? c.takeBackBody} confirmLabel={c.takeBack} isPending={back.isPending} onConfirm={() => back.mutate()} />
			<ConfirmDialog isOpen={open === "leave"} onOpenChange={(isOpen) => !isOpen && setOpen(null)} tone="danger" title={c.leaveTitle} description={c.leaveBody} confirmLabel={c.leave} isPending={leave.isPending} onConfirm={() => leave.mutate()} />
			{seen?.file === "photo" ? <ImageViewer isOpen onOpenChange={(isOpen) => !isOpen && setSeen(null)} src={fileOf(side, id, seen.id)} title={c.photo} /> : null}
			{seen?.file === "video" ? <VideoView side={side} chat={id} message={seen} onClose={() => setSeen(null)} /> : null}
		</>
	);
}

function said(message: Message, side: Side, chat: number): ConversationMessage {
	const isForm = message.exercise !== null;
	const name = isForm ? fill(c.formOf, { exercise: message.exercise ?? "" }) : message.file === "photo" ? c.photo : c.video;
	const lines = [
		message.removed ? c.removed : null,
		message.gone ? c.gone : null,
		isForm && !message.removed ? `${message.file ? "" : `${name}: `}${message.verdict ? c.verdicts[message.verdict] : ""}` : null,
		message.text,
	].filter(Boolean);
	return {
		id: message.id, at: message.at, author: message.mine ? "me" : "them", name: message.mine ? undefined : message.author,
		text: lines.join("\n") || undefined,
		attachments: message.file ? [{ name, thumbnail: message.file === "photo" ? fileOf(side, chat, message.id) : undefined }] : undefined,
	};
}
