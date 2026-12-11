import { PageHeader } from "@/components/ui";

export const metadata = { title: "About - Face Search" };

/** Plain-language explanation of the project, open to everyone. */
export default function AboutPage() {
  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <PageHeader
        title="What is this?"
        description="A personal project that finds photos by face. Give it a photo of a face, and it shows the photos in the library where that person appears."
      />

      <section className="card space-y-6 p-5 text-sm leading-relaxed text-muted sm:p-6">
        <div>
          <h2 className="mb-2 text-base font-semibold text-fg">How to use it</h2>
          <ol className="list-decimal space-y-1 pl-5">
            <li>Open &quot;Find yourself&quot;.</li>
            <li>Upload a clear photo of a face, or click a demo photo.</li>
            <li>See the matching photos.</li>
            <li>Open the Library to look at all the photos.</li>
          </ol>
        </div>
        <div>
          <h2 className="mb-2 text-base font-semibold text-fg">How it works</h2>
          <p>The app finds the face, turns it into a list of numbers, and compares those numbers with the faces in the library.</p>
        </div>
        <div>
          <h2 className="mb-2 text-base font-semibold text-fg">Good to know</h2>
          <ul className="list-disc space-y-1 pl-5">
            <li>The photo you search with is not saved.</li>
            <li>Matches can be wrong.</li>
            <li>Everyone can look at the Library, but only the admin can add or delete photos.</li>
          </ul>
        </div>
        <div>
          <h2 className="mb-2 text-base font-semibold text-fg">Built with</h2>
          <p>Next.js, FastAPI, InsightFace and Qdrant.</p>
        </div>
      </section>
    </div>
  );
}
