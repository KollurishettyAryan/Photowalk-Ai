import { Camera, MapPin, Sparkles, Users } from "lucide-react";
import { AccountNav } from "@/components/account-nav";
import { CityPicker, FeaturedWalks, HeroSearch, MobileMenu, StyleGrid } from "@/components/home-sections";
import { PhotoFrame } from "@/components/photo-frame";
import { walkPhotos } from "@/lib/photos";
import { walkCities } from "@/lib/sample-walks";

const steps = [
  ["01", "Tell us what you love", "Share your city, interests, and the gear you carry.", walkPhotos.silhouette],
  ["02", "Meet your match", "Our AI finds walks and people that fit your style.", walkPhotos.circle],
  ["03", "Make a memory", "Show up, shoot freely, and leave with a new story.", walkPhotos.guide],
];

export default function HomePage() {
  return (
    <main className="min-h-screen overflow-hidden bg-[#101010]">
      <nav className="absolute inset-x-0 top-0 z-10 mx-auto flex max-w-7xl items-center justify-between px-6 py-6 lg:px-10">
        <a href="/" className="flex items-center gap-2 text-lg font-semibold tracking-tight">
          <span className="flex h-9 w-9 items-center justify-center rounded-full bg-orange-500 text-black">
            <Camera size={18} strokeWidth={2.5} />
          </span>
          PhotoWalk<span className="text-orange-400">AI</span>
        </a>
        <div className="hidden items-center gap-8 text-sm text-zinc-300 md:flex">
          <a href="/explore" className="transition hover:text-white">Explore walks</a>
          <a href="#how-it-works" className="transition hover:text-white">How it works</a>
          <a href="#cities" className="transition hover:text-white">Cities</a>
        </div>
        <div className="hidden md:flex">
          <AccountNav />
        </div>
        <MobileMenu />
      </nav>

      <section className="relative min-h-[560px] px-6 pb-4 pt-32 lg:min-h-[580px] lg:px-10 lg:pb-6 lg:pt-36">
        <div className="hero-glow absolute inset-0 -z-0" />
        <div className="mx-auto grid max-w-7xl items-center gap-14 lg:grid-cols-[1.05fr_0.95fr]">
          <div className="relative z-[1]">
            <h1 className="max-w-3xl text-5xl font-semibold leading-[1.02] tracking-[-0.06em] text-white sm:text-7xl lg:text-[88px]">
              See the world
              <span className="block text-orange-400">differently.</span>
            </h1>
            <p className="mt-7 max-w-xl text-lg leading-8 text-zinc-400">
              Find your next frame, meet the people behind the cameras, and
              make every photo walk count with a little help from AI.
            </p>
            <HeroSearch />
            <div className="mt-8 flex items-center gap-6 text-sm text-zinc-500">
              <span className="flex items-center gap-2"><Users size={16} className="text-zinc-300" /> 1,000+ photographers</span>
              <span className="flex items-center gap-2"><MapPin size={16} className="text-zinc-300" /> {walkCities.length} cities</span>
            </div>
          </div>
          <div className="relative hidden min-h-[420px] lg:block">
            <div className="hero-frame absolute right-0 top-0 h-[400px] w-[78%] overflow-hidden rounded-[2rem]">
              <PhotoFrame src={walkPhotos.group} alt="Photographers on a group photo walk through an old city lane" className="h-full w-full" sizes="(min-width: 1024px) 35vw, 0px" priority />
            </div>
            <div className="absolute bottom-8 left-0 rounded-2xl border border-white/15 bg-[#1a1a1a]/90 p-5 shadow-2xl backdrop-blur-md">
              <div className="mb-3 flex items-center gap-2 text-xs text-orange-300"><Sparkles size={14} /> AI match found</div>
              <p className="max-w-[210px] text-sm leading-6 text-zinc-200">
                &ldquo;Street Photography&rdquo; is a great fit for your street photography interests.
              </p>
              <div className="mt-4 flex items-center gap-2 text-xs text-zinc-500"><MapPin size={13} /> Indiranagar, Bangalore</div>
            </div>
          </div>
        </div>
      </section>

      <FeaturedWalks />

      <section id="cities" className="border-y border-white/10 bg-[#151515] px-6 py-20 lg:px-10">
        <div className="mx-auto max-w-7xl">
          <div className="flex flex-col justify-between gap-8 md:flex-row md:items-end">
            <div>
              <p className="mb-3 text-xs font-semibold uppercase tracking-[0.25em] text-orange-400">Your city, your story</p>
              <h2 className="max-w-lg text-3xl font-semibold tracking-tight text-white sm:text-4xl">Start exploring close to home.</h2>
            </div>
            <p className="max-w-sm text-sm leading-6 text-zinc-500">From busy streets to quiet trails, there is always a new perspective waiting around the corner.</p>
          </div>
          <CityPicker />
        </div>
      </section>

      <section className="mx-auto max-w-7xl px-6 py-24 lg:px-10">
        <div className="mb-10 flex items-end justify-between">
          <div>
            <p className="mb-3 text-xs font-semibold uppercase tracking-[0.25em] text-orange-400">Shoot your way</p>
            <h2 className="text-3xl font-semibold tracking-tight text-white sm:text-4xl">Explore by style</h2>
          </div>
        </div>
        <StyleGrid />
      </section>

      <section id="how-it-works" className="bg-orange-500 px-6 py-20 text-black lg:px-10">
        <div className="mx-auto grid max-w-7xl gap-12 lg:grid-cols-[0.8fr_1.2fr]">
          <div>
            <p className="mb-3 text-xs font-semibold uppercase tracking-[0.25em] text-black/60">How it works</p>
            <h2 className="max-w-md text-4xl font-semibold leading-tight tracking-tight">Less planning. More making.</h2>
            <p className="mt-5 max-w-sm leading-7 text-black/70">Your interests, experience, and camera kit help our agents find the right walk for you.</p>
          </div>
          <div className="grid gap-8 sm:grid-cols-3">
            {steps.map(([number, title, copy, photo]) => (
              <div key={number} className="border-t border-black/25 pt-4">
                <span className="text-sm font-semibold">{number}</span>
                <PhotoFrame src={photo} alt={title} className="mt-5 h-36 rounded-xl" sizes="(min-width: 1024px) 20vw, 100vw" shade={false} />
                <h3 className="mt-5 text-xl font-semibold">{title}</h3>
                <p className="mt-3 text-sm leading-6 text-black/65">{copy}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <footer className="mx-auto flex max-w-7xl flex-col gap-5 px-6 py-8 text-sm text-zinc-500 sm:flex-row sm:items-center sm:justify-between lg:px-10">
        <div className="flex items-center gap-2 text-zinc-300"><Camera size={16} className="text-orange-400" /> PhotoWalk AI</div>
        <p>Made for curious eyes and open streets.</p>
        <div className="flex items-center gap-5"><a href="#how-it-works" className="hover:text-white">About</a><a href="/explore" className="hover:text-white">Explore</a><a href="/create-event" className="hover:text-white">Host a walk</a></div>
      </footer>
    </main>
  );
}
