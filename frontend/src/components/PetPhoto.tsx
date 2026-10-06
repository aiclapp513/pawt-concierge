"use client";

import { useEffect, useState } from "react";

import { PawIcon } from "@/components/icons";
import { apiBlobUrl } from "@/lib/api";

/** A pet's photo, or a paw when there isn't one. Photos need sign-in, so they load via fetch. */
export default function PetPhoto({
  photoUrl,
  token,
  name,
  className = "size-12 rounded-xl",
}: {
  photoUrl: string | null;
  token: string | null;
  name: string;
  className?: string;
}) {
  const [src, setSrc] = useState<string | null>(null);

  useEffect(() => {
    if (!photoUrl || !token) {
      setSrc(null);
      return;
    }
    let objectUrl: string | null = null;
    let cancelled = false;
    apiBlobUrl(photoUrl, token)
      .then((url) => {
        objectUrl = url;
        if (!cancelled) setSrc(url);
      })
      .catch(() => setSrc(null));
    return () => {
      cancelled = true;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [photoUrl, token]);

  if (src) {
    // A blob URL from the signed-in fetch above, which next/image can't optimize.
    // eslint-disable-next-line @next/next/no-img-element
    return <img src={src} alt={name} className={`shrink-0 object-cover ${className}`} />;
  }
  return (
    <span
      className={`flex shrink-0 items-center justify-center bg-teal-tint text-teal ${className}`}
      aria-hidden="true"
    >
      <PawIcon className="size-1/2" />
    </span>
  );
}
