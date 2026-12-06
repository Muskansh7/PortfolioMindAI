import type { ReactNode } from "react";

type Props = {
  children: ReactNode;
  tone?: "green" | "amber" | "red" | "blue" | "gray";
};

export default function Badge({
  children,
  tone = "gray"
}: Props) {
  return (
    <span className={`badge badge-${tone}`}>
      <span className="badge-dot" />
      {children}
    </span>
  );
}