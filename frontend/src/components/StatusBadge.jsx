import Badge from "./Badge";

const TONES = {
  scheduled: "neutral",
  boarding: "accent",
  departed: "accent",
  arrived: "success",
  delayed: "warning",
  cancelled: "danger",
};

export default function StatusBadge({ status }) {
  return (
    <Badge tone={TONES[status] ?? "neutral"} className="capitalize">
      {status}
    </Badge>
  );
}
