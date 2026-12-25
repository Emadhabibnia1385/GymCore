/** Arabic letters and half-spaces must not hide a name from the search. */
export const sameText = (text: string) => text.replaceAll("ي", "ی").replaceAll("ك", "ک").replace(/[\s\u200c]+/g, "").toLowerCase();

/**
 * The best few of a long list: names that begin with the words come first, shorter ones before longer.
 * A picker draws, and downloads the picture of, every row it is given, so it must never get them all.
 */
export function bestMatches<Row>(rows: readonly Row[], text: string, nameOf: (row: Row) => string, limit = 30): Row[] {
	const wanted = sameText(text);
	return rows
		.map((row) => ({ row, name: sameText(nameOf(row)) }))
		.filter(({ name }) => name.includes(wanted))
		.sort((a, b) => Number(b.name.startsWith(wanted)) - Number(a.name.startsWith(wanted)) || a.name.length - b.name.length)
		.slice(0, limit)
		.map(({ row }) => row);
}
