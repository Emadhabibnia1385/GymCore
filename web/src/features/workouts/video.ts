// The same search as the PDF's (VIDEO_SEARCH and VIDEO_QUERY in app/copy/workouts_texts.py).
/** A YouTube search for the movement: unlike a chosen video, it never goes missing. */
export const videoUrl = (name: string) =>
	`https://www.youtube.com/results?${new URLSearchParams({ search_query: `${name.trim()} exercise` })}`;
