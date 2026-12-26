import { useMutation } from "@tanstack/react-query";
import { BottomSheet, Button, FilterChips, Notice, TextAreaField } from "@nyxon/nasim";
import { useState } from "react";
import DislikeIcon from "~icons/solar/dislike-linear";
import LikeIcon from "~icons/solar/like-linear";
import { t } from "@/strings";
import { type Message, rateMessage, type Rating, type Side } from "./api";

const a = t.assistant;
type Reason = Exclude<Rating, "good">;

/** 👍, or 👎 with why; what the coach corrects here is learned. */
export function RateAnswer({ side, message }: { side: Side; message: Message }) {
	const [isOpen, setOpen] = useState(false);
	const [reason, setReason] = useState<Reason>("wrong");
	const [text, setText] = useState("");
	const rate = useMutation({ mutationFn: ({ rating, words }: { rating: Rating; words?: string }) => rateMessage(side, message.id, rating, words), onSuccess: () => setOpen(false) });
	if (message.rating || rate.isSuccess) return <span role="status" className="ms-auto text-sm text-muted">{a.rated}</span>;
	return (
		<div className="ms-auto flex">
			<Button isIconOnly variant="ghost" className="size-9 pointer-coarse:size-11" aria-label={a.good} isDisabled={rate.isPending} onPress={() => rate.mutate({ rating: "good" })}><LikeIcon /></Button>
			<Button isIconOnly variant="ghost" className="size-9 pointer-coarse:size-11" aria-label={a.bad} isDisabled={rate.isPending} onPress={() => setOpen(true)}><DislikeIcon /></Button>
			<BottomSheet isOpen={isOpen} onOpenChange={setOpen} title={a.badTitle}>
				<div className="flex flex-col gap-4">
					{rate.isError ? <Notice tone="danger" role="alert">{rate.error.message}</Notice> : null}
					<FilterChips label={a.badTitle} value={reason} onChange={(value) => setReason(value as Reason)} options={Object.entries(a.reasons).map(([value, label]) => ({ value, label }))} />
					{side === "coach" ? <TextAreaField label={a.correction} description={a.correctionHint} value={text} onChange={setText} rows={3} maxLength={300} /> : null}
					<Button size="lg" isPending={rate.isPending} onPress={() => rate.mutate({ rating: reason, words: text })}>{a.sendRating}</Button>
				</div>
			</BottomSheet>
		</div>
	);
}
