/** Save a file of ours to the device, without leaving the page. */
export function download(url: string): void {
	const link = document.createElement("a");
	link.href = url;
	link.download = ""; // the server names it
	document.body.append(link);
	link.click();
	link.remove();
}
