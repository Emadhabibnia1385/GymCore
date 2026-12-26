export type Outcome = { income: number; net: number; even: number };

/** A month after prices move by `price` percent and `leave` percent of the students go.
 *  `even` is how many percent may go before income falls under today's. Expenses stay as they are. */
export function simulate(base: { income: number; expenses: number }, price: number, leave: number): Outcome {
	const factor = Math.max(1 + price / 100, 0);
	const stay = 1 - Math.min(Math.max(leave, 0), 100) / 100;
	const income = Math.round(base.income * factor * stay);
	const even = price > 0 ? Math.floor((100 * price) / (100 + price)) : 0;
	return { income, net: income - base.expenses, even };
}
