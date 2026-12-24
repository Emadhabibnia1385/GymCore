import type { ReactNode } from "react";

/** Its children glide in whenever `id` changes: a page, or the part under a row of tabs. */
export function Appear({ id, className = "", children }: { id: string; className?: string; children: ReactNode }) {
	return <div key={id} className={`motion-safe:animate-appear ${className}`}>{children}</div>;
}
