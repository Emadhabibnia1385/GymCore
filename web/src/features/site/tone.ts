import type { StatusTone } from "@nyxon/nasim";
import type { OrderStatus } from "./api";

export const ORDER_TONE: Record<OrderStatus, StatusTone> = { FREE: "neutral", PENDING: "warning", RECEIPT_SENT: "info", APPROVED: "success", REJECTED: "danger", CANCELLED: "neutral" };
