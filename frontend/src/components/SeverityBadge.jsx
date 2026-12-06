import Badge from "./Badge";

const TONES = {
  low: "success",
  medium: "warning",
  high: "danger",
  critical: "dangerSolid",
};

export default function SeverityBadge({ severity }) {
  if (!severity) return null;
  // Unknown severities from the API stay visible instead of silently vanishing.
  return (
    <Badge
      tone={TONES[severity] ?? "neutral"}
      dot={severity === "critical"}
      className="capitalize"
    >
      {severity}
    </Badge>
  );
}
