"use client";

import { useEffect, useState } from "react";
import AuthImage from "@/components/AuthImage";
import Dropzone from "@/components/Dropzone";
import { Alert, EmptyState, PageHeader, Spinner } from "@/components/ui";
import { demoSearch, getDemoSamples, getHealth, publicSearch, type PublicSearch } from "@/lib/api";
import { useT } from "@/lib/i18n";

/** Home: anyone can upload a face photo and see which library photos it appears in. */
export default function FindYourselfPage() {
  const { t } = useT();
  const [enabled, setEnabled] = useState<boolean | null>(null);
  const [busy, setBusy] = useState(false);
  const [res, setRes] = useState<PublicSearch | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [samples, setSamples] = useState<string[]>([]);
  // The sample behind the current results, or null when the visitor's own photo was used.
  const [sample, setSample] = useState<string | null>(null);

  useEffect(() => {
    getHealth()
      .then((h) => setEnabled(h.public_search_enabled))
      .catch(() => setEnabled(true));
    getDemoSamples()
      .then((d) => setSamples(d.samples))
      .catch(() => setSamples([]));
  }, []);

  async function search(id: string | null, request: () => Promise<PublicSearch>) {
    setSample(id);
    setBusy(true);
    setErr(null);
    setRes(null);
    try {
      setRes(await request());
    } catch (e: any) {
      setErr(e.message ?? "search failed");
    } finally {
      setBusy(false);
    }
  }

  function run(f: File) {
    search(null, () => publicSearch(f));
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
            <Dropzone
              onFile={run}
              disabled={busy}
              label="Choose a clear photo of your face"
              hint="Facing the camera, good light. The photo is not saved. JPG, PNG or WebP."
            />

            {samples.length > 0 && (
              <div className="space-y-2">
                <h2 className="text-sm font-medium text-fg">Or try a demo photo</h2>
                <div className="grid grid-cols-3 gap-2 sm:grid-cols-6">
                  {samples.map((id, i) => (
                    <button
                      key={id}
                      type="button"
                      disabled={busy}
                      aria-pressed={sample === id}
                      aria-label={`Search with demo photo ${i + 1}`}
                      className={`overflow-hidden rounded-lg border disabled:opacity-60 ${sample === id ? "border-accent ring-2 ring-accent" : "border-line"}`}
                      onClick={() => search(id, () => demoSearch(id))}
                    >
                      {/* eslint-disable-next-line @next/next/no-img-element */}
                      <img src={`/api/public/demo/${id}`} alt="" className="aspect-square w-full object-cover object-top" />
                    </button>
                  ))}
                </div>
              </div>
            )}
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
              {sample
                ? "No photo in the library matches this demo photo. Try another one."
                : "We couldn\u2019t find you in these photos. Try a clearer photo of your face, taken straight on."}
            </EmptyState>
          ) : (
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <h2 className="text-xl font-semibold tracking-tight text-fg">
                {sample ? "The demo person appears in" : "You appear in"} {res.matches.length} photo{res.matches.length === 1 ? "" : "s"}
              </h2>
              <p className="text-xs text-muted">Matches can be wrong, so check each one yourself.</p>
            </div>
          )}

          {res.matches.length > 0 && (
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
              {res.matches.map((m) => (
                <div key={m.photo_id} className="card overflow-hidden">
                  <AuthImage enlarge url={`/api${m.url}`} alt={sample ? "a photo the demo person may appear in" : "a photo you may appear in"} className="aspect-square w-full object-cover" />
                  <div className="p-3 text-xs font-medium text-fg">{Math.round(m.score * 100)}% similar</div>
                </div>
              ))}
            </div>
          )}
        </section>
      )}
    </div>
  );
}
