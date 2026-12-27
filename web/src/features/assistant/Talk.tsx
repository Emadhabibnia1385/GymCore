import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Button, ConfirmDialog, Conversation, type ConversationMessage, LinkButton, MessageBar, Notice, Spinner } from "@nyxon/nasim";
import { type ReactNode, useEffect, useRef, useState } from "react";
import DumbbellIcon from "~icons/solar/dumbbell-large-linear";
import GalleryIcon from "~icons/solar/gallery-add-linear";
import MicIcon from "~icons/solar/microphone-3-linear";
import PlateIcon from "~icons/solar/camera-linear";
import StopIcon from "~icons/solar/stop-circle-linear";
import TrashIcon from "~icons/solar/trash-bin-minimalistic-linear";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { type Message, removeChat, type Side } from "./api";
import { MOST_PHOTOS, toPhotos } from "./media";
import { PendingCards } from "./PendingCards";
import { RateAnswer } from "./RateAnswer";
import { useDictation } from "./useDictation";
import { useRecorder } from "./useRecorder";
import { useTalk } from "./useTalk";

const a = t.assistant;
const MOST_TEXT = 4000;

const said = (message: Message): ConversationMessage => ({
	id: message.id,
	author: message.role === "user" ? "me" : "them",
	text: message.text || undefined,
	at: message.at,
	attachments: message.photos ? [{ name: fill(a.photoOf, { n: formatNumber(message.photos) }) }] : undefined,
});

type Picked = { blob: Blob; url: string };

export function Talk({ side, hears, name, note, chatId, onStart, onRemoved }: { side: Side; hears: boolean; name: string; note?: string; chatId: number | null; onStart: (id: number) => void; onRemoved: () => void }) {
	const queryClient = useQueryClient();
	const talk = useTalk(side, chatId, onStart);
	const [text, setText] = useState("");
	const [photos, setPhotos] = useState<Picked[]>([]);
	const [isReading, setReading] = useState(false);
	const [isRemoving, setRemoving] = useState(false);
	const picker = useRef<HTMLInputElement>(null);
	// The addresses of every picture shown here live as long as the conversation is on screen.
	const urls = useRef<string[]>([]);
	useEffect(() => () => { for (const url of urls.current) URL.revokeObjectURL(url); }, []);
	const before = useRef("");
	const onHeard = {
		onText: (heard: string) => setText([before.current, heard].filter(Boolean).join(" ").slice(0, MOST_TEXT)),
		onError: (reason: "blocked" | "failed", message?: string) => talk.setError(reason === "blocked" ? a.micBlocked : (message ?? a.micFailed)),
	};
	const dictation = useDictation(onHeard);
	const recorder = useRecorder({ side, ...onHeard });
	const voice = hears && recorder.isSupported ? recorder : dictation;
	const isHearing = recorder.isHearing;
	const remove = useMutation({
		mutationFn: () => removeChat(side, talk.id ?? 0),
		onSuccess: async () => { await queryClient.invalidateQueries({ queryKey: ["assistant", side], exact: true }); onRemoved(); },
	});

	const isBusy = talk.live !== null;
	const messages = (talk.saved.data?.messages ?? []).filter(({ id }) => !talk.live || id <= talk.live.after);
	const pending = isBusy ? [] : (talk.saved.data?.pending ?? []);
	const last = isBusy ? undefined : messages.at(-1);

	async function pick(files: File[], words?: string) {
		if (!files.length) return;
		talk.setError(null);
		setReading(true);
		try {
			const room = MOST_PHOTOS - photos.length;
			const added = (await toPhotos(files, room)).map((blob) => ({ blob, url: URL.createObjectURL(blob) }));
			urls.current.push(...added.map(({ url }) => url));
			setPhotos((kept) => [...kept, ...added]);
			if (files.length > room) talk.setError(fill(a.most, { n: formatNumber(MOST_PHOTOS) }));
			if (words) setText((typed) => typed || words);
		} catch {
			talk.setError(a.unread);
		} finally {
			setReading(false);
		}
	}

	const words = useRef<string>(undefined);
	function openPicker(ready?: string) {
		words.current = ready;
		picker.current?.click();
	}

	async function send(typed = text) {
		if (isBusy || isReading || isHearing || (!typed.trim() && !photos.length)) return;
		const sent = photos;
		voice.drop();
		setText("");
		setPhotos([]);
		const isSaved = await talk.ask(typed.trim(), sent.map(({ blob }) => blob), sent.map(({ url }) => url));
		if (!isSaved) { // it never left: give it back
			setText((now) => now || typed);
			setPhotos((now) => (now.length ? now : sent));
		}
	}

	const shown: ConversationMessage[] = messages.map(said);
	if (talk.live) {
		const { asked, answer, doing, at } = talk.live;
		if (asked !== undefined) shown.push({ id: "asked", author: "me", text: asked || undefined, at, attachments: talk.live.photos.map((thumbnail, i) => ({ name: fill(a.photoNow, { n: formatNumber(i + 1) }), thumbnail })) });
		if (answer) shown.push({ id: "answer", author: "them", text: answer, at });
		else shown.push({ id: "doing", author: "system", text: doing ? fill(a.working, { title: doing }) : a.thinking, at });
	}

	const hello = side === "coach" ? { emptyTitle: a.coachHello, emptyDescription: a.coachHint } : { emptyTitle: a.studentHello, emptyDescription: a.studentHint };
	const isNew = talk.id === null && !isBusy;
	return (
		<>
			<Conversation
				title={name}
				description={note ?? a.latin}
				messages={talk.id !== null && talk.saved.isPending && !isBusy ? undefined : shown}
				isError={talk.saved.isError}
				onRetry={() => void talk.saved.refetch()}
				themLabel={name}
				{...hello}
				actions={talk.id !== null && !isBusy ? <Button isIconOnly variant="ghost" className="size-11" aria-label={a.remove} onPress={() => setRemoving(true)}><TrashIcon /></Button> : null}
				composer={
					<div className="mx-auto flex w-full max-w-3xl flex-col gap-3">
						{pending.length ? <PendingCards cards={pending} onDecide={(approve) => void talk.decide(approve)} /> : null}
						{last?.role === "assistant" ? (
							<div className="flex flex-wrap items-center justify-between gap-2">
								{last.offer ? <LinkButton href={`/order?product=${last.offer.id}`}>{fill(a.offer, { title: last.offer.title })}</LinkButton> : null}
								<RateAnswer key={last.id} side={side} message={last} />
							</div>
						) : null}
						{isNew && !text && !photos.length ? <Starters side={side} onPhoto={openPicker} onSay={(idea) => void send(idea)} /> : null}
						<MessageBar
							label={a.message}
							sendLabel={a.send}
							value={text}
							onValueChange={setText}
							onSubmit={() => void send()}
							canSend={!isReading && !isHearing && (text.trim() !== "" || photos.length > 0)}
							isSending={isBusy}
							maxLength={MOST_TEXT}
							leading={
								<div className="flex items-center">
									<Button isIconOnly variant="ghost" className="size-11" aria-label={a.photo} isDisabled={isBusy || isReading || photos.length >= MOST_PHOTOS} onPress={() => openPicker()}><GalleryIcon /></Button>
									{voice.isSupported ? (
										<Button isIconOnly variant={voice.isListening ? "danger-soft" : "ghost"} className="size-11" aria-label={voice.isListening ? a.stopSpeaking : a.speak} isDisabled={isBusy || isHearing} onPress={() => { if (voice.isListening) voice.stop(); else { before.current = text.trim(); voice.start(); } }}>
											{voice.isListening ? <StopIcon /> : <MicIcon />}
										</Button>
									) : null}
								</div>
							}
							attachment={isReading ? <span className="flex items-center gap-2 text-sm text-muted"><Spinner size="sm" />{a.reading}</span> : photos.length ? <Thumbs photos={photos} onClear={() => setPhotos([])} /> : null}
							notice={talk.error ? <Notice tone="danger" role="alert">{talk.error}</Notice> : voice.isListening ? <span role="status" className="text-sm text-muted">{a.listening}</span> : isHearing ? <span role="status" className="flex items-center gap-2 text-sm text-muted"><Spinner size="sm" />{a.hearing}</span> : null}
						/>
						<input ref={picker} type="file" accept="image/*,video/*" multiple className="sr-only" tabIndex={-1} aria-hidden onChange={(event) => { const files = [...(event.target.files ?? [])]; event.target.value = ""; void pick(files, words.current); }} />
					</div>
				}
			/>
			<ConfirmDialog isOpen={isRemoving} onOpenChange={setRemoving} tone="danger" title={a.removeTitle} description={a.removeBody} confirmLabel={a.remove} isPending={remove.isPending} onConfirm={() => remove.mutate()} />
		</>
	);
}

function Thumbs({ photos, onClear }: { photos: Picked[]; onClear: () => void }) {
	return (
		<div className="flex flex-wrap items-center gap-2">
			{photos.map(({ url }, i) => <img key={url} src={url} alt={fill(a.photoNow, { n: formatNumber(i + 1) })} className="size-14 rounded-xl object-cover" />)}
			<Button size="sm" variant="ghost" className="pointer-coarse:h-11" onPress={onClear}>{a.removePhotos}</Button>
		</div>
	);
}

/** The first tap for someone who does not know what to ask. */
function Starters({ side, onPhoto, onSay }: { side: Side; onPhoto: (words: string) => void; onSay: (idea: string) => void }) {
	const button = (label: string, press: () => void, icon?: ReactNode) => <Button key={label} size="sm" variant="secondary" className="pointer-coarse:h-11" onPress={press}>{icon}{label}</Button>;
	return (
		<div className="flex flex-wrap gap-2">
			{side === "coach" ? a.coachIdeas.map((idea) => button(idea, () => onSay(idea))) : [
				button(a.mealPhoto, () => onPhoto(a.mealText), <PlateIcon />),
				button(a.machinePhoto, () => onPhoto(a.machineText), <DumbbellIcon />),
			]}
		</div>
	);
}
