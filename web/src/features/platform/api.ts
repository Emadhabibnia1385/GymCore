import { queryOptions } from "@tanstack/react-query";
import type { Me } from "@/features/auth";
import { apiFetch } from "@/shared/api";
import { uploadFile } from "@/shared/upload";

export type Standing = { access: string; late: boolean; kind: string | null; title: string | null; ends: string | null; days_left: number | null; limit: number | null };
export type CoachRow = { id: number; name: string; phone: string | null; host: string; state: "BUILDING" | "READY" | "SUSPENDED"; problem: string | null; standing: Standing };
export type PlatformPayment = { id: number; workspace_id: number; coach: string; title: string; amount: number; method: string; reference: string | null; state: string; reason: string | null; date: string; has_receipt: boolean };
export type Overview = { coaches: number; paying: number; trial: number; ending: number; stopped: number; income: number; month: string; waiting: PlatformPayment[]; rows: CoachRow[]; domain: string; ready_to_sell: boolean };
export type BotPlatform = "TELEGRAM" | "BALE";
export type Bot = { platform: BotPlatform; username: string; linked: boolean };
export type Domain = { host: string; verified: boolean };
export type CoachView = CoachRow & { slug: string; note: string | null; since: string; athletes: number | null; url: string; bots: Bot[]; domain: Domain | null; payments: PlatformPayment[]; events: { date: string; actor: string; text: string }[] };
export type PlanBody = { title: string; description: string | null; price: number; days: number; athletes: number | null; active: boolean };
export type Plan = PlanBody & { id: number };
export type CoachBody = { name: string; slug: string; phone: string | null; note: string | null };
export type PlatformSettings = { trial_days: string; grace_days: string; close_days: string; card_number: string; card_name: string; support: string; sales_open: string };
export type Subscription = {
	standing: Standing; athletes: number; read_only_on: string | null; plans: Plan[]; sales_open: boolean; card_number: string; card_name: string; support: string;
	payments: { id: number; title: string; amount: number; state: string; reason: string | null; date: string }[]; waiting: boolean;
};
export type Channels = { bots: Bot[]; telegram_linked: boolean; own_host: string; domain: Domain | null; point_to: string };

const send = <T = unknown>(method: string, path: string, body?: unknown) => apiFetch<T>(path, { method, body: body === undefined ? undefined : JSON.stringify(body) });

export const PLATFORM = ["platform"];
export const overviewQuery = queryOptions({ queryKey: [...PLATFORM, "overview"], queryFn: () => apiFetch<Overview>("/api/platform/overview") });
export const coachQuery = (id: number) => queryOptions({ queryKey: [...PLATFORM, "coach", id], queryFn: () => apiFetch<CoachView>(`/api/platform/coaches/${id}`) });
export const plansQuery = queryOptions({ queryKey: [...PLATFORM, "plans"], queryFn: () => apiFetch<Plan[]>("/api/platform/plans") });
export const settingsQuery = queryOptions({ queryKey: [...PLATFORM, "settings"], queryFn: () => apiFetch<PlatformSettings>("/api/platform/settings") });

export const addCoach = (body: CoachBody & { trial_days: number | null }) => send<{ id: number; invite: string | null }>("POST", "/api/platform/coaches", body);
export const editCoach = (id: number, body: CoachBody) => send("PUT", `/api/platform/coaches/${id}`, body);
/** build, invite, suspend, resume, gift, payments: what the owner does about one coach. */
export const act = <T = unknown>(id: number, what: string, body?: unknown) => send<T>("POST", `/api/platform/coaches/${id}/${what}`, body);
export const dropDomain = (id: number) => send("DELETE", `/api/platform/coaches/${id}/domain`);
export const savePlan = (id: number | null, body: PlanBody) => send<Plan>(id ? "PUT" : "POST", `/api/platform/plans${id ? `/${id}` : ""}`, body);
export const saveSettings = (body: PlatformSettings) => send<PlatformSettings>("PUT", "/api/platform/settings", body);
export const approvePayment = (id: number) => send("POST", `/api/platform/payments/${id}/approve`);
export const rejectPayment = (id: number, reason: string) => send("POST", `/api/platform/payments/${id}/reject`, { reason });
export const paymentReceiptUrl = (id: number) => `/api/platform/payments/${id}/receipt`;

export const subscriptionQuery = queryOptions({ queryKey: ["admin", "subscription"], queryFn: () => apiFetch<Subscription>("/api/admin/subscription") });
export const sendReceipt = (plan: number, file: File) => uploadFile("/api/admin/subscription/payments", file, { plan_id: String(plan) });

export const channelsQuery = queryOptions({ queryKey: ["admin", "channels"], queryFn: () => apiFetch<Channels>("/api/admin/channels") });
export const setBot = (platform: BotPlatform, token: string) => send<{ username: string }>("PUT", `/api/admin/channels/bots/${platform}`, { token });
export const removeBot = (platform: BotPlatform) => send("DELETE", `/api/admin/channels/bots/${platform}`);
export const setDomain = (host: string) => send<{ verified: boolean }>("PUT", "/api/admin/channels/domain", { host });
export const checkDomain = () => send<{ verified: boolean }>("POST", "/api/admin/channels/domain/check");
export const removeDomain = () => send("DELETE", "/api/admin/channels/domain");

export const checkInvite = (token: string) => send<{ name: string }>("POST", "/api/welcome/check", { token });
export const acceptInvite = (body: { token: string; username: string; password: string }) => send<Me>("POST", "/api/welcome", body);
