import { KeyValueList, Notice } from "@nyxon/nasim";
import { t } from "@/strings";
import type { Health } from "./api";

const p = t.papers;

/** What was answered, the «yes» ones first; the same for the athlete and the coach. */
export function HealthAnswers({ form }: { form: Health }) {
	const emergency = [form.emergency_name, form.emergency_phone].filter(Boolean).join(" · ");
	return (
		<div className="flex flex-col gap-3">
			{form.yes.length === 0 ? <p>{p.allNo}</p> : (
				<Notice tone="warning">
					<p className="font-medium">{p.yesTo}</p>
					<ul className="mt-1 list-disc ps-5">{form.yes.map((question) => <li key={question.code}>{question.text}</li>)}</ul>
				</Notice>
			)}
			<KeyValueList
				layout="stacked"
				items={[
					form.details && { label: p.detailsLabel, value: <span className="whitespace-pre-line">{form.details}</span> },
					form.injuries && { label: p.injuriesLabel, value: <span className="whitespace-pre-line">{form.injuries}</span> },
					form.medicines && { label: p.medicinesLabel, value: <span className="whitespace-pre-line">{form.medicines}</span> },
					emergency && { label: p.emergencyLabel, value: <bdi>{emergency}</bdi> },
					form.review && { label: p.reviewLabel, value: <span className="whitespace-pre-line">{form.review}</span> },
				].map((row) => row || null)}
			/>
		</div>
	);
}
