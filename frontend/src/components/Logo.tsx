import { cn } from '@/lib/utils'

export function Logo({ className }: { className?: string }) {
  return <span className={cn('font-serif text-2xl italic', className)}>Сонар</span>
}
