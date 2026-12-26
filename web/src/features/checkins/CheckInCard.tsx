import { useQuery } from "@tanstack/react-query";
import { CardLink } from "@/shared/CardLink";
import { t } from "@/strings";
import { mineQuery } from "./api";

const c = t.checkin;

/** On the student's first page: this week's question, or the coach's answer to it. */
export function CheckInCard() {
	const { data } = useQuery(mineQuery);
	if (!data?.on || (data.current ? !data.current.reply : data.reported)) return null;
	return (
		<CardLink to="/check-in">
			<span className="flex min-w-0 flex-col">
				<span className="font-medium">{data.current ? c.cardReply : c.cardAsk}</span>
				<span className="truncate text-sm text-muted">{data.current?.reply ?? c.mineHint}</span>
			</span>
			<span className="shrink-0 text-sm text-accent underline">{data.current ? c.cardOpen : c.cardGo}</span>
		</CardLink>
	);
}
