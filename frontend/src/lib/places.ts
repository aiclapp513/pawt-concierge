import type { PlaceKind } from "@/lib/api";

export const PLACE_KINDS: {
  kind: PlaceKind;
  title: string;
  noun: string;
  placeholder: string;
}[] = [
  {
    kind: "vet",
    title: "Vet",
    noun: "vet",
    placeholder: "Mason Animal Hospital",
  },
  {
    kind: "groomer",
    title: "Groomer",
    noun: "groomer",
    placeholder: "Pampered Paws Grooming",
  },
  {
    kind: "boarding",
    title: "Boarding",
    noun: "boarding place",
    placeholder: "Happy Tails Pet Resort",
  },
];
