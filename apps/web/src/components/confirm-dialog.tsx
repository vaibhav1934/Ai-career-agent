"use client";

import { useEffect, useRef } from "react";

export function ConfirmDialog({
  title, children, onConfirm, onCancel, busy, confirmDisabled = false,
}: {
  title: string;
  children: React.ReactNode;
  onConfirm: () => void;
  onCancel: () => void;
  busy: boolean;
  confirmDisabled?: boolean;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = ref.current;
    dialog?.showModal();
    return () => dialog?.close();
  }, []);
  return (
    <dialog ref={ref} aria-labelledby="confirm-title" onCancel={(event) => {
      event.preventDefault();
      if (!busy) onCancel();
    }}>
      <h2 id="confirm-title">{title}</h2>
      {children}
      <button type="button" onClick={onCancel} disabled={busy} autoFocus>Cancel</button>{" "}
      <button type="button" onClick={onConfirm} disabled={busy || confirmDisabled}>Permanently delete</button>
    </dialog>
  );
}
