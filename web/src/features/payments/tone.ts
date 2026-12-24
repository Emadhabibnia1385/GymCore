import type { StatusTone } from "@nyxon/nasim";
import type { ReceiptStatus } from "./api";

export const RECEIPT_TONE: Record<ReceiptStatus, StatusTone> = { WAITING: "warning", APPROVED: "success", REJECTED: "danger" };
