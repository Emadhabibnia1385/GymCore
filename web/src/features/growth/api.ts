import { queryOptions } from "@tanstack/react-query";
import { apiFetch } from "@/shared/api";

export type Suggestion = { key: string; title: string; body: string; count: number; audience: string | null; text: string | null; wants_code: boolean; link: string | null };
export type Goal = { goal: number; income: number; left: number; days: number; per_day: number };
export type Risk = { person_id: number; student: string; phone: string | null; course_id: number; class_title: string; high: boolean; score: number; reasons: string[]; contacted: boolean };
export type Audience = { key: string; label: string; count: number };
export type Recipient = { person_id: number; name: string; phone: string | null; status: "send" | "recent" | "no_bot" | "stopped" };
export type Campaign = { id: number; title: string; audience_label: string; text: string; code: string | null; date: string; recipients: number; delivered: number; failed: number; returned: number; revenue: number };
export type CampaignBody = { title: string; audience: string; text: string; code_id: number | null; include_recent: boolean };
export type CodeBody = { code: string; title: string | null; percent: number | null; amount: number | null; product_id: number | null; expires_on: string | null; max_uses: number | null; new_only: boolean; active: boolean };
export type Code = CodeBody & { id: number; product: string | null; expires: string | null; expired: boolean; uses: number; paid: number; revenue: number; discount: number; link: string | null };
export type GrowthSettings = { referral_on: boolean; friend_percent: number; reward_percent: number; checkin_on: boolean; checkin_day: number; quiet_days: number; sales_goal: number };
export type SalesReport = {
	days: number; leads: number; won: number; open_leads: number; pipeline: number;
	sources: { source: string; label: string; leads: number; won: number; revenue: number }[];
	lost: { reason: string; label: string; count: number }[];
	orders: number; waiting_receipt: number; waiting_review: number; cancelled: number; paid: number; revenue: number; average: number; discount: number;
	products: { title: string; orders: number; paid: number; revenue: number }[];
	referrers: { person_id: number; name: string; friends: number }[];
};
export type Referral = { on: boolean; code: string | null; link: string | null; friend_percent: number; reward_percent: number; invited: number; joined: number; rewards: { code: string; percent: number; until: string | null; usable: boolean }[] };

const A = "/api/admin/growth";
export const adviceQuery = queryOptions({ queryKey: ["admin", "growth", "advice"], queryFn: () => apiFetch<{ goal: Goal; rows: Suggestion[] }>(`${A}/suggestions`) });
export const riskQuery = queryOptions({ queryKey: ["admin", "growth", "risk"], queryFn: () => apiFetch<Risk[]>(`${A}/at-risk`) });
export const audiencesQuery = queryOptions({ queryKey: ["admin", "growth", "audiences"], queryFn: () => apiFetch<Audience[]>(`${A}/audiences`) });
export const recipientsQuery = (key: string, all: boolean) => queryOptions({ queryKey: ["admin", "growth", "audiences", key, all], queryFn: () => apiFetch<Recipient[]>(`${A}/audiences/${key}?include_recent=${all}`) });
export const campaignsQuery = queryOptions({ queryKey: ["admin", "growth", "campaigns"], queryFn: () => apiFetch<Campaign[]>(`${A}/campaigns`) });
export const codesQuery = queryOptions({ queryKey: ["admin", "growth", "codes"], queryFn: () => apiFetch<Code[]>(`${A}/codes`) });
export const growthSettingsQuery = queryOptions({ queryKey: ["admin", "growth", "settings"], queryFn: () => apiFetch<GrowthSettings>(`${A}/settings`) });
export const salesReportQuery = (days: string) => queryOptions({ queryKey: ["admin", "growth", "report", days], queryFn: () => apiFetch<SalesReport>(`${A}/report?days=${days}`) });
export const referralQuery = queryOptions({ queryKey: ["me", "referral"], queryFn: () => apiFetch<Referral>("/api/me/referral") });

export const campaignChoiceQuery = queryOptions({ queryKey: ["me", "campaigns"], queryFn: () => apiFetch<{ on: boolean }>("/api/me/campaigns") });
export const saveCampaignChoice = (on: boolean) => apiFetch<{ on: boolean }>("/api/me/campaigns", { method: "PUT", body: JSON.stringify({ on }) });

export const sendCampaign = (body: CampaignBody) => apiFetch<{ message: string }>(`${A}/campaigns`, { method: "POST", body: JSON.stringify(body) });
export const saveCode = (id: number | null, body: CodeBody) => apiFetch<Code>(id ? `${A}/codes/${id}` : `${A}/codes`, { method: id ? "PUT" : "POST", body: JSON.stringify(body) });
export const deleteCode = (id: number) => apiFetch<{ message: string }>(`${A}/codes/${id}`, { method: "DELETE" });
export const saveGrowthSettings = (body: GrowthSettings) => apiFetch<GrowthSettings>(`${A}/settings`, { method: "PUT", body: JSON.stringify(body) });
