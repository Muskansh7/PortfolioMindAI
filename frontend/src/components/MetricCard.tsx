import type { LucideIcon } from "lucide-react";

type Props = {
  label: string;
  value: string;
  detail: string;
  icon: LucideIcon;
  tone?: string;
};

export default function MetricCard({
  label,
  value,
  detail,
  icon: Icon,
  tone = "blue"
}: Props) {
  return (
    <div className="metric-card">
      <div className="metric-top">
        <span>{label}</span>

        <span className={`metric-icon ${tone}`}>
          <Icon size={18} />
        </span>
      </div>

      <div className="metric-value">{value}</div>

      <div className="metric-detail">{detail}</div>
    </div>
  );
}