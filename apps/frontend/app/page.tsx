"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import AppealForm from "@/components/AppealForm";
import AuthImage from "@/components/AuthImage";
import Dropzone from "@/components/Dropzone";
import { Alert, EmptyState, Icon, PageHeader, Spinner } from "@/components/ui";
import { getPolicy, publicSearch, type PublicSearch } from "@/lib/api";
import { LIMITATIONS } from "@/lib/limitations";
import { useT } from "@/lib/i18n";

/** Home: anyone can upload a photo of themselves and see which photos they are in. */
export default function FindYourselfPage() {
  const { t } = useT();
  // Never pre-ticked: the visitor confirms the photo is of themselves (ACC-07).
  const [isMe, setIsMe] = useState(false);
  const [enabled, setEnabled] = useState<boolean | null>(null);
  const [busy, setBusy] = useState(false);
  const [res, setRes] = useState<PublicSearch | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [reportFor, setReportFor] = useState<string | null>(null);

  useEffect(() => {
    getPolicy()
      .then((p) => setEnabled(!!p.public_search_enabled))
      .catch(() => setEnabled(true));
  }, []);

  async function run(f: File) {
    if (!isMe) return;
    setBusy(true);
    setErr(null);
    setRes(null);
    try {
      setRes(await publicSearch(f, true));
    } catch (e: any) {
      setErr(e.message ?? "search failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <PageHeader title={t("search.title")} description={t("search.lead")} />

      <section className="card space-y-5 p-5 sm:p-6">
        {enabled === false ? (
          <Alert tone="info" title="Search is not open yet">
            The owner has not switched on public search. Please check back later.
          </Alert>
        ) : (
          <>
            <label className="choice">
              <input type="checkbox" className="mt-0.5" checked={isMe} onChange={(e) => setIsMe(e.target.checked)} />
              <span className="leading-snug">
                <span className="block font-medium text-fg">{t("consent.search")}</span>
                <span className="block text-xs text-muted">
                  Your photo is used for this search only and is not saved.{" "}
                  <Link href="/privacy" className="link">{t("consent.link")}</Link>.
                </span>
              </span>
            </label>

            <Dropzone
              onFile={run}
              disabled={busy || !isMe}
              locked={!isMe}
              label="Choose a clear photo of your face"
              hint="Only you in the photo, facing the camera, good light. JPG, PNG or WebP."
            />
          </>
        )}
        {busy && (
          <div role="status" className="flex items-center gap-2 text-sm text-muted">
            <Spinner /> Searching…
          </div>
        )}
        {err && <Alert tone="danger">{err}</Alert>}
      </section>

      {res && (
        <section className="space-y-4" aria-label="Results">
          {res.matches.length === 0 ? (
            <EmptyState icon="search" title="No photos found">
              We couldn&apos;t find you in these photos. Try a clearer photo of your face, taken straight on.
            </EmptyState>
          ) : (
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <h2 className="text-xl font-semibold tracking-tight text-fg">
                You appear in {res.matches.length} photo{res.matches.length === 1 ? "" : "s"}
              </h2>
              <p className="text-xs text-muted">Matches can be wrong, so check each one yourself.</p>
            </div>
          )}

          {res.matches.length > 0 && (
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
              {res.matches.map((m) => (
                <div key={m.photo_id} className="card overflow-hidden">
                  <AuthImage enlarge url={`/api${m.url}`} alt="a photo you may appear in" className="aspect-square w-full object-cover" />
                  <div className="space-y-1 p-3 text-xs">
                    <div className="font-medium text-fg">{Math.round(m.score * 100)}% similar</div>
                    <button
                      className="inline-flex min-h-[32px] items-center gap-1.5 text-muted underline-offset-2 hover:text-danger hover:underline"
                      aria-expanded={reportFor === m.photo_id}
                      onClick={() => setReportFor(reportFor === m.photo_id ? null : m.photo_id)}
                    >
                      <Icon name="flag" className="h-3.5 w-3.5" /> Wrong match, or remove this photo
                    </button>
                    {reportFor === m.photo_id && <AppealForm compact photoId={m.photo_id} />}
                  </div>
                </div>
              ))}
            </div>
          )}

          <details className="rounded-xl bg-sunken px-4 py-3 text-xs text-muted">
            <summary className="cursor-pointer font-medium text-fg">How reliable is this?</summary>
            <ul className="mt-2 list-disc space-y-0.5 pl-5">
              {(res.limitations?.length ? res.limitations : LIMITATIONS).map((l) => (
                <li key={l}>{l}</li>
              ))}
            </ul>
          </details>
        </section>
      )}
    </div>
  );
}
