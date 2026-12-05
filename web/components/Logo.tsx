// FieldSource mark: a footy oval with rising ranking bars and a ball in flight.
export function LogoMark({ size = 34 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden="true">
      <rect width="64" height="64" rx="15" fill="#0B4D33" />
      <ellipse cx="32" cy="33" rx="25" ry="19" fill="#13794F" stroke="#FFFFFF" strokeWidth="3" />
      <rect x="17" y="34" width="7" height="9" rx="1.5" fill="#F5B700" />
      <rect x="28.5" y="26" width="7" height="17" rx="1.5" fill="#F5B700" />
      <rect x="40" y="17" width="7" height="26" rx="1.5" fill="#F5B700" />
      <path d="M15 44 L49 44" stroke="#FFFFFF" strokeWidth="2.5" strokeLinecap="round" />
      <g transform="rotate(-35 23 23)">
        <ellipse cx="23" cy="23" rx="6.5" ry="4" fill="#D2372B" stroke="#FFFFFF" strokeWidth="1.2" />
        <path d="M20 23 H26 M21.5 21.8 V24.2 M23 21.8 V24.2 M24.5 21.8 V24.2" stroke="#FFFFFF" strokeWidth=".9" />
      </g>
    </svg>
  );
}

export function Wordmark() {
  return (
    <span className="wordmark">
      Field<span>Source</span>
    </span>
  );
}
