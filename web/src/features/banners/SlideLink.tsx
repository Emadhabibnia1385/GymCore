import { useRouter } from "@tanstack/react-router";
import type { MouseEvent, ReactNode } from "react";

/** A slide's address: a page of the panel opens in place, any other in a tab of its own. */
export function SlideLink({ link, className, children }: { link: string; className: string; children: ReactNode }) {
	const router = useRouter();
	if (!link.startsWith("/")) return <a href={link} target="_blank" rel="noopener noreferrer" className={className}>{children}</a>;
	const open = (event: MouseEvent) => {
		if (event.metaKey || event.ctrlKey || event.shiftKey) return;
		event.preventDefault();
		router.history.push(link);
	};
	return <a href={link} onClick={open} className={className}>{children}</a>;
}
