import { useQuery } from "@tanstack/react-query";
import { Button, ConversationList, EmptyState, ErrorState, LinkButton, PageHeader, PageSkeleton, SplitView } from "@nyxon/nasim";
import { type ReactNode, useState } from "react";
import AddIcon from "~icons/solar/add-circle-linear";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { type ChatRow, coachStateQuery, type Side, studentStateQuery } from "./api";
import { DayPane } from "./DayPane";
import { Talk } from "./Talk";

const a = t.assistant;

export function CoachAssistantPage() {
	const { data, isPending, isError, refetch } = useQuery(coachStateQuery);
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState as="h1" onRetry={() => void refetch()} />;
	if (!data.ready) return (
		<div className="flex flex-col gap-4">
			<PageHeader title={data.name} />
			<EmptyState title={a.notReady} description={a.notReadyHint} action={<LinkButton href="/assistant-settings">{a.toSettings}</LinkButton>} />
		</div>
	);
	return <Desk side="coach" hears={data.hears} name={data.name} chats={data.chats} />;
}

export function StudentAssistantPage() {
	const { data, isPending, isError, refetch } = useQuery(studentStateQuery);
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState as="h1" onRetry={() => void refetch()} />;
	if (!data.open) return <EmptyState as="h1" title={a.closed} description={a.closedHint} />;
	return <Desk side="student" hears={data.hears} name={data.name} chats={data.chats} note={fill(a.left, { n: formatNumber(data.left) })} aside={<DayPane day={data.day} />} />;
}

/** The talks beside the open one. A new talk is open at first, so the first word needs no tap. */
function Desk({ side, hears, name, chats, note, aside }: { side: Side; hears: boolean; name: string; chats: ChatRow[]; note?: string; aside?: ReactNode }) {
	// `turn` makes a chosen talk start clean; a new one keeps its place when it gets its number.
	const [open, setOpen] = useState<{ turn: number; id: number | null } | null>({ turn: 0, id: null });
	const go = (id: number | null) => setOpen((now) => ({ turn: (now?.turn ?? 0) + 1 + Math.random(), id }));
	return (
		<SplitView
			list={
				<ConversationList
					label={a.chats}
					items={chats.map((chat) => ({ id: String(chat.id), title: chat.title, at: chat.at }))}
					selectedId={open?.id ? String(open.id) : undefined}
					onSelect={(id) => go(Number(id))}
					toolbar={<Button fullWidth variant="secondary" onPress={() => go(null)}><AddIcon />{a.fresh}</Button>}
					emptyTitle={a.noChats}
					emptyDescription={a.noChatsHint}
				/>
			}
			detail={open ? <Talk key={open.turn} side={side} hears={hears} name={name} note={note} chatId={open.id} onStart={(id) => setOpen((now) => now && { ...now, id })} onRemoved={() => go(null)} /> : null}
			aside={aside}
			asideLabel={a.day}
			onBack={() => setOpen(null)}
		/>
	);
}
