import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

/**
 * A markdown tutorial block. react-markdown builds React elements and drops raw html
 * (`skipHtml`); images are not rendered, so a block never loads anything from the network.
 * GFM adds tables, which the recipe drafter is told markdown blocks can show.
 */
export function MarkdownBlock({ markdown }: { markdown: string }) {
  return (
    <div className="space-y-2 text-sm leading-relaxed [&_code]:rounded [&_code]:bg-muted [&_code]:px-1 [&_code]:font-mono [&_pre]:overflow-x-auto [&_pre]:rounded-md [&_pre]:border [&_pre]:bg-muted/40 [&_pre]:p-3 [&_pre_code]:bg-transparent [&_pre_code]:p-0 [&_table]:border-collapse [&_td]:border [&_td]:px-2 [&_td]:py-1 [&_th]:border [&_th]:px-2 [&_th]:py-1 [&_th]:text-left">
      <ReactMarkdown skipHtml disallowedElements={["img"]} remarkPlugins={[remarkGfm]}>
        {markdown}
      </ReactMarkdown>
    </div>
  );
}
