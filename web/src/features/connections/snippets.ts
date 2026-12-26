import { fill, t } from "@/strings";

/** Stands where the key goes until one is made. */
export const PLACEHOLDER = "GYMCORE_KEY";
export const TOOLS = ["prompt", "claude", "codex", "other", "rest"] as const;
export type Tool = (typeof TOOLS)[number];

/** What to paste to connect one tool. */
export function snippet(tool: Tool, url: string, key: string): string {
	const mcp = `${url}/api/mcp`;
	const bearer = `Bearer ${key}`;
	switch (tool) {
		case "prompt":
			return fill(t.connections.prompt, { url, key });
		case "claude":
			return `claude mcp add --scope user --transport http gymcore ${mcp} --header "Authorization: ${bearer}"`;
		case "codex":
			return `[mcp_servers.gymcore]\nurl = "${mcp}"\nhttp_headers = { Authorization = "${bearer}" }`;
		case "other":
			return JSON.stringify({ mcpServers: { gymcore: { url: mcp, headers: { Authorization: bearer } } } }, null, 2);
		case "rest":
			return `curl -H "Authorization: ${bearer}" "${url}/api/admin/students"`;
	}
}
