import { useQuery, useQueryClient } from "@tanstack/react-query";
import { BottomSheet, Button } from "@nyxon/nasim";
import { t } from "@/strings";
import { exitsQuery, recordExit } from "./api";
import { ReasonForm } from "./ReasonForm";

const e = t.insights.exits;

/** After the coach closes a course with something left in it: why did it end? */
export function WhySheet({ courseId, onClose }: { courseId: number | null; onClose: () => void }) {
	const queryClient = useQueryClient();
	const { data } = useQuery({ ...exitsQuery, enabled: courseId !== null });
	return (
		<BottomSheet isOpen={courseId !== null} onOpenChange={(open) => !open && onClose()} title={e.why} description={e.whyHint}>
			{courseId !== null && data ? (
				<div className="flex flex-col gap-3">
					<ReasonForm courseId={courseId} options={data.options} words={{ reason: e.reason, note: e.note, send: e.save, close: t.common.close }} send={recordExit} onSent={() => void queryClient.invalidateQueries({ queryKey: ["admin"] })} onClose={onClose} />
					<Button variant="ghost" onPress={onClose}>{e.skip}</Button>
				</div>
			) : null}
		</BottomSheet>
	);
}
