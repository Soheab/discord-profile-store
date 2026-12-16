import { Button, InlineNotice, Stack, Text } from "@discord-mana/components";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { api } from "../api/client.ts";
import { keys, useSession } from "../api/hooks.ts";
import type { DailyMetric, EventCount } from "../api/schema.ts";
import { ErrorNotice, Loading, Page, Section } from "../components/ui.tsx";

const WINDOWS = [7, 30, 90, 365] as const;

type ChartMetric = "active_users" | "new_users" | "snapshots" | "applies";

const CHART_METRICS: { key: ChartMetric; label: string; color: string }[] = [
  { key: "active_users", label: "Active users", color: "var(--brand-500, #5865f2)" },
  { key: "new_users", label: "New users", color: "var(--status-positive, #23a55a)" },
  { key: "snapshots", label: "Snapshots", color: "var(--status-warning, #f0b232)" },
  { key: "applies", label: "Applies", color: "#eb459e" },
];

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  const units = ["KB", "MB", "GB"];
  let value = bytes / 1024;
  let unit = 0;
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024;
    unit += 1;
  }
  return `${value.toFixed(value >= 100 ? 0 : 1)} ${units[unit]}`;
}

function formatEventName(name: string): string {
  return name.replace(/_/g, " ");
}

function formatShortDate(iso: string): string {
  const [, m, d] = iso.split("-");
  return m && d ? `${m}/${d}` : iso;
}

export function AdminPage() {
  const session = useSession();
  const isAdmin = session.data?.features.admin === true;
  const [days, setDays] = useState<number>(30);
  const [chartMetric, setChartMetric] = useState<ChartMetric>("active_users");

  const metrics = useQuery({
    queryKey: keys.analytics(days),
    queryFn: () => api.analytics(days),
    enabled: isAdmin,
  });

  if (!isAdmin) {
    return (
      <Page title="Analytics">
        <InlineNotice type="critical" message="Administrator access required." />
      </Page>
    );
  }

  const data = metrics.data;
  const activeSeries = CHART_METRICS.find((m) => m.key === chartMetric) ?? {
    key: "active_users" as const,
    label: "Active users",
    color: "var(--brand-500, #5865f2)",
  };
  const totalApplyAttempts = data ? data.applies + data.apply_failures : 0;
  const applySuccessRate =
    totalApplyAttempts > 0 && data ? `${Math.round((data.applies / totalApplyAttempts) * 100)}%` : "N/A";

  return (
    <Page
      title="Analytics"
      actions={
        <Stack direction="horizontal" gap={8} wrap>
          {WINDOWS.map((windowDays) => (
            <Button
              key={windowDays}
              variant={days === windowDays ? "primary" : "secondary"}
              size="sm"
              text={`${windowDays}d`}
              onClick={() => setDays(windowDays)}
            />
          ))}
        </Stack>
      }
    >
      {metrics.isPending ? (
        <Loading />
      ) : metrics.isError ? (
        <ErrorNotice error={metrics.error} onRetry={() => void metrics.refetch()} />
      ) : (
        <>
          <Section title={`Activity (last ${metrics.data.days} days)`}>
            <div className="stat-grid">
              <Stat label="New users" value={metrics.data.new_users} />
              <Stat label="Active users" value={metrics.data.active_users} />
              <Stat label="Global snapshots" value={metrics.data.global_snapshots} />
              <Stat label="Server snapshots" value={metrics.data.server_snapshots} />
              <Stat label="Applies" value={metrics.data.applies} />
              <Stat label="Apply failures" value={metrics.data.apply_failures} />
              <Stat label="Apply success rate" value={applySuccessRate} />
            </div>
          </Section>

          <Section title="Overview (all time)">
            <div className="stat-grid">
              <Stat label="Total users" value={metrics.data.total_users} />
              <Stat
                label="Connected tokens"
                value={metrics.data.users_with_token}
                hint={`${metrics.data.valid_tokens} valid`}
              />
              <Stat label="Active sessions" value={metrics.data.active_sessions} />
              <Stat label="Users with 1st snapshot" value={metrics.data.first_snapshot_users} />
              <Stat label="Users with 2+ snapshots" value={metrics.data.second_snapshot_users} />
              <Stat label="Stored global snapshots" value={metrics.data.stored_global_snapshots} />
              <Stat label="Stored server layouts" value={metrics.data.stored_server_snapshots} />
              <Stat label="Image storage" value={formatBytes(metrics.data.storage_bytes)} />
            </div>
          </Section>

          <Section title="Daily activity">
            <Stack direction="horizontal" gap={6} wrap>
              {CHART_METRICS.map((item) => (
                <Button
                  key={item.key}
                  size="sm"
                  variant={chartMetric === item.key ? "primary" : "secondary"}
                  text={item.label}
                  onClick={() => setChartMetric(item.key)}
                />
              ))}
            </Stack>
            <DailyChart daily={metrics.data.daily} metric={activeSeries} />
          </Section>

          <Section title={`Event breakdown (last ${metrics.data.days} days)`} collapsible>
            <EventBreakdown events={metrics.data.event_counts} />
          </Section>
        </>
      )}
    </Page>
  );
}

function Stat({ label, value, hint }: { label: string; value: number | string; hint?: string }) {
  return (
    <div className="stat-card">
      <Text variant="body-xs/medium" color="text-muted">
        {label}
      </Text>
      <Text variant="heading-xl/semibold">{value}</Text>
      {hint && (
        <Text variant="body-xs/normal" color="text-muted">
          {hint}
        </Text>
      )}
    </div>
  );
}

function DailyChart({
  daily,
  metric,
}: {
  daily: DailyMetric[];
  metric: { key: ChartMetric; label: string; color: string };
}) {
  const [hovered, setHovered] = useState<number | null>(null);
  const values = daily.map((d) => d[metric.key]);
  const max = Math.max(1, ...values);
  const total = values.reduce((sum, v) => sum + v, 0);
  const peak = Math.max(0, ...values);

  const width = 760;
  const height = 180;
  const padTop = 14;
  const padBottom = 26;
  const plotHeight = height - padTop - padBottom;
  const step = daily.length > 0 ? width / daily.length : width;
  const barWidth = Math.max(1.5, Math.min(24, step * 0.72));

  const tickCount = Math.min(6, daily.length);
  const tickIndices: number[] = [];
  if (daily.length > 0) {
    for (let i = 0; i < tickCount; i += 1) {
      const idx = tickCount === 1 ? 0 : Math.round((i * (daily.length - 1)) / (tickCount - 1));
      if (!tickIndices.includes(idx)) tickIndices.push(idx);
    }
  }

  const hoveredItem = hovered !== null ? daily[hovered] : null;

  return (
    <div className="admin-chart" onMouseLeave={() => setHovered(null)}>
      <div className="admin-chart-header">
        <Text variant="body-sm/medium">
          {hoveredItem ? (
            <>
              <strong>{hoveredItem.date}</strong>: {hoveredItem[metric.key]} {metric.label.toLowerCase()}
            </>
          ) : (
            <>
              Total: <strong>{total}</strong> · Peak: <strong>{peak}</strong>/day
            </>
          )}
        </Text>
        <Text variant="body-xs/normal" color="text-muted">
          UTC days
        </Text>
      </div>
      <svg
        className="admin-chart-svg"
        viewBox={`0 0 ${width} ${height}`}
        role="img"
        aria-label={`${metric.label} over the last ${daily.length} days`}
      >
        {[0, 0.5, 1].map((ratio) => {
          const y = padTop + plotHeight * (1 - ratio);
          return (
            <line
              key={ratio}
              x1={0}
              x2={width}
              y1={y}
              y2={y}
              className="admin-chart-grid"
            />
          );
        })}
        {daily.map((day, idx) => {
          const value = day[metric.key];
          const barHeight = value > 0 ? Math.max(2, (value / max) * plotHeight) : 0;
          const x = idx * step + (step - barWidth) / 2;
          const y = padTop + plotHeight - barHeight;
          const isHovered = hovered === idx;
          return (
            <g key={day.date} onMouseEnter={() => setHovered(idx)}>
              <rect
                x={idx * step}
                y={padTop}
                width={step}
                height={plotHeight}
                fill="transparent"
              />
              {barHeight > 0 && (
                <rect
                  x={x}
                  y={y}
                  width={barWidth}
                  height={barHeight}
                  rx={Math.min(3, barWidth / 2)}
                  fill={metric.color}
                  opacity={hovered === null || isHovered ? 0.92 : 0.45}
                />
              )}
              <title>{`${day.date}: ${value} ${metric.label.toLowerCase()}`}</title>
            </g>
          );
        })}
        {tickIndices.map((idx) => {
          const item = daily[idx];
          if (!item) return null;
          const x = idx * step + step / 2;
          return (
            <text
              key={idx}
              x={x}
              y={height - 6}
              textAnchor={idx === 0 ? "start" : idx === daily.length - 1 ? "end" : "middle"}
              className="admin-chart-label"
            >
              {formatShortDate(item.date)}
            </text>
          );
        })}
      </svg>
    </div>
  );
}

function EventBreakdown({ events }: { events: EventCount[] }) {
  if (events.length === 0) {
    return (
      <Text variant="body-sm/normal" color="text-muted">
        No events recorded in this window.
      </Text>
    );
  }
  const max = Math.max(1, ...events.map((e) => e.count));
  return (
    <div className="admin-bars">
      {events.map((ev) => (
        <div key={ev.name} className="admin-bar-row">
          <Text variant="body-xs/medium" className="admin-bar-name">
            {formatEventName(ev.name)}
          </Text>
          <div className="admin-bar-track">
            <div
              className="admin-bar-fill"
              style={{ width: `${Math.max(2, (ev.count / max) * 100)}%` }}
            />
          </div>
          <Text variant="body-xs/semibold" className="admin-bar-count">
            {ev.count}
          </Text>
        </div>
      ))}
    </div>
  );
}
