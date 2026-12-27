import { queryOptions } from "@tanstack/react-query";
import type { Me } from "@/features/auth";
import type { Gateway, GatewayName } from "@/features/selling";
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
export type PlatformSettings = { trial_days: string; grace_days: string; close_days: string; card_number: string; card_name: string; support: string; sales_open: string; signup_open: string; signup_daily: string };
export type Subscription = {
	standing: Standing; athletes: number; read_only_on: string | null; plans: Plan[]; sales_open: boolean; card_number: string; card_name: string; online: boolean; support: string;
	payments: { id: number; title: string; amount: number; state: string; reason: string | null; date: string }[]; waiting: boolean;
};
export type Channels = { bots: Bot[]; telegram_linked: boolean; own_host: string; domain: Domain | null; point_to: string };

const send = <T = unknown>(method: string, path: string, body?: unknown) => apiFetch<T>(path, { method, body: body === undefined ? undefined : JSON.stringify(body) });

export const PLATFORM = ["platform"];
export const overviewQuery = queryOptions({ queryKey: [...PLATFORM, "overview"], queryFn: () => apiFetch<Overview>("/api/platform/overview") });
export const coachQuery = (id: number) => queryOptions({ queryKey: [...PLATFORM, "coach", id], queryFn: () => apiFetch<CoachView>(`/api/platform/coaches/${id}`) });
export const plansQuery = queryOptions({ queryKey: [...PLATFORM, "plans"], queryFn: () => apiFetch<Plan[]>("/api/platform/plans") });
export const settingsQuery = queryOptions({ queryKey: [...PLATFORM, "settings"], queryFn: () => apiFetch<PlatformSettings>("/api/platform/settings") });

export const addCoach = (body: CoachBody & { trial_days: number | null; lead_id: number | null }) => send<{ id: number; invite: string | null }>("POST", "/api/platform/coaches", body);
export const editCoach = (id: number, body: CoachBody) => send("PUT", `/api/platform/coaches/${id}`, body);
/** build, invite, suspend, resume, gift, payments: what the owner does about one coach. */
export const act = <T = unknown>(id: number, what: string, body?: unknown) => send<T>("POST", `/api/platform/coaches/${id}/${what}`, body);
export const dropDomain = (id: number) => send("DELETE", `/api/platform/coaches/${id}/domain`);
export const savePlan = (id: number | null, body: PlanBody) => send<Plan>(id ? "PUT" : "POST", `/api/platform/plans${id ? `/${id}` : ""}`, body);
export const saveSettings = (body: PlatformSettings) => send<PlatformSettings>("PUT", "/api/platform/settings", body);
export const approvePayment = (id: number) => send("POST", `/api/platform/payments/${id}/approve`);
export const rejectPayment = (id: number, reason: string) => send("POST", `/api/platform/payments/${id}/reject`, { reason });
export const paymentReceiptUrl = (id: number) => `/api/platform/payments/${id}/receipt`;

export const platformGatewayQuery = queryOptions({ queryKey: [...PLATFORM, "gateway"], queryFn: () => apiFetch<Gateway>("/api/platform/gateway") });
export const connectPlatformGateway = (body: { provider: GatewayName; code: string }) => send<Gateway>("PUT", "/api/platform/gateway", body);
export const switchPlatformGateway = (on: boolean) => send<Gateway>("PUT", "/api/platform/gateway/on", { on });
export const disconnectPlatformGateway = () => send<Gateway>("DELETE", "/api/platform/gateway");

export type Stage = "NEW" | "TALKING" | "LOST" | "TRIAL" | "CUSTOMER" | "ENDED";
export type Customer = {
	id: number; coach_id: number | null; name: string; phone: string | null; business: string | null; city: string | null; kind: string | null; size: string | null; source: string; wants: string | null;
	stage: Stage; lost_reason: string | null; follow_up_on: string | null; follow_up: string | null; is_due: boolean; date: string; paid: number; notes: { date: string; actor: string; text: string }[];
};
export type Customers = { rows: Customer[]; kinds: Choice[]; sizes: Choice[]; sources: Choice[] };
export type CustomerBody = About & { name: string; phone: string | null; stage: string; lost_reason: string | null; follow_up_on: string | null };
export const customersQuery = queryOptions({ queryKey: [...PLATFORM, "leads"], queryFn: () => apiFetch<Customers>("/api/platform/leads") });
export const saveCustomer = (id: number | null, body: CustomerBody) => send<{ id: number }>(id ? "PUT" : "POST", `/api/platform/leads${id ? `/${id}` : ""}`, body);
export const noteCustomer = (id: number, text: string) => send("POST", `/api/platform/leads/${id}/notes`, { text });
export const removeCustomer = (id: number) => send("DELETE", `/api/platform/leads/${id}`);

export type Income = {
	months: { key: string; label: string; year: number; income: number; payments: number }[];
	total: number; monthly: number; paying: number; expected: number; tried: number; converted: number; before: number; lost: number;
	renewals: { coach_id: number; name: string; phone: string | null; ends: string; days_left: number; amount: number }[];
};
export const incomeQuery = queryOptions({ queryKey: [...PLATFORM, "income"], queryFn: () => apiFetch<Income>("/api/platform/income") });
/** The numbers on the menu. */
export const platformWaitingQuery = queryOptions({ queryKey: [...PLATFORM, "waiting"], queryFn: () => apiFetch<{ leads: number; payments: number }>("/api/platform/waiting") });

export const subscriptionQuery = queryOptions({ queryKey: ["admin", "subscription"], queryFn: () => apiFetch<Subscription>("/api/admin/subscription") });
export const sendReceipt = (plan: number, file: File) => uploadFile("/api/admin/subscription/payments", file, { plan_id: String(plan) });

export const payPlanOnline = (plan: number) => send<{ url: string }>("POST", "/api/admin/subscription/online", { plan_id: plan });

export const channelsQuery = queryOptions({ queryKey: ["admin", "channels"], queryFn: () => apiFetch<Channels>("/api/admin/channels") });
export const setBot = (platform: BotPlatform, token: string) => send<{ username: string }>("PUT", `/api/admin/channels/bots/${platform}`, { token });
export const removeBot = (platform: BotPlatform) => send("DELETE", `/api/admin/channels/bots/${platform}`);
export const setDomain = (host: string) => send<{ verified: boolean }>("PUT", "/api/admin/channels/domain", { host });
export const checkDomain = () => send<{ verified: boolean }>("POST", "/api/admin/channels/domain/check");
export const removeDomain = () => send("DELETE", "/api/admin/channels/domain");

export type Choice = { id: string; label: string };
export type Offer = { open: boolean; trial_days: number; domain: string; needs_code: boolean; support: string; plans: Plan[]; kinds: Choice[]; sizes: Choice[]; sources: Choice[] };
export const offerQuery = queryOptions({ queryKey: ["start"], queryFn: () => apiFetch<Offer>("/api/start") });
export const sendStartCode = (phone: string) => send("POST", "/api/start/code", { phone });
/** What somebody writes about their gym. */
export type About = { business: string; city: string; kind: string | null; size: string | null; source: string; wants: string };
export const orderPanel = (body: { name: string; phone: string } & About) => send("POST", "/api/start/order", body);
export const signUpCoach = (body: { name: string; slug: string; phone: string; code: string } & About) => send<{ url: string | null }>("POST", "/api/start", body);

export const checkInvite = (token: string) => send<{ name: string }>("POST", "/api/welcome/check", { token });
export const acceptInvite = (body: { token: string; username: string; password: string }) => send<Me>("POST", "/api/welcome", body);
