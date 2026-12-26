import { queryOptions } from "@tanstack/react-query";
import { apiFetch } from "@/shared/api";
import { uploadFile } from "@/shared/upload";

const send = <T>(method: string, path: string, body?: unknown) => apiFetch<T>(path, { method, body: body === undefined ? undefined : JSON.stringify(body) });

export type GatewayName = "zarinpal" | "zibal";
export type OnlineStatus = "STARTED" | "VERIFIED" | "PAID" | "FAILED" | "UNKNOWN";
export type Gateway = { provider: GatewayName | ""; code_end: string; on: boolean; has_address: boolean };
export type OnlineRow = {
	id: number; person_id: number; name: string; title: string; amount: number; date: string; status: OnlineStatus; status_label: string;
	gateway: string; reference: string | null; authority: string | null; warning: string | null;
};

export const gatewayQuery = queryOptions({ queryKey: ["admin", "gateway"], queryFn: () => apiFetch<Gateway>("/api/admin/gateway") });
export const onlinePaymentsQuery = queryOptions({ queryKey: ["admin", "online-payments"], queryFn: () => apiFetch<OnlineRow[]>("/api/admin/online-payments") });
export const connectGateway = (body: { provider: GatewayName; code: string }) => send<Gateway>("PUT", "/api/admin/gateway", body);
export const switchGateway = (on: boolean) => send<Gateway>("PUT", "/api/admin/gateway/on", { on });
export const disconnectGateway = () => send<Gateway>("DELETE", "/api/admin/gateway");
export const askGateway = (id: number) => send<OnlineRow>("POST", `/api/admin/online-payments/${id}/check`);

export type PayFor = { purpose: "COURSE" | "NEXT" | "ORDER"; id: number };
export type PayResult = { status: OnlineStatus; amount: number; reference: string | null; gateway: string };
export const startPayment = (body: PayFor) => send<{ url: string }>("POST", "/api/me/payments/online", body);
export const payResultQuery = (token: string) => queryOptions({
	queryKey: ["pay", token],
	queryFn: () => apiFetch<PayResult>(`/api/pay/${encodeURIComponent(token)}`),
	// The bank's word may come a little later; stop asking once it is known.
	refetchInterval: ({ state }) => (state.data && ["STARTED", "VERIFIED"].includes(state.data.status) ? 5000 : false),
});

export type SmsName = "kavenegar" | "smsir";
export type SmsStatus = "QUEUED" | "SENDING" | "SENT" | "DELIVERED" | "FAILED";
export type SmsRow = { id: number; person_id: number; name: string; text: string; parts: number; date: string; status: SmsStatus; status_label: string; error: string | null };
export type Sms = { provider: SmsName | ""; key_end: string; line: string; on: boolean; daily: number; today: number; problem: string | null; rows: SmsRow[] };
export const smsQuery = queryOptions({ queryKey: ["admin", "sms"], queryFn: () => apiFetch<Sms>("/api/admin/sms") });
export const connectSms = (body: { provider: SmsName; key: string; line: string }) => send<{ message: string }>("PUT", "/api/admin/sms", body);
export const switchSms = (body: { on: boolean; daily: number }) => send<Sms>("PUT", "/api/admin/sms/on", body);
export const testSms = (phone: string) => send<{ message: string }>("POST", "/api/admin/sms/test", { phone });
export const disconnectSms = () => send<Sms>("DELETE", "/api/admin/sms");

export type SmsChoice = { available: boolean; on: boolean };
export const smsChoiceQuery = queryOptions({ queryKey: ["me", "sms"], queryFn: () => apiFetch<SmsChoice>("/api/me/sms") });
export const saveSmsChoice = (on: boolean) => send<SmsChoice>("PUT", "/api/me/sms", { on });

export type Trigger = "WELCOME" | "ORDER" | "ENDED";
export type Step = { id: string | null; day: number; text: string; preview: string };
export type Sequence = { trigger: Trigger; title: string; hint: string; active: boolean; since: string | null; sent: number; steps: Step[] };
export const sequencesQuery = queryOptions({ queryKey: ["admin", "sequences"], queryFn: () => apiFetch<Sequence[]>("/api/admin/sequences") });
export const saveSequence = (trigger: Trigger, steps: Pick<Step, "id" | "day" | "text">[]) => send<Sequence>("PUT", `/api/admin/sequences/${trigger}`, { steps });
export const switchSequence = (trigger: Trigger, on: boolean) => send<Sequence>("PUT", `/api/admin/sequences/${trigger}/on`, { on });

export type Template = { id: number; title: string; note: string | null; days: { title: string; items: number; exercises: string[] }[] };
export const templatesQuery = queryOptions({ queryKey: ["admin", "templates"], queryFn: () => apiFetch<Template[]>("/api/admin/program-templates") });
export const saveTemplate = (body: { workout_id: number; title: string; note: string }) => send<Template>("POST", "/api/admin/program-templates", body);
export const addTemplateDay = (id: number, workout: number) => send<Template>("POST", `/api/admin/program-templates/${id}/days`, { workout_id: workout });
export const removeTemplateDay = (id: number, index: number) => send<Template>("DELETE", `/api/admin/program-templates/${id}/days/${index}`);
export const editTemplate = (id: number, body: { title: string; note: string }) => send<Template>("PATCH", `/api/admin/program-templates/${id}`, body);
export const deleteTemplate = (id: number) => send<{ message: string }>("DELETE", `/api/admin/program-templates/${id}`);
export const applyTemplate = (id: number, person: number) => send<{ message: string; workout_ids: number[] }>("POST", `/api/admin/program-templates/${id}/use`, { person_id: person });
export const addSamples = () => send<Template[]>("POST", "/api/admin/program-templates/samples");

export type Sample = { id: number; name: string; caption: string; days: number; weight_before: number | null; weight_after: number | null; photos: boolean };
export type SampleRow = Sample & { person_id: number; person: string; approved: boolean };
export type Review = { name: string; text: string };
export type CoachPage = { headline: string; about: string; points: string[]; picture: number; products: { id: number; title: string; price: number; description: string | null }[]; reviews: Review[]; samples: Sample[] };
export type CoachPageSetup = Pick<CoachPage, "headline" | "about" | "points" | "picture"> & { on: boolean; link: string | null; products: number; reviews: (Review & { id: number; person_id: number; person: string; date: string; shown: boolean })[]; samples: SampleRow[] };
export type MyPage = { link: string | null; can_review: boolean; review: Review | null; review_shown: boolean; samples: SampleRow[] };
/** Who is looking decides the address; each one's server side checks what they may see. */
export type PageBase = "/api/coach-page" | "/api/admin/coach-page" | "/api/me/coach-page";
export const sampleUrl = (base: PageBase, id: number, side: "before" | "after") => `${base}/samples/${id}/${side}`;
export const pictureUrl = (base: PageBase, version: number) => `${base}/picture?v=${version}`;

const setup = "/api/admin/coach-page";
export const coachPageQuery = queryOptions({ queryKey: ["coach-page"], queryFn: () => apiFetch<CoachPage>("/api/coach-page"), retry: false });
export const coachPageSetupQuery = queryOptions({ queryKey: ["admin", "coach-page"], queryFn: () => apiFetch<CoachPageSetup>(setup) });
export const saveCoachPage = (body: Pick<CoachPage, "headline" | "about" | "points">) => send<CoachPageSetup>("PUT", setup, body);
export const switchCoachPage = (on: boolean) => send<CoachPageSetup>("PUT", `${setup}/on`, { on });
export const setCoachPicture = (file: File) => uploadFile<CoachPageSetup>(`${setup}/picture`, file);
export const removeCoachPicture = () => send<CoachPageSetup>("DELETE", `${setup}/picture`);
export const showReview = (id: number, on: boolean) => send<CoachPageSetup>("PUT", `${setup}/reviews/${id}`, { on });
export const askSample = (body: { before_id: number; after_id: number; caption: string; slot: number | null; weights: boolean }) => send<CoachPageSetup>("POST", `${setup}/samples`, body);
export const deleteSample = (id: number) => send<CoachPageSetup>("DELETE", `${setup}/samples/${id}`);

export const myPageQuery = queryOptions({ queryKey: ["me", "coach-page"], queryFn: () => apiFetch<MyPage>("/api/me/coach-page") });
export const saveMyReview = (body: Review & { agree: boolean }) => send<MyPage>("PUT", "/api/me/coach-page/review", body);
export const deleteMyReview = () => send<MyPage>("DELETE", "/api/me/coach-page/review");
export const approveSample = (id: number, body: { name: string; agree: boolean }) => send<MyPage>("PUT", `/api/me/coach-page/samples/${id}`, body);
export const withdrawSample = (id: number) => send<MyPage>("DELETE", `/api/me/coach-page/samples/${id}`);
