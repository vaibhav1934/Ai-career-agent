"use client";

import Link from "next/link";
import { useState } from "react";
import { ConfirmDialog } from "@/src/components/confirm-dialog";
import { ErrorAlert } from "@/src/components/error-alert";
import { useSession } from "@/src/features/auth/session";
import { EvidenceSection } from "./evidence-section";
import { FactsSection } from "./facts-section";
import { ProfileForm } from "./profile-form";
import { useProfile } from "./use-profile";

function Dashboard() {
  const state = useProfile();
  const [confirmDelete, setConfirmDelete] = useState(false);
  return (
    <>
      {!confirmDelete && <ErrorAlert message={state.error} />}
      {!confirmDelete && state.error && <button type="button" onClick={state.retry} disabled={state.retryBusy}>Retry loading</button>}
      {state.profile === undefined && !state.error && <p role="status">Loading profile…</p>}
      {state.profile === null && <p>No profile yet</p>}
      {state.profile !== undefined && (
        <ProfileForm key={state.profile?.id ?? "new"} profile={state.profile} busy={state.busy} onSave={state.saveProfile} />
      )}
      {state.profile && (
        <>
          <button type="button" onClick={() => { state.clearError(); setConfirmDelete(true); }} disabled={state.busy}>Delete profile</button>
          <FactsSection state={state} />
          <EvidenceSection state={state} />
        </>
      )}
      {confirmDelete && (
        <ConfirmDialog title="Delete profile?" busy={state.busy} confirmDisabled={state.profile === null} onCancel={() => setConfirmDelete(false)}
          onConfirm={() => void state.deleteProfile().then((success) => { if (success) setConfirmDelete(false); })}>
          {state.profile === null
            ? <p role="status">The profile is no longer available. Close this dialog to continue.</p>
            : <p>This permanently deletes your profile, all facts, evidence, and links. This cannot be undone.</p>}
          <ErrorAlert message={state.error} />
          {state.error && <button type="button" onClick={state.retry} disabled={state.retryBusy}>Retry loading</button>}
        </ConfirmDialog>
      )}
    </>
  );
}

export function ProfilePage() {
  const { session, revalidating, refresh } = useSession();
  return (
    <main>
      <p><Link href="/">Home</Link></p>
      <h1>Candidate profile</h1>
      {session.status === "loading" && <p role="status">Checking your session…</p>}
      {session.status === "authenticated" && revalidating && <p role="status">Checking your session…</p>}
      {session.status === "anonymous" && <p role="status">Please sign in to manage your profile.</p>}
      {session.status === "unavailable" && (
        <section>
          <p role="alert">Authentication is temporarily unavailable.</p>
          <button type="button" onClick={() => void refresh()}>Try again</button>
        </section>
      )}
      {session.status === "authenticated" && !session.user.email_verified && (
        <p role="status">Verify your email address to access the application.</p>
      )}
      {session.status === "authenticated" && session.user.email_verified && (
        <div hidden={revalidating}><p><Link href="/jobs">Browse jobs</Link></p><p><Link href="/matches">Find matching jobs</Link></p><Dashboard key={session.user.id} /></div>
      )}
    </main>
  );
}
