import Image from "next/image";
import type { ReactNode } from "react";
import { photoFocus } from "@/lib/photos";

type Props = { src: string; alt: string; className?: string; sizes?: string; priority?: boolean; shade?: boolean; children?: ReactNode };

// Fills its frame (object-cover crops rather than letterboxing) and keeps overlaid text readable.
export function PhotoFrame({ src, alt, className = "", sizes = "(min-width: 768px) 33vw, 100vw", priority, shade = true, children }: Props) {
  return (
    <div className={`relative overflow-hidden bg-zinc-900 ${className}`}>
      {/* Host uploads come from the API, so they skip Next's optimiser (built for files in public/). */}
      <Image src={src} alt={alt} fill sizes={sizes} priority={priority} unoptimized={src.startsWith("/api/")} className="object-cover" style={{ objectPosition: photoFocus[src] ?? "center" }} />
      {shade && <div className="absolute inset-0 bg-gradient-to-b from-transparent via-transparent to-black/70" />}
      {children}
    </div>
  );
}
