"use client";

import { useState } from "react";
import { Button } from "@/src/components/ui/button";
import { Card } from "@/src/components/ui/card";
import type { Profile, ProfileWrite } from "./use-profile";

type Fields = {
  name: string;
  headline: string;
  country: string;
  city: string;
  sponsorship: "yes" | "no" | "unknown";
};

function fieldsFromProfile(profile: Profile | null): Fields {
  return {
    name: profile?.full_name ?? "",
    headline: profile?.headline ?? "",
    country: profile?.location_country ?? "",
    city: profile?.location_city ?? "",
    sponsorship: profile?.requires_visa_sponsorship == null ? "unknown" : profile.requires_visa_sponsorship ? "yes" : "no",
  };
}

export function ProfileForm({ profile, busy, onSave }: {
  profile: Profile | null;
  busy: boolean;
  onSave: (body: ProfileWrite) => Promise<boolean>;
}) {
  const latest = fieldsFromProfile(profile);
  const [draft, setDraft] = useState<{ baseline: string; fields: Fields } | null>(null);
  const fields = draft?.fields ?? latest;
  const conflict = draft !== null && draft.baseline !== JSON.stringify(latest);
  const update = (changes: Partial<Fields>) => {
    setDraft((current) => ({
      baseline: current?.baseline ?? JSON.stringify(latest),
      fields: { ...(current?.fields ?? latest), ...changes },
    }));
  };
  const nullable = (value: string) => value.trim() || null;
  return (
    <Card className="mb-6 max-w-4xl">
      <form onSubmit={(event) => {
        event.preventDefault();
        if (conflict) return;
        void onSave({
          full_name: nullable(fields.name),
          headline: nullable(fields.headline),
          location_country: nullable(fields.country),
          location_city: nullable(fields.city),
          requires_visa_sponsorship: fields.sponsorship === "unknown" ? null : fields.sponsorship === "yes",
        }).then((success) => { if (success) setDraft(null); });
      }}>
        <div className="mb-4">
          <h2 className="m-0 text-lg font-semibold">{profile ? "Profile details" : "Create your profile"}</h2>
          <p className="mb-0 mt-1 text-sm text-slate-600">Fields marked unknown remain unknown; they are not inferred from job descriptions.</p>
        </div>
        {conflict && (
          <div className="mb-4 rounded-md border border-amber-300 bg-amber-50 p-3 text-sm text-amber-950" role="alert">
            Your profile changed elsewhere. Your edits are preserved; load the latest values before saving.
            <div className="form-actions">
              <Button type="button" variant="outline" disabled={busy} onClick={() => setDraft(null)}>
                Discard edits and load latest
              </Button>
            </div>
          </div>
        )}
        <div className="grid gap-x-5 sm:grid-cols-2">
          <label>Full name <input maxLength={160} value={fields.name} onChange={(e) => update({ name: e.target.value })} /></label>
          <label>Headline <input maxLength={200} value={fields.headline} onChange={(e) => update({ headline: e.target.value })} /></label>
          <label>Country <input maxLength={120} value={fields.country} onChange={(e) => update({ country: e.target.value })} /></label>
          <label>City <input maxLength={120} value={fields.city} onChange={(e) => update({ city: e.target.value })} /></label>
        </div>
        <label>Requires visa sponsorship
          <select value={fields.sponsorship} onChange={(e) => {
            const value = e.target.value;
            if (value === "yes" || value === "no" || value === "unknown") update({ sponsorship: value });
          }}>
            <option value="unknown">Unknown</option><option value="yes">Yes</option><option value="no">No</option>
          </select>
        </label>
        <div className="form-actions">
          <Button disabled={busy || conflict} type="submit">Save profile</Button>
          {busy && <span role="status">Saving your profile…</span>}
        </div>
      </form>
    </Card>
  );
}
