import React from "react";

interface LogoProps {
  compact?: boolean;
}

export const HirelyticsLogo: React.FC<LogoProps> = ({ compact = false }) => {
  return (
    <div className="flex items-center gap-3">
      <div className="relative flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-slate-900 text-white shadow-sm ring-1 ring-indigo-500/30">
        <svg
          viewBox="0 0 36 36"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
          className="h-6 w-6"
          aria-hidden="true"
        >
          <circle cx="18" cy="18" r="13" stroke="#4F46E5" strokeWidth="1.6" strokeOpacity="0.45" />
          <circle cx="18" cy="18" r="8.5" stroke="#7C3AED" strokeWidth="1.6" strokeOpacity="0.7" />
          <path
            d="M18 18L27.5 10.5"
            stroke="#818CF8"
            strokeWidth="2"
            strokeLinecap="round"
          />
          <circle cx="18" cy="18" r="2.6" fill="#FFFFFF" />
          <circle cx="27.5" cy="10.5" r="2.2" fill="#A78BFA" />
        </svg>
      </div>
      {!compact && (
        <div className="leading-tight">
          <div className="text-base font-bold tracking-tight text-white">Hirelytics</div>
          <div className="text-[11px] font-medium text-slate-400">Know the market. Hire smarter.</div>
        </div>
      )}
    </div>
  );
};
