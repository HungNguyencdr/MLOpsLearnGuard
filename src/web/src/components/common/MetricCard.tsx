import { Icon } from "./Icon";

export function MetricCard({
  label, value, note, tone, icon,
}: {
  label: string;
  value: string | number;
  note: string;
  tone: "blue" | "amber" | "green";
  icon: string;
}) {
  return <div className="metric-card">
    <div className={`metric-icon ${tone}`}><Icon name={icon} /></div>
    <div><span>{label}</span><strong>{value}</strong><small>{note}</small></div>
  </div>;
}
