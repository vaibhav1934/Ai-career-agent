"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Button } from "@/src/components/ui/button";
import { api, requireData } from "@/src/lib/api";
import { nextPage, PAGE_SIZE } from "@/src/lib/pagination";
import type { Evidence, Fact, ProfileActions } from "./use-profile";

type Snapshot = { items: Evidence[]; more: boolean; evidence: Evidence[] };

export function FactLinks({ fact, state }: { fact: Fact; state: ProfileActions }) {
  const { evidence, fail } = state;
  const [selected, setSelected] = useState("");
  const [open, setOpen] = useState(false);
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [loading, setLoading] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const mounted = useRef(false);
  const active = useRef<AbortController | null>(null);
  const latest = useRef<Snapshot | null>(null);
  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; active.current?.abort(); };
  }, []);

  const load = useCallback(async (offset: number) => {
    if (!mounted.current || (offset > 0 && active.current)) return;
    active.current?.abort();
    const controller = new AbortController();
    active.current = controller;
    setLoading(true);
    try {
      const fetchPage = async (pageOffset: number) => requireData(await api.GET("/api/v1/profile/facts/{fact_id}/evidence", {
        params: { path: { fact_id: fact.id }, query: { limit: PAGE_SIZE, offset: pageOffset } },
        cache: "no-store",
        signal: controller.signal,
      }));
      let items: Evidence[];
      let more: boolean;
      let changed = false;
      if (offset === 0) {
        items = await fetchPage(0);
        more = items.length === PAGE_SIZE;
      } else {
        const current = latest.current;
        if (!current || current.evidence !== evidence) return;
        const result = await nextPage(current.items, fetchPage);
        if (result.changed) {
          items = await fetchPage(0);
          more = items.length === PAGE_SIZE;
          changed = true;
        } else {
          items = result.items;
          more = result.more;
        }
      }
      if (!mounted.current || controller.signal.aborted) return;
      const next = { items, more, evidence };
      latest.current = next;
      setSnapshot(next);
      setNotice(changed ? "The linked evidence list changed while loading. It was refreshed; load more again." : null);
    } catch (error) {
      if (mounted.current && !controller.signal.aborted) await fail(error);
    } finally {
      if (active.current === controller) {
        active.current = null;
        if (mounted.current) setLoading(false);
      }
    }
  }, [evidence, fact.id, fail]);

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    void Promise.resolve().then(() => { if (!cancelled) void load(0); });
    return () => {
      cancelled = true;
      active.current?.abort();
    };
  }, [load, open]);

  const visible = snapshot?.evidence === state.evidence ? snapshot : null;
  return (
    <section aria-label={`Evidence links for ${fact.label}`}>
      <h4>Evidence links</h4>
      <label>Evidence for {fact.label}
        <select value={selected} onChange={(event) => setSelected(event.target.value)}>
          <option value="">Select evidence</option>
          {state.evidence.map((item) => <option key={item.id} value={item.id}>{item.title}</option>)}
        </select>
      </label>
      <div className="form-actions">
      <Button type="button" disabled={!selected || state.busy || loading} onClick={() => {
        void state.setLink(fact.id, selected, true).then((success) => {
          if (success && mounted.current) { setOpen(true); void load(0); }
        });
      }}>Link evidence</Button>{" "}
      <Button type="button" variant="outline" disabled={state.busy || loading} onClick={() => {
        if (open) void load(0);
        else setOpen(true);
      }}>Show linked evidence</Button>
      </div>
      {open && loading && <p role="status">Loading linked evidence…</p>}
      {open && !loading && !visible && <p role="status">Linked evidence is not loaded.</p>}
      {notice && <p role="status">{notice}</p>}
      {visible && (
        <ul>
          {visible.items.map((item) => (
            <li key={item.id}>
              {item.title}{" "}
              <Button type="button" variant="ghost" size="sm" disabled={state.busy || loading} onClick={() => {
                void state.setLink(fact.id, item.id, false).then((success) => {
                  if (success && mounted.current) void load(0);
                });
              }} aria-label={`Unlink ${item.title} from ${fact.label}`}>Unlink</Button>
            </li>
          ))}
        </ul>
      )}
      {visible?.more && <Button variant="outline" disabled={state.busy || loading} onClick={() => void load(visible.items.length)}>Load more linked evidence</Button>}
    </section>
  );
}
