type Display = { original: string; english: string; originalText?: string };
export function verseDisplay(id: string): Partial<Display> | undefined;
export function citedVerseDisplay(reference: string): (Display & { reference: string; samuel: boolean })[];
