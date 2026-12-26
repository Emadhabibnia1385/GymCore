import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Button, CopyField, SectionCard } from "@nyxon/nasim";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { type Referral, referralQuery } from "./api";

const r = t.referral;

/** The student's invite link and what it has earned; nothing while the coach keeps it off. */
export function ReferralCard() {
	const { data } = useQuery(referralQuery);
	if (!data || (!data.on && data.rewards.length === 0)) return null;
	return (
		<SectionCard title={data.on ? r.title : r.rewards}>
			<div className="flex flex-col gap-4">
				{data.on ? <Invite data={data} /> : null}
				{data.rewards.length ? (
					<ul className="flex flex-col gap-2">
						{data.rewards.map((row) => (
							<li key={row.code} className="flex flex-wrap items-center justify-between gap-2 rounded-field border border-border p-3 text-sm">
								<span>{fill(r.rewardLine, { n: formatNumber(row.percent), date: row.until ?? "" })}</span>
								{row.usable ? <Link to="/order" search={{ tab: "online", code: row.code }} className="text-accent underline">{r.useIt}</Link> : <span className="text-muted">{r.used}</span>}
							</li>
						))}
					</ul>
				) : null}
			</div>
		</SectionCard>
	);
}

function Invite({ data }: { data: Referral }) {
	const friend = formatNumber(data.friend_percent);
	const link = data.link;
	return (
		<>
			<p className="text-sm">
				{fill(r.body, { friend })}{data.reward_percent > 0 ? ` ${fill(r.reward, { percent: formatNumber(data.reward_percent) })}` : ""}
				{data.joined > 0 ? ` ${fill(r.joined, { n: formatNumber(data.joined) })}` : ""}
			</p>
			{link ? <CopyField label={r.link} value={link} /> : data.code ? <CopyField label={r.code} value={data.code} /> : null}
			{link && "share" in navigator ? <Button variant="secondary" onPress={() => void navigator.share({ text: fill(r.shareText, { friend }), url: link }).catch(() => undefined)}>{r.share}</Button> : null}
		</>
	);
}
