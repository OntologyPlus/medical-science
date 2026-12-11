import type { ReactNode } from 'react';
import Markdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import remarkMath from 'remark-math';
import rehypeKatex from 'rehype-katex';
import type { Root, PhrasingContent } from 'mdast';
import { parseTextWithCitations } from '../lib/citation-parser';
import 'katex/dist/katex.min.css';

const marker = '#aikg-citation-';

export default function ChatMarkdown({ text, renderCitation }: {
  text: string;
  renderCitation?: (id: number, raw: string) => ReactNode;
}) {
  return <div className="markdown-body">
    <Markdown remarkPlugins={renderCitation ? [remarkGfm, remarkMath, remarkCitations] : [remarkGfm, remarkMath]}
      rehypePlugins={[rehypeKatex]}
      components={{
        a: ({ href, children }) => href?.startsWith(marker) && renderCitation
          ? renderCitation(Number(href.slice(marker.length)), String(children))
          : <a href={href} rel="noreferrer">{children}</a>,
        table: ({ children }) => <div className="aikg-markdown-table"><table>{children}</table></div>,
      }}>{text}</Markdown>
  </div>;
}

function remarkCitations() {
  return (tree: Root) => {
    function visit(node: Root | Root['children'][number] | PhrasingContent) {
      if (!('children' in node) || node.type === 'link' || node.type === 'linkReference') return;
      const children = node.children as (Root['children'][number] | PhrasingContent)[];
      for (let i = children.length - 1; i >= 0; i--) {
        const child = children[i];
        if (child.type !== 'text') {
          visit(child);
          continue;
        }
        const segments = parseTextWithCitations(child.value);
        if (!segments.some(segment => segment.type === 'citation')) continue;
        children.splice(i, 1, ...segments.map((segment): PhrasingContent => segment.type === 'text'
          ? { type: 'text', value: segment.content }
          : { type: 'link', url: marker + segment.content.chunkId, children: [{ type: 'text', value: segment.content.raw }] }));
      }
    }
    visit(tree);
  };
}
