import Image from "next/image";

const sizes = { sm: "h-10 w-10 text-base", md: "h-14 w-14 text-xl", lg: "h-24 w-24 text-4xl" };

export function HostAvatar({ name, src, size = "md" }: { name: string; src?: string | null; size?: keyof typeof sizes }) {
  if (src) {
    return (
      <div className={`relative shrink-0 overflow-hidden rounded-full bg-zinc-800 ${sizes[size]}`}>
        <Image src={src} alt={`${name}'s profile photo`} fill sizes="96px" unoptimized className="object-cover" />
      </div>
    );
  }
  return (
    <div aria-hidden className={`flex shrink-0 items-center justify-center rounded-full bg-orange-500 font-semibold text-black ${sizes[size]}`}>
      {name.charAt(0).toUpperCase()}
    </div>
  );
}
