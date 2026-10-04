import { createClient } from "@supabase/supabase-js";

// Both values are public by design: the publishable key only allows what
// Supabase's sign-in and row-level security rules allow.
const SUPABASE_URL =
  process.env.NEXT_PUBLIC_SUPABASE_URL ?? "https://fiexjbjzdsuexhnpxkqp.supabase.co";
const SUPABASE_KEY =
  process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY ??
  "sb_publishable_PqNcK_Ea0dTR8jtPkPCfrA_klWvWDRa";

export const supabase = createClient(SUPABASE_URL, SUPABASE_KEY);
