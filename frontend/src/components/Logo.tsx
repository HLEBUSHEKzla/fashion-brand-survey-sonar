export function Logo({ className = '' }: { className?: string }) {
  return (
    <span className={`inline-flex items-center gap-2 font-serif text-xl font-semibold ${className}`}>
      <svg viewBox="0 0 32 32" className="size-7" aria-hidden>
        <rect width="32" height="32" rx="8" className="fill-primary" />
        <circle cx="16" cy="16" r="3" className="fill-primary-foreground" />
        <circle cx="16" cy="16" r="8" fill="none" className="stroke-primary-foreground" strokeOpacity=".7" strokeWidth="2" />
        <circle cx="16" cy="16" r="13" fill="none" className="stroke-primary-foreground" strokeOpacity=".35" strokeWidth="2" />
      </svg>
      Сонар
    </span>
  )
}
