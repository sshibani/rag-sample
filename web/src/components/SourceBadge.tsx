'use client';

interface SourceBadgeProps {
  label: string;
}

export default function SourceBadge({ label }: SourceBadgeProps) {
  return (
    <span className="inline-flex items-center rounded-full bg-slate-800 px-3 py-1 text-xs font-medium text-slate-200">
      {label}
    </span>
  );
}
