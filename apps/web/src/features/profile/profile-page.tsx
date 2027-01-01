"use client";

import Link from "next/link";
import { useState } from "react";
import { ConfirmDialog } from "@/src/components/confirm-dialog";
import { ErrorAlert } from "@/src/components/error-alert";
import { Alert } from "@/src/components/ui/alert";
import { Button } from "@/src/components/ui/button";
import { Card } from "@/src/components/ui/card";
import { Skeleton } from "@/src/components/ui/skeleton";
import { unavailableMessage, useSession } from "@/src/features/auth/session";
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
      {!confirmDelete && state.error && (
        <div className="form-actions">
          <Button variant="outline" onClick={state.retry} disabled={state.retryBusy}>Retry loading</Button>
        </div>
      )}
      {state.profile === undefined && !state.error && (
        <div className="space-y-3" aria-label="Loading profile">
          <p role="status">Loading profile…</p>
          <Skeleton className="h-24 w-full" />
          <Skeleton className="h-36 w-full" />
        </div>
      )}
      {state.profile === null && (
        <Card className="empty-state">
          <h2 className="m-0 text-lg font-semibold">No profile yet</h2>
          <p className="mb-0">Create your profile to organize candidate-confirmed facts for later analysis.</p>
        </Card>
      )}
      {state.profile !== undefined && (
        <ProfileForm key={state.profile?.id ?? "new"} profile={state.profile} busy={state.busy} onSave={state.saveProfile} />
      )}
      {state.profile && (
        <>
          <div className="form-actions">
            <Button variant="destructive" onClick={() => { state.clearError(); setConfirmDelete(true); }} disabled={state.busy}>
              Delete profile
            </Button>
            {state.busy && <span role="status">Saving your changes…</span>}
          </div>
          <section className="page-section" aria-label="Profile facts and evidence">
          <FactsSection state={state} />
          <EvidenceSection state={state} />
          </section>
        </>
      )}
      {confirmDelete && (
        <ConfirmDialog title="Delete profile?" busy={state.busy} confirmDisabled={state.profile === null} onCancel={() => setConfirmDelete(false)}
          onConfirm={() => void state.deleteProfile().then((success) => { if (success) setConfirmDelete(false); })}>
          {state.profile === null
            ? <p role="status">The profile is no longer available. Close this dialog to continue.</p>
            : <p>This permanently deletes your profile, all facts, evidence, and links. This cannot be undone.</p>}
          <ErrorAlert message={state.error} />
          {state.error && <Button variant="outline" onClick={state.retry} disabled={state.retryBusy}>Retry loading</Button>}
        </ConfirmDialog>
      )}
    </>
  );
}

export function ProfilePage() {
  const { session, revalidating, refresh } = useSession();
  return (
    <main>
      <header className="page-heading">
        <p className="eyebrow">Your information</p>
        <h1>Candidate profile</h1>
        <p>Manage profile details and the facts you choose to confirm. Evidence references are metadata and are not independently validated.</p>
      </header>
      {session.status === "authenticated" && session.user.email_verified && !revalidating && (
        <div className="form-actions mb-5">
          <Button asChild variant="outline"><Link href="/jobs">Browse jobs</Link></Button>
          <Button asChild variant="secondary"><Link href="/matches">Find matching jobs</Link></Button>
        </div>
      )}
      {session.status === "loading" && <p role="status">Checking your session…</p>}
      {session.status === "authenticated" && revalidating && <p role="status">Checking your session…</p>}
      {session.status === "anonymous" && <p role="status">Please sign in to manage your profile.</p>}
      {session.status === "unavailable" && (
        <Alert>
          {unavailableMessage(session.error)}
          {" "}<Button variant="outline" onClick={() => void refresh()}>Try again</Button>
        </Alert>
      )}
      {session.status === "authenticated" && !session.user.email_verified && (
        <p role="status">Verify your email address to access the application.</p>
      )}
      {session.status === "authenticated" && session.user.email_verified && (
        <div hidden={revalidating}><Dashboard key={session.user.id} /></div>
      )}
    </main>
  );
}
