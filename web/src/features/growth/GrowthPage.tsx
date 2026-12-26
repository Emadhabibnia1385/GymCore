import { Notice, PageHeader } from "@nyxon/nasim";
import { useState } from "react";
import { SequencesTab } from "@/features/selling";
import { Appear } from "@/shared/Appear";
import { ScrollChips } from "@/shared/ScrollChips";
import { t } from "@/strings";
import { AdviceTab } from "./AdviceTab";
import { CampaignDialog, type Draft } from "./CampaignDialog";
import { CampaignsTab } from "./CampaignsTab";
import { CodesTab } from "./CodesTab";
import { ReportTab } from "./ReportTab";
import { RiskTab } from "./RiskTab";
import { SettingsTab } from "./SettingsTab";
import { GROWTH_TABS, type GrowthTab } from "./tabs";

const g = t.growth;

/** Everything about selling in one place: advice, who is leaving, campaigns, codes and the report. */
export function GrowthPage({ tab, onTab }: { tab: GrowthTab; onTab: (tab: GrowthTab) => void }) {
	const [draft, setDraft] = useState<Draft | null>(null);
	const [told, setTold] = useState<string | null>(null);
	const write = (next: Draft) => { setTold(null); setDraft(next); };
	return (
		<div className="flex flex-col gap-4">
			<PageHeader title={g.title} description={g.hint} />
			<ScrollChips label={g.title} value={tab} onChange={(value) => onTab(value as GrowthTab)} options={GROWTH_TABS.map((value) => ({ value, label: g.tabs[value] }))} />
			{told ? <Notice tone="success" role="status">{told}</Notice> : null}
			<Appear id={tab} className="flex flex-col gap-4">
				{tab === "advice" ? <AdviceTab onWrite={write} onTab={onTab} />
					: tab === "risk" ? <RiskTab onWrite={write} />
					: tab === "campaigns" ? <CampaignsTab onWrite={write} />
					: tab === "auto" ? <SequencesTab />
					: tab === "codes" ? <CodesTab />
					: tab === "report" ? <ReportTab />
					: <SettingsTab />}
			</Appear>
			{draft ? <CampaignDialog draft={draft} onClose={() => setDraft(null)} onSent={(message) => { setDraft(null); setTold(message); onTab("campaigns"); }} /> : null}
		</div>
	);
}
