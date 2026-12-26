export type OrderSearch = { product?: number; code?: string };

/** What a sales link may carry to the order form: a product and a discount code. The router reads
 *  a code of digits as a number, so both are turned back to what they are. */
export function orderSearch(raw: Record<string, unknown>): OrderSearch {
	const code = String(raw.code ?? "").trim();
	const product = Number(raw.product);
	return {
		...(Number.isInteger(product) && product > 0 ? { product } : {}),
		...(/^[\w-]{3,40}$/.test(code) ? { code } : {}),
	};
}
