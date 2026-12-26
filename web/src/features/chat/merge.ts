/** Older pages under the newest one: each message once, in its latest state, in order. */
export function mergeMessages<T extends { id: number }>(older: readonly T[], newest: readonly T[]): T[] {
	const all = new Map(older.map((message) => [message.id, message]));
	for (const message of newest) all.set(message.id, message);
	return [...all.values()].sort((a, b) => a.id - b.id);
}
