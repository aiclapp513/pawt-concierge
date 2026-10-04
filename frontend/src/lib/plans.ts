export type PlanCode = "A" | "B" | "C";

export type Plan = {
  code: PlanCode;
  name: string;
  monthlyFee: number;
  pitch: string;
  features: string[];
  popular?: boolean;
};

// Display copy only. The prices charged are calculated by the API (backend/app/pricing.py).
export const PLANS: Plan[] = [
  {
    code: "A",
    name: "Plan A",
    monthlyFee: 25,
    pitch: "For the occasional visit. Pay for each trip by distance.",
    features: [
      "Round trip at $1.75 per mile, from our base to your home, the appointment and back",
      "Waiting: $15 for the first 30 minutes, then $15 per 15 minutes",
      "Text updates and photos every trip",
    ],
  },
  {
    code: "B",
    name: "Plan B",
    monthlyFee: 40,
    pitch: "For regular grooming or check-ups.",
    popular: true,
    features: [
      "2 round trips a month included",
      "Extra trips at $1.75 per mile",
      "Waiting: $15 for the first 30 minutes, then $15 per 15 minutes",
      "Text updates and photos every trip",
    ],
  },
  {
    code: "C",
    name: "Plan C",
    monthlyFee: 50,
    pitch: "For pets with frequent appointments.",
    features: ["Unlimited round trips", "Waiting time included", "Text updates and photos every trip"],
  },
];

export const STEPS = [
  {
    title: "Request a trip",
    body: "Pick your pet, the vet or groomer, and a few times that work for you.",
  },
  {
    title: "We book it",
    body: "PAWT calls the clinic or store, confirms the time, and texts you.",
  },
  {
    title: "Pickup and appointment",
    body: "We collect your pet, stay for the visit or come back after, and text photos along the way.",
  },
  {
    title: "Home and one bill",
    body: "Your pet is back home. You get one invoice with the vet or groomer charge at cost.",
  },
];

export function formatCents(cents: number): string {
  return (cents / 100).toLocaleString("en-US", { style: "currency", currency: "USD" });
}
