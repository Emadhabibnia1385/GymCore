/** Pictures are made small here, before they leave the phone; a video becomes a few still pictures. */
export const MOST_PHOTOS = 6;
const SIDE = 1280;
const PATIENCE = 15_000;

function draw(source: CanvasImageSource, width: number, height: number): Promise<Blob> {
	const scale = Math.min(1, SIDE / Math.max(width, height));
	const canvas = document.createElement("canvas");
	canvas.width = Math.max(1, Math.round(width * scale));
	canvas.height = Math.max(1, Math.round(height * scale));
	const context = canvas.getContext("2d");
	if (!context || !width || !height) throw new Error("no picture");
	context.drawImage(source, 0, 0, canvas.width, canvas.height);
	return new Promise((resolve, reject) => canvas.toBlob((blob) => (blob ? resolve(blob) : reject(new Error("no picture"))), "image/jpeg", 0.85));
}

/** Middles of equal parts, so neither the first black frame nor the hand that stops the camera is taken. */
export const moments = (seconds: number, count: number): number[] => Array.from({ length: count }, (_, i) => (seconds * (i + 0.5)) / count);

function once(target: HTMLVideoElement, event: string, start: () => void): Promise<void> {
	return new Promise((resolve, reject) => {
		const timer = setTimeout(() => reject(new Error(event)), PATIENCE);
		const settle = (done: () => void) => () => { clearTimeout(timer); done(); };
		target.addEventListener(event, settle(resolve), { once: true });
		target.addEventListener("error", settle(() => reject(new Error("video"))), { once: true });
		start();
	});
}

async function stills(file: File, count: number): Promise<Blob[]> {
	const address = URL.createObjectURL(file);
	const video = document.createElement("video");
	video.muted = true;
	video.playsInline = true;
	video.preload = "auto";
	try {
		await once(video, "loadeddata", () => { video.src = address; video.load(); });
		const length = Number.isFinite(video.duration) ? video.duration : 0;
		const taken: Blob[] = [];
		for (const at of length ? moments(length, count) : [0]) {
			if (at) await once(video, "seeked", () => { video.currentTime = at; });
			taken.push(await draw(video, video.videoWidth, video.videoHeight));
		}
		return taken;
	} finally {
		video.removeAttribute("src");
		video.load();
		URL.revokeObjectURL(address);
	}
}

/** What was chosen, as small JPEGs: a photo is one, a video up to `room`. */
export async function toPhotos(files: File[], room: number): Promise<Blob[]> {
	const photos: Blob[] = [];
	for (const file of files) {
		if (photos.length >= room) break;
		if (file.type.startsWith("video/")) {
			photos.push(...(await stills(file, Math.min(4, room - photos.length))));
			continue;
		}
		const image = await createImageBitmap(file, { imageOrientation: "from-image" });
		photos.push(await draw(image, image.width, image.height));
		image.close();
	}
	return photos;
}
