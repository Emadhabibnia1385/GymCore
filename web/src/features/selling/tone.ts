import type { StatusTone } from "@nyxon/nasim";
import type { OnlineStatus, SmsStatus } from "./api";

export const ONLINE_TONE: Record<OnlineStatus, StatusTone> = { STARTED: "neutral", VERIFIED: "warning", PAID: "success", FAILED: "neutral", UNKNOWN: "danger" };
export const SMS_TONE: Record<SmsStatus, StatusTone> = { QUEUED: "neutral", SENDING: "neutral", SENT: "info", DELIVERED: "success", FAILED: "danger" };
