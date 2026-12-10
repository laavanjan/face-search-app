"use client";

import { useState } from "react";
import Link from "next/link";
import ConsentCheck from "@/components/ConsentCheck";
import Dropzone, { MAX_BATCH } from "@/components/Dropzone";
import { Icon, PageHeader, Spinner } from "@/components/ui";
import { uploadPhoto, type UploadResponse } from "@/lib/api";
import { useT } from "@/lib/i18n";
import { useSession } from "@/lib/session";

type BatchItem = {
  name: string;
  state: "waiting" | "uploading" | "done" | "error";
  result?: UploadResponse;
  error?: string;
};

/** Step 1 of 2: put photos in the library. */
export default function AddPhotosPage() {
  const { ready, can } = useSession();
  const { t } = useT();
  const [busy, setBusy] = useState(false);
  const [consent, setConsent] = useState(false);
  // Off unless ticked: age is never guessed from faces (ACC-05).
  const [minors, setMinors] = useState(false);
  const [guardian, setGuardian] = useState(false);
  const [items, setItems] = useState<BatchItem[]>([]);

  const ok = consent && (!minors || guardian);
  const finished = items.length > 0 && items.every((i) => i.state === "done" || i.state === "error");
  const added = items.filter((i) => i.state === "done").length;
  const failed = items.filter((i) => i.state === "error").length;
  const waitingForApproval = items.some((i) => i.result?.review_status === "pending");

  // Photos go up one at a time with the same answers for the whole batch.
  async function handleMany(files: File[]) {
    setBusy(true);
    setItems(files.map((f) => ({ name: f.name, state: "waiting" as const })));
    const patch = (i: number, p: Partial<BatchItem>) =>
      setItems((cur) => cur.map((it, j) => (j === i ? { ...it, ...p } : it)));
    for (let i = 0; i < files.length; i++) {
      patch(i, { state: "uploading" });
      try {
        const r = await uploadPhoto(files[i], consent, { present: minors, guardianConsent: guardian });
        patch(i, { state: "done", result: r });
      } catch (e: any) {
        patch(i, { state: "error", error: e.message ?? "upload failed" });
      }
    }
    setBusy(false);
  }

  return (
    <div className="mx-auto max-w-2xl">
      <PageHeader title={t("index.title")} description={t("index.lead")} />

      <section className="card space-y-5 p-5 sm:p-6">
        {ready && !can("photos:write") ? (
          <div className="flex flex-col items-center py-8 text-center">
            <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-sunken text-subtle">
              <Icon name="lock" className="h-5 w-5" />
            </div>
            <p className="text-muted">{t("index.signin")}</p>
            <Link href="/signin" className="btn mt-4">{t("nav.signin")}</Link>
          </div>
        ) : (
          <>
            <div className="space-y-3">
              <ConsentCheck purpose="index" checked={consent} onChange={setConsent} />
              <label className="choice">
                <input type="checkbox" className="mt-0.5" checked={minors} onChange={(e) => setMinors(e.target.checked)} />
                <span className="leading-relaxed">{t("minors.question")}</span>
              </label>
              {minors && (
                <label className="choice ml-6">
                  <input type="checkbox" className="mt-0.5" checked={guardian} onChange={(e) => setGuardian(e.target.checked)} />
                  <span className="leading-relaxed">{t("minors.guardian")}</span>
                </label>
              )}
            </div>

            <Dropzone
              onFiles={handleMany}
              disabled={busy || !ok}
              locked={!ok}
              hint={`JPG, PNG or WebP. Up to ${MAX_BATCH} photos at a time.`}
            />

            {busy && (
              <div role="status" className="flex items-center gap-2 text-sm text-muted">
                <Spinner /> {t("index.busy")} ({items.filter((i) => i.state === "done" || i.state === "error").length} of {items.length})
              </div>
            )}

            {items.length > 0 && (
              <ul className="divide-y divide-line rounded-xl border border-line text-sm" aria-label="Upload results">
                {items.map((it, i) => (
                  <li key={`${it.name}-${i}`} className="flex items-center justify-between gap-3 px-3 py-2">
                    <span className="min-w-0 truncate text-fg">{it.name}</span>
                    <span className="shrink-0 text-xs">
                      {it.state === "waiting" && <span className="text-subtle">Waiting</span>}
                      {it.state === "uploading" && <span className="text-subtle">Uploading…</span>}
                      {it.state === "done" && (
                        <span className="inline-flex items-center gap-1 text-success">
                          <Icon name="check" className="h-3.5 w-3.5" />
                          {it.result!.faces.length === 1 ? "1 face" : `${it.result!.faces.length} faces`}
                        </span>
                      )}
                      {it.state === "error" && (
                        <span className="text-danger" title={it.error}>
                          {/no face/i.test(it.error ?? "") ? "No face found" : "Couldn't add"}
                        </span>
                      )}
                    </span>
                  </li>
                ))}
              </ul>
            )}

            {finished && (
              <div role="status" className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-accent/5 p-4">
                <p className="text-sm text-fg">
                  <strong>{added}</strong> photo{added === 1 ? "" : "s"} added
                  {failed > 0 && <> · {failed} couldn&apos;t be used</>}.
                  {waitingForApproval && (
                    <> They can be searched once approved on the <Link href="/review" className="link">Review</Link> page.</>
                  )}
                </p>
                {added > 0 && (
                  <Link href="/search" className="btn">
                    Find photos of me <Icon name="arrowRight" />
                  </Link>
                )}
              </div>
            )}
          </>
        )}
      </section>

      <p className="mt-4 flex items-start gap-2 text-xs text-subtle">
        <Icon name="shield" className="mt-0.5 h-3.5 w-3.5 shrink-0" />
        <span>
          {t("index.scope")} <Link href="/privacy" className="link">{t("consent.link")}</Link>.
        </span>
      </p>
    </div>
  );
}
