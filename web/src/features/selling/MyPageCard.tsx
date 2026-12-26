import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, CheckboxField, Notice, SectionCard, StatusChip, TextAreaField, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { t } from "@/strings";
import { approveSample, deleteMyReview, type MyPage, myPageQuery, type SampleRow, saveMyReview, withdrawSample } from "./api";
import { SampleCard } from "./SampleCard";

const m = t.coachPage.mine;

/** On the account page: what of the athlete strangers may see, decided by the athlete alone. */
export function MyPageCard({ name }: { name: string }) {
	const queryClient = useQueryClient();
	const { data } = useQuery(myPageQuery);
	const put = (saved: MyPage) => queryClient.setQueryData(myPageQuery.queryKey, saved);
	if (!data || !(data.can_review || data.review || data.samples.length)) return null;
	return (
		<SectionCard title={m.title} description={m.hint}>
			<div className="flex flex-col gap-6">
				{data.link ? <a href={data.link} target="_blank" rel="noopener" className="self-start text-sm text-accent underline">{m.see}</a> : null}
				{data.samples.map((row) => <Mine key={`${row.id}-${row.approved}`} row={row} name={name} onSaved={put} />)}
				{data.can_review || data.review ? <ReviewForm key={data.review?.text ?? ""} data={data} name={name} onSaved={put} /> : null}
			</div>
		</SectionCard>
	);
}

function Mine({ row, name, onSaved }: { row: SampleRow; name: string; onSaved: (saved: MyPage) => void }) {
	const [shownAs, setShownAs] = useState(name.split(" ")[0] ?? "");
	const [agree, setAgree] = useState(false);
	const yes = useMutation({ mutationFn: () => approveSample(row.id, { name: shownAs, agree }), onSuccess: onSaved });
	const no = useMutation({ mutationFn: () => withdrawSample(row.id), onSuccess: onSaved });
	const error = yes.error ?? no.error;
	return (
		<div className="flex max-w-md flex-col gap-4 rounded-field border border-border p-4">
			<div className="flex items-center justify-between gap-2"><span className="font-medium">{row.approved ? m.sampleOn : m.sampleAsk}</span><StatusChip size="sm" tone={row.approved ? "success" : "warning"} label={row.approved ? m.public : m.private} /></div>
			{error ? <Notice tone="danger" role="alert">{error.message}</Notice> : null}
			<SampleCard sample={row.approved ? row : { ...row, name: shownAs || row.name }} base="/api/me/coach-page" />
			{row.approved ? null : (
				<>
					<TextField label={m.name} description={m.nameHint} value={shownAs} onChange={setShownAs} maxLength={80} />
					<CheckboxField label={m.agreeSample} value={agree} onChange={setAgree} />
				</>
			)}
			<div className="flex flex-wrap gap-2">
				{row.approved ? null : <Button size="sm" isDisabled={!agree || !shownAs.trim()} isPending={yes.isPending} onPress={() => yes.mutate()}>{m.approve}</Button>}
				<Button size="sm" variant="danger-soft" isPending={no.isPending} onPress={() => no.mutate()}>{row.approved ? m.withdraw : m.refuse}</Button>
			</div>
		</div>
	);
}

function ReviewForm({ data, name, onSaved }: { data: MyPage; name: string; onSaved: (saved: MyPage) => void }) {
	const [shownAs, setShownAs] = useState(data.review?.name ?? name.split(" ")[0] ?? "");
	const [text, setText] = useState(data.review?.text ?? "");
	const [agree, setAgree] = useState(false);
	const save = useMutation({ mutationFn: () => saveMyReview({ name: shownAs, text, agree }), onSuccess: onSaved });
	const remove = useMutation({ mutationFn: deleteMyReview, onSuccess: onSaved });
	const error = save.error ?? remove.error;
	return (
		<div className="flex flex-col gap-4">
			<h3 className="font-medium">{m.review}</h3>
			{error ? <Notice tone="danger" role="alert">{error.message}</Notice> : null}
			{data.review ? <Notice tone={data.review_shown ? "success" : "info"}>{data.review_shown ? m.reviewShown : m.reviewWaits}</Notice> : null}
			<TextAreaField label={m.text} description={m.textHint} value={text} onChange={setText} rows={4} maxLength={1000} />
			<TextField label={m.name} description={m.nameHint} value={shownAs} onChange={setShownAs} maxLength={80} />
			<CheckboxField label={m.agreeReview} value={agree} onChange={setAgree} />
			<div className="flex flex-wrap gap-2">
				<Button size="sm" isDisabled={!agree || !shownAs.trim() || text.trim().length < 10} isPending={save.isPending} onPress={() => save.mutate()}>{data.review ? m.update : m.sendReview}</Button>
				{data.review ? <Button size="sm" variant="danger-soft" isPending={remove.isPending} onPress={() => remove.mutate()}>{m.deleteReview}</Button> : null}
			</div>
		</div>
	);
}
