import { cn } from "@/lib/utils";

/**
 * A table stimulus (truth table, DP table, cache trace, routing table, relation): a plain HTML
 * table with a header row. Wide tables scroll sideways inside their frame, never the page.
 */
export function TableStimulus({
  columns,
  rows,
  alt,
  caption,
  className,
}: {
  columns: readonly string[];
  rows: readonly (readonly string[])[];
  alt: string;
  caption?: string;
  className?: string;
}) {
  return (
    <figure className={cn("min-w-0", className)} data-testid="table-stimulus">
      <div className="overflow-x-auto rounded-lg border border-border/70">
        <table className="w-full border-collapse text-sm" aria-label={alt}>
          {caption ? (
            <caption className="caption-bottom border-border/70 border-t px-3 py-2 text-left text-muted-foreground text-sm">
              {caption}
            </caption>
          ) : null}
          <thead className="bg-muted/60">
            <tr>
              {columns.map((column, index) => (
                <th
                  // biome-ignore lint/suspicious/noArrayIndexKey: headers may repeat; position is the identity
                  key={index}
                  scope="col"
                  className="whitespace-nowrap border-border/70 border-b px-3 py-2 text-left font-medium text-foreground"
                >
                  {column}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, rowIndex) => (
              <tr
                // biome-ignore lint/suspicious/noArrayIndexKey: rows may repeat; position is the identity
                key={rowIndex}
                className="border-border/50 border-b last:border-0 even:bg-muted/20"
              >
                {row.map((cell, cellIndex) => (
                  <td
                    // biome-ignore lint/suspicious/noArrayIndexKey: cells may repeat; position is the identity
                    key={cellIndex}
                    className="whitespace-nowrap px-3 py-1.5 font-mono text-[13px] text-foreground"
                  >
                    {cell}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </figure>
  );
}
