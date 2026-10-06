"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { ErrorBanner, SavedNote, errorText } from "@/components/form";
import {
  apiFetch,
  type NotificationSettings,
  type Profile,
  type SentNotification,
} from "@/lib/api";
import { formatDateTime, formatPhone } from "@/lib/format";

type Setting = keyof NotificationSettings;

const TOPICS: { title: string; detail: string; sms: Setting; email: Setting }[] = [
  {
    title: "Trip updates",
    detail: "Picked up, at the appointment, on the way home, home safe",
    sms: "trip_sms",
    email: "trip_email",
  },
  {
    title: "Reminders",
    detail: "The day before a trip",
    sms: "reminder_sms",
    email: "reminder_email",
  },
  {
    title: "Invoices and payments",
    detail: "New invoices, payments received, card problems",
    sms: "billing_sms",
    email: "billing_email",
  },
];

const CHANNEL_LABEL = { sms: "Text", email: "Email", in_app: "App" };

export default function NotificationsTab({
  token,
  profile,
}: {
  token: string | null;
  profile: Profile | null;
}) {
  const [settings, setSettings] = useState<NotificationSettings | null>(null);
  const [sent, setSent] = useState<SentNotification[] | null>(null);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!token) return;
    Promise.all([
      apiFetch<NotificationSettings>("/me/notification-settings", token),
      apiFetch<SentNotification[]>("/notifications", token),
    ])
      .then(([s, list]) => {
        setSettings(s);
        setSent(list);
      })
      .catch((err) => setError(errorText(err, "Can't reach PAWT right now. Try again shortly.")));
  }, [token]);

  // Each switch saves on its own, so there's no Save button to forget.
  async function toggle(field: Setting) {
    if (!token || !settings) return;
    const next = { ...settings, [field]: !settings[field] };
    setSettings(next);
    setSaved(false);
    setError(null);
    try {
      setSettings(
        await apiFetch<NotificationSettings>("/me/notification-settings", token, {
          method: "PATCH",
          body: JSON.stringify({ [field]: next[field] }),
        }),
      );
      setSaved(true);
    } catch (err) {
      setSettings(settings);
      setError(errorText(err, "Couldn't save that. Try again."));
    }
  }

  if (!settings) return <ErrorBanner message={error} />;
  const mobile = formatPhone(profile?.phone ?? null);
  const mobileAlt = formatPhone(profile?.phone_alt ?? null);

  return (
    <div className="flex flex-col gap-10">
      <section className="flex flex-col gap-5 rounded-[28px] bg-surface p-6 ring-1 ring-line sm:p-8">
        <div className="flex flex-col gap-1">
          <h2 className="font-display text-2xl font-bold">How we keep you posted</h2>
          <p className="text-ink-soft">
            Texts go to {mobile || "your mobile"} and emails to {profile?.email ?? "your email"}.
          </p>
          {profile && !profile.phone && (
            <p className="text-sm text-ink-soft">
              <Link
                href="/account/details"
                className="font-semibold text-teal underline underline-offset-4"
              >
                Add a mobile number
              </Link>{" "}
              to get texts.
            </p>
          )}
        </div>

        <table className="w-full text-left">
          <thead>
            <tr className="border-b border-line text-sm text-muted">
              <th scope="col" className="py-2 font-semibold">
                <span className="sr-only">Topic</span>
              </th>
              <th scope="col" className="w-16 py-2 text-center font-semibold sm:w-24">
                Text
              </th>
              <th scope="col" className="w-16 py-2 text-center font-semibold sm:w-24">
                Email
              </th>
            </tr>
          </thead>
          <tbody>
            {TOPICS.map((topic) => (
              <tr key={topic.title} className="border-b border-line last:border-0">
                <th scope="row" className="py-4 pr-3 font-normal">
                  <span className="block font-semibold">{topic.title}</span>
                  <span className="block text-sm text-ink-soft">{topic.detail}</span>
                </th>
                {[topic.sms, topic.email].map((field) => (
                  <td key={field} className="py-4 text-center">
                    <Switch
                      checked={settings[field]}
                      label={`${topic.title} by ${field.endsWith("sms") ? "text" : "email"}`}
                      onChange={() => toggle(field)}
                    />
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>

        <div className="flex flex-col gap-3">
          <h3 className="font-semibold">Also send to</h3>
          <label className="flex items-center justify-between gap-4">
            <span>
              Mobile 2{" "}
              <span className="text-ink-soft">{mobileAlt ? `(${mobileAlt})` : "(not added)"}</span>
            </span>
            <Switch
              checked={settings.sms_to_alt_phone}
              disabled={!mobileAlt}
              label="Also text Mobile 2"
              onChange={() => toggle("sms_to_alt_phone")}
            />
          </label>
          <label className="flex items-center justify-between gap-4">
            <span>
              Email 2{" "}
              <span className="break-all text-ink-soft">
                {profile?.email_alt ? `(${profile.email_alt})` : "(not added)"}
              </span>
            </span>
            <Switch
              checked={settings.email_to_alt_email}
              disabled={!profile?.email_alt}
              label="Also email Email 2"
              onChange={() => toggle("email_to_alt_email")}
            />
          </label>
        </div>
        <ErrorBanner message={error} />
        <SavedNote show={saved} />
      </section>

      <section className="flex flex-col gap-4 rounded-[28px] bg-surface p-6 ring-1 ring-line sm:p-8">
        <h2 className="font-display text-2xl font-bold">Recent messages</h2>
        {sent === null ? null : sent.length === 0 ? (
          <p className="text-ink-soft">
            Nothing sent yet. Every text and email we send you will show up here.
          </p>
        ) : (
          <ul className="flex flex-col gap-3">
            {sent.map((n) => (
              <li key={n.id} className="flex gap-4 rounded-2xl bg-ground p-4 ring-1 ring-line">
                <span className="h-fit shrink-0 rounded-full bg-teal-tint px-2.5 py-0.5 text-xs font-bold text-teal">
                  {CHANNEL_LABEL[n.channel]}
                </span>
                <span className="flex min-w-0 flex-col gap-1">
                  <span className="break-words">{n.body}</span>
                  <span className="text-sm text-ink-soft">
                    {formatDateTime(n.sent_at ?? n.created_at)}
                  </span>
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}

function Switch({
  checked,
  label,
  disabled = false,
  onChange,
}: {
  checked: boolean;
  label: string;
  disabled?: boolean;
  onChange: () => void;
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      disabled={disabled}
      onClick={onChange}
      className={`relative inline-flex h-7 w-12 shrink-0 items-center rounded-full transition-colors disabled:opacity-40 ${
        checked ? "bg-teal" : "bg-line"
      }`}
    >
      <span
        aria-hidden="true"
        className={`inline-block size-5 rounded-full bg-white shadow transition-transform ${
          checked ? "translate-x-6" : "translate-x-1"
        }`}
      />
    </button>
  );
}
