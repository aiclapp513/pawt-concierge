import type { MapStatus } from "@/lib/api";

/** What the map found for a saved address, so the client can see it's the right place. */
export default function MapCheck({
  status,
  found,
  outsideArea = false,
  place = false,
}: {
  status: MapStatus;
  found: string | null;
  outsideArea?: boolean;
  /** Vets, groomers and boarding places are only searched for near PAWT. */
  place?: boolean;
}) {
  if (status === "found") {
    return (
      <div role="status" className="flex flex-col gap-1 rounded-xl bg-teal-tint px-4 py-3 text-sm">
        <span className="font-semibold text-teal">
          <span aria-hidden="true">✓ </span>Found on the map: {found}
        </span>
        {outsideArea ? (
          <span className="text-ink">
            This looks outside our 25-mile area. You can still request trips and we&apos;ll let you
            know if we can make it.
          </span>
        ) : (
          <span className="text-ink-soft">
            Not the right place? Fix the address and save again.
          </span>
        )}
      </div>
    );
  }
  if (status === "street") {
    return (
      <div role="status" className="flex flex-col gap-1 rounded-xl bg-teal-tint px-4 py-3 text-sm">
        <span className="font-semibold text-teal">
          <span aria-hidden="true">✓ </span>Found the street on the map: {found}
        </span>
        <span className="text-ink">
          The house number isn&apos;t on the map yet, which is common for newer homes. We measure
          trips from the street, which is close enough for pricing.
        </span>
      </div>
    );
  }
  if (status === "not_found") {
    return (
      <p role="status" className="rounded-xl bg-accent/20 px-4 py-3 text-sm">
        <span className="font-semibold">We couldn&apos;t find this address on the map.</span>{" "}
        {place
          ? "Check the street, city and ZIP code. We only look for places near our service area."
          : "Check the street, city and ZIP code."}{" "}
        Until it&apos;s found, we&apos;ll confirm trip prices with you.
      </p>
    );
  }
  return (
    <p
      role="status"
      className="rounded-xl bg-ground px-4 py-3 text-sm text-ink-soft ring-1 ring-line"
    >
      Saved. We couldn&apos;t reach the map to check this address just now, so we&apos;ll check it
      before your next trip.
    </p>
  );
}
