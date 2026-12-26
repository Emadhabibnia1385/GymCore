import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, ConfirmDialog, EmptyState } from "@nyxon/nasim";
import { useState } from "react";
import { fill, t } from "@/strings";
import { type Challenge, myChallengesQuery, takePart } from "./api";
import { ChallengeCard } from "./ChallengeCard";
import { Failed } from "./HabitCard";

const h = t.habits;

export function MyChallenges() {
	const queryClient = useQueryClient();
	const { data } = useQuery(myChallengesQuery);
	const [asked, setAsked] = useState<Challenge | null>(null);
	const part = useMutation({
		mutationFn: (row: Challenge) => takePart(row.id, !row.joined),
		onSuccess: (rows) => queryClient.setQueryData(myChallengesQuery.queryKey, rows),
		onSettled: () => setAsked(null),
	});
	if (!data) return null;
	return (
		<section className="flex flex-col gap-3">
			<h2 className="text-lg font-semibold">{h.challenges}</h2>
			<p className="text-sm text-muted">{h.challengesHint}</p>
			<Failed error={part.error} />
			{data.rows.length === 0 ? <EmptyState title={h.challengesNone} /> : (
				<ul className="grid grid-cols-1 items-start gap-4 xl:grid-cols-2">
					{data.rows.map((row) => (
						<li key={row.id}><ChallengeCard row={row} showsTable={row.joined} actions={row.state === "over" ? undefined : <Button size="sm" variant={row.joined ? "ghost" : "primary"} onPress={() => setAsked(row)}>{row.joined ? h.leave : h.join}</Button>} /></li>
					))}
				</ul>
			)}
			<ConfirmDialog isOpen={asked !== null} onOpenChange={(open) => !open && setAsked(null)} title={asked?.joined ? h.leaveTitle : fill(h.joinTitle, { title: asked?.title ?? "" })} description={asked?.joined ? h.leaveBody : h.joinBody} confirmLabel={asked?.joined ? h.leave : h.join} isPending={part.isPending} onConfirm={() => { if (asked) part.mutate(asked); }} />
		</section>
	);
}
