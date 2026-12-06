import type { ReactNode } from "react";

type Column<T> = {
  key: keyof T | string;
  title: string;
  render?: (row: T) => ReactNode;
};

type Props<T> = {
  columns: Column<T>[];
  rows: T[];
  rowKey: keyof T;
};

export default function DataTable<T extends object>({
  columns,
  rows,
  rowKey
}: Props<T>) {
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            {columns.map((column) => (
              <th key={String(column.key)}>
                {column.title}
              </th>
            ))}
          </tr>
        </thead>

        <tbody>
          {rows.map((row) => (
            <tr key={String(row[rowKey])}>
              {columns.map((column) => (
                <td key={String(column.key)}>
                  {column.render
                    ? column.render(row)
                    : String(
                        (row as Record<string, unknown>)[
                          String(column.key)
                        ] ?? "—"
                      )}
                </td>
              ))}
            </tr>
          ))}

          {rows.length === 0 && (
            <tr>
              <td
                colSpan={columns.length}
                className="empty-cell"
              >
                No records available.
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}