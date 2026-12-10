"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import AppealForm from "@/components/AppealForm";
import AuthImage from "@/components/AuthImage";
import Dropzone from "@/components/Dropzone";
import { Alert, EmptyState, Icon, PageHeader, Spinner } from "@/components/ui";
import { getPolicy, getSearchCase, searchPhoto, type SearchCase } from "@/lib/api";
import { useSession } from "@/lib/session";
import { useT } from "@/lib/i18n";
import { LIMITATIONS } from "@/lib/limitations";

const WAITING = ["pending_review", "escalated"];

/** Step 2 of 2: upload one face, see the photos it appears in. */
export default function SearchPage() {
  const { ready, can } = useSession();
  const { t } = useT();
  // Nothing is pre-selected: picking one of the two options is the explicit
  // confirmation that the person agreed (ACC-03, ACC-07).
  const [purpose, setPurpose] = useState<"" | "self" | "consenting_person">("");
  const [busy, setBusy] = useState(false);
  const [res, setRes] = useState<SearchCase | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [minThreshold, setMinThreshold] = useState(0.35);
  const [threshold, setThreshold] = useState(0.35);
  const [appealFor, setAppealFor] = useState<string | null>(null);

  const autoReleased = res?.status === "completed" && res.provenance?.human_reviewed === false;
  const waiting = !!res && WAITING.includes(res.status);

  useEffect(() => {
    getPolicy()
      .then((p) => {
        setMinThreshold(p.search_min_threshold);
        setThreshold((v) => Math.max(v, p.search_min_threshold));
      })
      .catch(() => {});
  }, []);

  // When a person has to check the results first, keep looking for the outcome.
  useEffect(() => {
    if (!res || !waiting) return;
    const id = setInterval(() => {
      getSearchCase(res.case_id).then(setRes).catch(() => {});
    }, 5000);
    return () => clearInterval(id);
  }, [res, waiting]);

  async function run(f: File) {
    if (!purpose) return;
    setBusy(true);
    setErr(null);
    setRes(null);
    try {
      setRes(await searchPhoto(f, { limit: 40, threshold, consent: true, purpose }));
    } catch (e: any) {
      setErr(e.message ?? "search failed");
    } finally {
      setBusy(false);
    }
  }

  const options: { value: "self" | "consenting_person"; title: string; sub: string }[] = [
    { value: "self", title: "This is me", sub: "I'm looking for photos of myself." },
    { value: "consenting_person", title: "Someone who agreed", sub: "They know about this search and are fine with it." },
  ];

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <PageHeader title={t("search.title")} description={t("search.lead")} />

      <section className="card space-y-5 p-5 sm:p-6">
        {ready && !can("photos:search") ? (
          <div className="flex flex-col items-center py-8 text-center">
            <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-sunken text-subtle">
              <Icon name="lock" className="h-5 w-5" />
            </div>
            <p className="text-muted">{t("search.signin")}</p>
            <Link href="/signin" className="btn mt-4">{t("nav.signin")}</Link>
          </div>
        ) : (
          <>
            <fieldset>
              <legend className="label mb-2">Whose face is in the photo?</legend>
              <div className="grid gap-3 sm:grid-cols-2">
                {options.map((o) => (
                  <label key={o.value} className="choice">
                    <input type="radio" name="purpose" className="mt-0.5" checked={purpose === o.value} onChange={() => setPurpose(o.value)} />
                    <span className="leading-snug">
                      <span className="block font-medium text-fg">{o.title}</span>
                      <span className="block text-xs text-muted">{o.sub}</span>
                    </span>
                  </label>
                ))}
              </div>
              <p className="hint mt-2">
                Choosing one confirms the person agreed to this search. <Link href="/privacy" className="link">{t("consent.link")}</Link>.
              </p>
            </fieldset>

            <Dropzone
              onFile={run}
              disabled={busy || !purpose}
              locked={!purpose}
              label="Choose a clear photo of one face"
              hint="JPG, PNG or WebP. Front-facing and well lit works best."
            />

            <details className="group text-sm">
              <summary className="cursor-pointer list-none font-medium text-muted marker:hidden hover:text-fg">
                <span className="inline-flex items-center gap-1.5">
                  <Icon name="arrowRight" className="h-3.5 w-3.5 text-subtle transition-transform group-open:rotate-90" />
                  Fine-tune
                </span>
              </summary>
              <div className="mt-3">
                <div className="flex items-baseline justify-between gap-3">
                  <label htmlFor="search-threshold" className="label">How strict?</label>
                  <output htmlFor="search-threshold" className="badge badge-accent font-mono">{threshold.toFixed(2)}</output>
                </div>
                <input
                  id="search-threshold"
                  type="range"
                  min={minThreshold}
                  max={0.9}
                  step={0.01}
                  value={threshold}
                  onChange={(e) => setThreshold(parseFloat(e.target.value))}
                  className="h-2 !w-full cursor-pointer"
                />
                <p className="hint mt-1">Higher means fewer, more certain matches. Lower finds more, with more wrong ones.</p>
              </div>
            </details>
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
          {waiting ? (
            <Alert tone="info" title="Waiting for a person to check the matches">
              {res.status === "escalated" ? "This search was escalated. Nothing is released yet." : "Results show up here as soon as they are checked."}{" "}
              {can("review:decide") && (
                <Link className="link" href={`/review?case=${res.case_id}`}>Open the Review page</Link>
              )}
            </Alert>
          ) : res.status === "stopped" ? (
            <Alert tone="danger">A reviewer stopped this search. No results will be shown.</Alert>
          ) : res.matches.length === 0 ? (
            <EmptyState icon="search" title="No matches found">
              Try a clearer photo, or open <strong>Fine-tune</strong> and lower the strictness. Make sure the photos are added on the{" "}
              <Link href="/" className="link">Add photos</Link> page.
            </EmptyState>
          ) : (
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <h2 className="text-xl font-semibold tracking-tight text-fg">
                {res.matches.length} photo{res.matches.length === 1 ? "" : "s"} found
              </h2>
              <p className="text-xs text-muted">
                {autoReleased ? "Matches can be wrong, so check each one yourself." : "Checked by a person."}
              </p>
            </div>
          )}

          {res.matches.length > 0 && (
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
              {res.matches.map((m) => (
                <div key={m.face_id} className="card overflow-hidden">
                  <AuthImage enlarge photoId={m.photo_id} alt="matching photo" className="aspect-square w-full object-cover" />
                  <div className="space-y-1 p-3 text-xs">
                    <div className="font-medium text-fg">{m.score != null ? `${Math.round(m.score * 100)}% similar` : "Added by a reviewer"}</div>
                    <button
                      className="inline-flex min-h-[32px] items-center gap-1.5 text-muted underline-offset-2 hover:text-danger hover:underline"
                      aria-expanded={appealFor === m.face_id}
                      onClick={() => setAppealFor(appealFor === m.face_id ? null : m.face_id)}
                    >
                      <Icon name="flag" className="h-3.5 w-3.5" /> Not them?
                    </button>
                    {appealFor === m.face_id && (
                      <AppealForm compact photoId={m.photo_id} faceId={m.face_id} caseId={res.case_id} />
                    )}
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
