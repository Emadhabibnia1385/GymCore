import { useQuery, useQueryClient } from "@tanstack/react-query";
import { BottomSheet, Button, SectionCard } from "@nyxon/nasim";
import { useState } from "react";
import { fill, t } from "@/strings";
import { answerExit, questionQuery } from "./api";
import { ReasonForm } from "./ReasonForm";

const l = t.insights.leave;

/** For the student: ask to stop this course, or (without one) say why the last was not renewed.
 *  Nothing is drawn when there is nothing to ask. */
export function LeaveCard({ courseId }: { courseId?: number }) {
	const queryClient = useQueryClient();
	const { data } = useQuery(questionQuery(courseId ?? null));
	const [open, setOpen] = useState(false);
	if (!data?.kind || data.course_id === null) return null;
	const cancel = data.kind === "CANCEL";
	const title = cancel ? l.cancelTitle : fill(l.whyTitle, { title: data.title ?? "" });
	const hint = cancel ? l.cancelHint : l.whyHint;
	return (
		<SectionCard title={title} description={hint} actions={<Button size="sm" variant="secondary" onPress={() => setOpen(true)}>{cancel ? l.cancelOpen : l.whyOpen}</Button>}>
			<BottomSheet isOpen={open} onOpenChange={setOpen} title={title} description={hint}>
				<ReasonForm courseId={data.course_id} options={data.reasons} words={{ reason: l.reason, note: l.note, send: cancel ? l.cancelSend : l.whySend, close: t.common.close }} send={answerExit} onSent={() => void queryClient.invalidateQueries({ queryKey: ["me", "exits"] })} onClose={() => setOpen(false)} />
			</BottomSheet>
		</SectionCard>
	);
}
