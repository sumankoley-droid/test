import { formatDate } from "@/lib/format";
import type { ProgressPoint } from "@/types/exams";

const WIDTH = 640;
const HEIGHT = 240;
const PAD = { top: 16, right: 16, bottom: 36, left: 40 };

/** Score percentage per test over time, as an inline SVG line chart (6.3). */
export function ProgressChart({ points }: { points: ProgressPoint[] }) {
  const plotWidth = WIDTH - PAD.left - PAD.right;
  const plotHeight = HEIGHT - PAD.top - PAD.bottom;
  const x = (i: number) => PAD.left + (points.length === 1 ? plotWidth / 2 : (i / (points.length - 1)) * plotWidth);
  const y = (percent: number) => PAD.top + plotHeight - (Math.max(0, Math.min(100, percent)) / 100) * plotHeight;
  const line = points.map((p, i) => `${x(i)},${y(p.percentage)}`).join(" ");
  const labelEvery = Math.max(1, Math.ceil(points.length / 6));

  return (
    <svg
      viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
      className="h-auto w-full"
      role="img"
      aria-label={`Score over time: ${points.map((p) => `${p.title} ${p.percentage}%`).join(", ")}`}
    >
      {[0, 25, 50, 75, 100].map((tick) => (
        <g key={tick}>
          <line x1={PAD.left} x2={WIDTH - PAD.right} y1={y(tick)} y2={y(tick)} stroke="#e2e8f0" />
          <text x={PAD.left - 8} y={y(tick) + 4} textAnchor="end" fontSize="11" fill="#64748b">
            {tick}%
          </text>
        </g>
      ))}
      <polyline points={line} fill="none" stroke="#2557d6" strokeWidth="2" />
      {points.map((p, i) => (
        <g key={p.exam_id}>
          <circle cx={x(i)} cy={y(p.percentage)} r="5" fill={p.passed ? "#059669" : "#dc2626"}>
            <title>
              {p.title}: {p.percentage}% ({p.passed ? "passed" : "not passed"})
            </title>
          </circle>
          {i % labelEvery === 0 && (
            <text x={x(i)} y={HEIGHT - 12} textAnchor="middle" fontSize="11" fill="#64748b">
              {formatDate(p.date)}
            </text>
          )}
        </g>
      ))}
    </svg>
  );
}
