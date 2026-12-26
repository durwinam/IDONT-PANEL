import type { CSSProperties } from 'react'

/** Animated scenery, one per theme. Sized in container units so it also works as a thumbnail. */
export function VipScene({ id }: { id: string }) {
  return (
    <div className={`vip-scene vip-scene--${id}`} aria-hidden="true">
      {Array.from({ length: 8 }, (_, n) => (
        <i key={n} style={{ '--n': n } as CSSProperties} />
      ))}
    </div>
  )
}
