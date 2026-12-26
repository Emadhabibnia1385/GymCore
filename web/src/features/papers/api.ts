import { queryOptions } from "@tanstack/react-query";
import { apiFetch } from "@/shared/api";

export type Question = { code: string; text: string };
export type Health = { id: number; date: string | null; old: boolean; yes: Question[]; details: string | null; injuries: string | null; medicines: string | null; emergency_name: string | null; emergency_phone: string | null; review: string | null };
export type MyHealth = { questions: Question[]; waiting: boolean; latest: Health | null };
export type HealthBody = { yes: string[]; details: string | null; injuries: string | null; medicines: string | null; emergency_name: string | null; emergency_phone: string | null };
export type Waiting = { person_id: number; student: string; title: string };
export type Template = { id: number; title: string; body: string };
export type Templates = { rows: Template[]; sample: { title: string; body: string }; marks: string };
export type ContractRow = { id: number; title: string; status: "WAITING" | "SIGNED" | "CANCELLED"; date: string; signed: string | null };
export type Contract = ContractRow & { body: string; seal: string | null };
type Done = { message: string };

const A = "/api/admin";
const M = "/api/me";
const send = <T>(method: string, path: string, body?: unknown) => apiFetch<T>(path, { method, body: body === undefined ? undefined : JSON.stringify(body) });

export const myHealthQuery = queryOptions({ queryKey: ["me", "health"], queryFn: () => apiFetch<MyHealth>(`${M}/health`) });
export const answerHealth = (body: HealthBody) => send<MyHealth>("POST", `${M}/health`, body);
export const myContractsQuery = queryOptions({ queryKey: ["me", "contracts"], queryFn: () => apiFetch<ContractRow[]>(`${M}/contracts`) });
export const myContractQuery = (id: number) => queryOptions({ queryKey: ["me", "contracts", id], queryFn: () => apiFetch<Contract>(`${M}/contracts/${id}`) });
export const signContract = (id: number, name: string) => send<Contract>("POST", `${M}/contracts/${id}/sign`, { name, agree: true });
export const myContractPdf = (id: number) => `${M}/contracts/${id}/pdf`;

export const boardQuery = queryOptions({ queryKey: ["admin", "papers", "board"], queryFn: () => apiFetch<{ to_review: Waiting[]; unanswered: Waiting[] }>(`${A}/health`) });
export const healthOfQuery = (person: number) => queryOptions({ queryKey: ["admin", "papers", "health", person], queryFn: () => apiFetch<Health[]>(`${A}/health/students/${person}`) });
export const askHealth = (person: number) => send<Done>("POST", `${A}/health/students/${person}`);
export const reviewHealth = (form: number, text: string) => send<Done>("POST", `${A}/health/${form}/review`, { text });
export const templatesQuery = queryOptions({ queryKey: ["admin", "papers", "templates"], queryFn: () => apiFetch<Templates>(`${A}/contract-templates`) });
export const saveTemplate = (id: number | null, body: { title: string; body: string }) => (id === null ? send<Templates>("POST", `${A}/contract-templates`, body) : send<Templates>("PUT", `${A}/contract-templates/${id}`, body));
export const removeTemplate = (id: number) => send<Done>("DELETE", `${A}/contract-templates/${id}`);
export const unsignedQuery = queryOptions({ queryKey: ["admin", "papers", "unsigned"], queryFn: () => apiFetch<Waiting[]>(`${A}/contracts`) });
export const contractsOfQuery = (person: number) => queryOptions({ queryKey: ["admin", "papers", "contracts", person], queryFn: () => apiFetch<ContractRow[]>(`${A}/students/${person}/contracts`) });
export const sendContract = (person: number, template: number) => send<Contract>("POST", `${A}/students/${person}/contracts`, { template_id: template });
export const cancelContract = (id: number) => send<Done>("POST", `${A}/contracts/${id}/cancel`);
export const contractPdf = (id: number) => `${A}/contracts/${id}/pdf`;
