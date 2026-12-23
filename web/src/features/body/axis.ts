/** Even gridlines around the values, starting on a round number under the smallest one. */
export function axis(min: number, max: number): number[] {
	const step = [1, 2, 5, 10, 20, 50, 100].find((one) => one * 4 >= max - min) ?? 100;
	const from = Math.max(0, Math.ceil(min / step) - 1) * step;
	return Array.from({ length: Math.ceil((max - from) / step) + 1 }, (_, index) => from + index * step);
}
