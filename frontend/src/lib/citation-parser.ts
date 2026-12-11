export interface Citation { chunkId: number; raw: string }
export type CitationSegment = { type: 'text'; content: string } | { type: 'citation'; content: Citation };

export function parseTextWithCitations(text: string): CitationSegment[] {
  const result: CitationSegment[] = [];
  const pattern = /\[(?:citation:)?(\d+)\]/g;
  let start = 0;
  for (const match of text.matchAll(pattern)) {
    const index = match.index ?? 0;
    if (index > start) result.push({ type: 'text', content: text.slice(start, index) });
    const id = Number(match[1]);
    if (Number.isSafeInteger(id)) result.push({ type: 'citation', content: { chunkId: id, raw: match[0] } });
    else result.push({ type: 'text', content: match[0] });
    start = index + match[0].length;
  }
  if (start < text.length) result.push({ type: 'text', content: text.slice(start) });
  return result;
}
