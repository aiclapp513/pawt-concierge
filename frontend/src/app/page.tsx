import PriceEstimator from "@/components/PriceEstimator";
import { PLANS, STEPS } from "@/lib/plans";

function PawIcon({ className }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      className={className}
    >
      <circle cx="6" cy="9" r="1.8" />
      <circle cx="10" cy="5.5" r="1.8" />
      <circle cx="14" cy="5.5" r="1.8" />
      <circle cx="18" cy="9" r="1.8" />
      <path d="M8 16.5c0-2.5 1.8-4.5 4-4.5s4 2 4 4.5c0 1.6-1.3 2.5-2.6 2.5-.6 0-1-.3-1.4-.3s-.8.3-1.4.3C9.3 19 8 18.1 8 16.5z" />
    </svg>
  );
}

function CheckIcon() {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2.2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      className="mt-0.5 size-5 shrink-0"
    >
      <path d="M5 12.5l4.5 4.5L19 7.5" />
    </svg>
  );
}

const TRIP_TIMELINE = [
  { label: "Picked up from home", time: "9:32 AM", state: "done" },
  { label: "Checked in at the groomer", time: "9:51 AM", state: "current" },
  { label: "On the way home", time: "about 11:15", state: "next" },
] as const;

export default function Home() {
  return (
    <div className="flex min-h-screen flex-col">
      <header className="border-b border-line">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-4 sm:px-8">
          <a href="#" className="flex items-center gap-3">
            <span className="flex size-11 items-center justify-center rounded-2xl bg-ink text-accent">
              <PawIcon className="size-6" />
            </span>
            <span className="flex flex-col">
              <span className="font-display text-2xl leading-none font-extrabold tracking-wide">
                PAWT
              </span>
              <span className="text-xs tracking-wide text-muted">Concierge</span>
            </span>
          </a>
          <nav className="flex items-center gap-6 text-base font-medium">
            <a href="#how" className="hidden hover:text-sage md:inline">
              How it works
            </a>
            <a href="#plans" className="hidden hover:text-sage md:inline">
              Plans
            </a>
            <a href="#estimate" className="hidden hover:text-sage md:inline">
              Price a trip
            </a>
            <a
              href="#plans"
              className="rounded-full bg-ink px-5 py-3 font-semibold text-ground hover:bg-sage"
            >
              Book a trip
            </a>
          </nav>
        </div>
      </header>

      <main className="flex-1">
        {/* Hero */}
        <section className="mx-auto grid max-w-6xl items-center gap-12 px-4 py-16 sm:px-8 lg:grid-cols-2 lg:py-24">
          <div className="flex flex-col gap-7">
            <span className="self-start rounded-full bg-sage-tint px-3.5 py-2 text-xs font-bold tracking-[0.12em] text-sage uppercase">
              Pet appointment concierge · Mason, Ohio
            </span>
            <h1 className="font-display text-5xl leading-[0.98] font-extrabold tracking-tight sm:text-7xl">
              We take your pet to the vet. And bring them home.
            </h1>
            <p className="max-w-xl text-lg leading-relaxed text-ink-soft sm:text-xl">
              PAWT books the vet or groomer, picks your pet up at your door, stays for the
              appointment if you like, and drops them back home. You get a text and a photo at
              every step.
            </p>
            <div className="flex flex-wrap gap-3">
              <a
                href="#plans"
                className="rounded-full bg-accent px-7 py-4 text-lg font-bold text-ink hover:brightness-95"
              >
                Book a trip
              </a>
              <a
                href="#estimate"
                className="rounded-full border-[1.5px] border-ink px-6 py-4 text-lg font-semibold hover:bg-surface"
              >
                Price a trip
              </a>
            </div>
          </div>

          <div className="flex justify-center">
            <div className="flex w-full max-w-md flex-col gap-5 rounded-[28px] bg-ink p-7 text-ground shadow-[0_30px_60px_-30px_rgba(22,48,43,0.55)]">
              <div className="flex items-center justify-between">
                <span className="text-xs tracking-[0.1em] text-[#a9c2b9] uppercase">
                  Today&apos;s trip · example
                </span>
                <span className="rounded-full bg-accent px-3 py-1 text-xs font-bold text-ink">
                  At appointment
                </span>
              </div>
              <div className="flex items-center gap-4">
                <div className="flex size-16 items-center justify-center rounded-2xl bg-sage text-[#cfe0d8]">
                  <PawIcon className="size-8" />
                </div>
                <div className="flex flex-col gap-1">
                  <span className="font-display text-2xl font-bold">Max</span>
                  <span className="text-sm text-[#a9c2b9]">Nail trim and bath · 10:00 AM</span>
                </div>
              </div>
              <ol className="flex flex-col gap-3.5 text-[15px]">
                {TRIP_TIMELINE.map((step) => (
                  <li
                    key={step.label}
                    className={`flex items-center gap-3.5 ${step.state === "next" ? "text-[#7d968f]" : ""}`}
                  >
                    <span
                      className={`size-3 rounded-full ${
                        step.state === "done"
                          ? "bg-[#7fb8a6]"
                          : step.state === "current"
                            ? "bg-accent"
                            : "border-[1.5px] border-[#4e6b63]"
                      }`}
                    />
                    <span className={`flex-1 ${step.state === "current" ? "font-semibold" : ""}`}>
                      {step.label}
                    </span>
                    <span className="text-[#a9c2b9] tabular-nums">{step.time}</span>
                  </li>
                ))}
              </ol>
              <p className="rounded-[18px_18px_18px_6px] bg-ground px-4 py-3.5 text-[15px] leading-snug text-ink">
                <strong>PAWT:</strong> Max is checked in for his 10:00 groom. We&apos;re waiting
                nearby and will text when he&apos;s ready to head home.
              </p>
            </div>
          </div>
        </section>

        {/* How it works */}
        <section id="how" className="border-y border-line bg-surface">
          <div className="mx-auto flex max-w-6xl flex-col gap-12 px-4 py-20 sm:px-8">
            <div className="flex flex-col justify-between gap-6 md:flex-row md:items-end">
              <h2 className="font-display text-4xl leading-tight font-extrabold sm:text-5xl">
                How a trip works
              </h2>
              <p className="max-w-md text-lg leading-relaxed text-ink-soft">
                Already booked the appointment yourself? Just ask us for the ride. We&apos;ll
                handle pickup and drop-off.
              </p>
            </div>
            <ol className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
              {STEPS.map((step, i) => (
                <li key={step.title} className="flex flex-col gap-3 rounded-3xl bg-ground p-7">
                  <span className="font-display text-4xl leading-none font-extrabold text-sage">
                    {i + 1}
                  </span>
                  <h3 className="text-xl font-bold">{step.title}</h3>
                  <p className="leading-relaxed text-ink-soft">{step.body}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        {/* Plans */}
        <section id="plans" className="mx-auto flex max-w-6xl flex-col gap-11 px-4 py-20 sm:px-8">
          <div className="flex max-w-3xl flex-col gap-3">
            <h2 className="font-display text-4xl leading-tight font-extrabold sm:text-5xl">
              Simple monthly plans
            </h2>
            <p className="text-lg leading-relaxed text-ink-soft">
              PAWT pays your vet or groomer and bills you exactly what they charged. No markup,
              ever.
            </p>
          </div>
          <div className="grid gap-6 lg:grid-cols-3">
            {PLANS.map((plan) => (
              <article
                key={plan.code}
                className={`flex flex-col gap-5 rounded-[26px] p-8 ${
                  plan.popular ? "bg-ink text-ground" : "bg-surface ring-1 ring-line"
                }`}
              >
                <div className="flex items-center justify-between">
                  <h3 className="font-display text-2xl font-bold">{plan.name}</h3>
                  {plan.popular && (
                    <span className="rounded-full bg-accent px-3 py-1.5 text-xs font-bold text-ink">
                      Most popular
                    </span>
                  )}
                </div>
                <p className="flex items-baseline gap-1.5">
                  <span className="font-display text-6xl leading-none font-extrabold tabular-nums">
                    ${plan.monthlyFee}
                  </span>
                  <span className="opacity-75">/ month</span>
                </p>
                <p className="leading-relaxed opacity-85">{plan.pitch}</p>
                <ul className="flex flex-1 flex-col gap-3">
                  {plan.features.map((f) => (
                    <li key={f} className="flex gap-2.5 leading-snug">
                      <CheckIcon />
                      <span>{f}</span>
                    </li>
                  ))}
                </ul>
                <a
                  href="#estimate"
                  className={`rounded-full py-4 text-center text-lg font-bold ${
                    plan.popular
                      ? "bg-accent text-ink hover:brightness-95"
                      : "bg-ink text-ground hover:bg-sage"
                  }`}
                >
                  Choose {plan.name}
                </a>
              </article>
            ))}
          </div>
        </section>

        {/* Estimator */}
        <section id="estimate" className="mx-auto flex max-w-6xl flex-col gap-8 px-4 pb-20 sm:px-8">
          <div className="flex max-w-3xl flex-col gap-3">
            <h2 className="font-display text-4xl leading-tight font-extrabold sm:text-5xl">
              Price a trip
            </h2>
            <p className="text-lg leading-relaxed text-ink-soft">
              See what a trip costs on each plan. We serve Mason, Ohio and 25 miles around.
            </p>
          </div>
          <PriceEstimator />
        </section>
      </main>

      <footer className="bg-ink text-[#cfe0d8]">
        <div className="mx-auto flex max-w-6xl flex-col justify-between gap-6 px-4 py-12 sm:flex-row sm:px-8">
          <div className="flex flex-col gap-2">
            <span className="font-display text-2xl font-extrabold text-ground">PAWT Concierge</span>
            <span className="text-sm">Mason, Ohio · Demo version, not taking bookings yet</span>
          </div>
          <p className="text-sm">A Paws n Wagging Tales LLC service.</p>
        </div>
      </footer>
    </div>
  );
}
