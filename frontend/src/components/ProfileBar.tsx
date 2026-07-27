"use client";

import { useState } from "react";

export type EmployeeProfile = {
  name: string;
  department: string;
  employment_type: string;
  work_location: string;
  join_date: string;
};

export function ProfileBar({
  profile,
  onChange,
}: {
  profile: EmployeeProfile;
  onChange: (profile: EmployeeProfile) => void;
}) {
  const [open, setOpen] = useState(false);

  const update = (key: keyof EmployeeProfile, value: string) =>
    onChange({ ...profile, [key]: value });

  return (
    <div className="overflow-hidden rounded-xl border border-border bg-surface shadow-sm transition-all">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center justify-between gap-3 px-4 py-3 text-left text-sm transition-colors hover:bg-brand-muted/60"
      >
        <span className="flex flex-wrap items-center gap-x-1.5 gap-y-1">
          <span className="font-medium">{profile.name}</span>
          <span className="text-muted">
            · {profile.department} · {profile.employment_type} ·{" "}
            {profile.work_location} · 입사일 {profile.join_date}
          </span>
        </span>
        <span
          className={`shrink-0 text-muted transition-transform duration-200 ${
            open ? "rotate-180" : ""
          }`}
        >
          ▾
        </span>
      </button>

      <div
        className={`grid transition-all duration-300 ease-in-out ${
          open ? "grid-rows-[1fr]" : "grid-rows-[0fr]"
        }`}
      >
        <div className="overflow-hidden">
          <div className="grid grid-cols-1 gap-3 border-t border-border px-4 py-4 sm:grid-cols-2">
            <label className="flex flex-col gap-1 text-xs text-muted">
              이름
              <input
                className="rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground outline-none transition-colors focus:border-brand focus:ring-1 focus:ring-brand"
                value={profile.name}
                onChange={(e) => update("name", e.target.value)}
              />
            </label>
            <label className="flex flex-col gap-1 text-xs text-muted">
              부서
              <input
                className="rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground outline-none transition-colors focus:border-brand focus:ring-1 focus:ring-brand"
                value={profile.department}
                onChange={(e) => update("department", e.target.value)}
              />
            </label>
            <label className="flex flex-col gap-1 text-xs text-muted">
              고용형태
              <select
                className="rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground outline-none transition-colors focus:border-brand focus:ring-1 focus:ring-brand"
                value={profile.employment_type}
                onChange={(e) => update("employment_type", e.target.value)}
              >
                <option value="정규직">정규직</option>
                <option value="계약직">계약직</option>
                <option value="인턴">인턴</option>
              </select>
            </label>
            <label className="flex flex-col gap-1 text-xs text-muted">
              근무지
              <select
                className="rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground outline-none transition-colors focus:border-brand focus:ring-1 focus:ring-brand"
                value={profile.work_location}
                onChange={(e) => update("work_location", e.target.value)}
              >
                <option value="판교">판교</option>
                <option value="서울">서울</option>
                <option value="재택">재택</option>
              </select>
            </label>
            <label className="flex flex-col gap-1 text-xs text-muted sm:col-span-2">
              입사일
              <input
                type="date"
                className="rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground outline-none transition-colors focus:border-brand focus:ring-1 focus:ring-brand"
                value={profile.join_date}
                onChange={(e) => update("join_date", e.target.value)}
              />
            </label>
          </div>
        </div>
      </div>
    </div>
  );
}
