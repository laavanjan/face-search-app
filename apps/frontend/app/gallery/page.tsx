"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import AuthImage from "@/components/AuthImage";
import { deletePhoto, getLibrary, type LibraryItem } from "@/lib/api";
import { Alert, EmptyState, Icon, PageHeader } from "@/components/ui";
import { useSession } from "@/lib/session";

/** Everyone can browse the library. Only the signed-in admin sees the delete buttons. */
export default function LibraryPage() {
  const { me } = useSession();
  const [items, setItems] = useState<LibraryItem[] | null>(null);
  const [err, setErr] = useState<string | null>(null);

  function load() {
    getLibrary()
      .then((g) => setItems(g.items))
      .catch((e) => setErr(e.message ?? "failed"));
  }

  useEffect(load, []);

  async function remove(photo_id: string) {
    if (!window.confirm("Delete this photo and its face data? This can't be undone.")) return;
    try {
      await deletePhoto(photo_id);
      load();
    } catch (e: any) {
      setErr(e.message ?? "delete failed");
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Library"
        description="All the photos that can be searched."
        actions={items && <span className="badge badge-neutral">{items.length} photo{items.length === 1 ? "" : "s"}</span>}
      />
      {err && <Alert tone="danger">{err}</Alert>}
      {!items && !err && (
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5">
          {Array.from({ length: 10 }, (_, i) => (
            <div key={i} className="card overflow-hidden">
              <div className="skeleton aspect-square" />
              <div className="p-3"><div className="skeleton h-3 w-2/3 rounded" /></div>
            </div>
          ))}
        </div>
      )}
      {items && items.length === 0 && (
        <EmptyState icon="image" title="No photos yet">
          {me ? (
            <><Link href="/upload" className="link">Add some photos</Link> to get started.</>
          ) : (
            "The admin has not added any photos yet."
          )}
        </EmptyState>
      )}
      {items && items.length > 0 && (
        <ul className="grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5">
          {items.map((it) => (
            <li key={it.photo_id} className="card overflow-hidden">
              <AuthImage enlarge url={`/api${it.url}`} alt="photo in the library" className="aspect-square w-full object-cover" />
              <div className="flex items-center justify-between gap-2 p-3 text-xs text-muted">
                <span>{it.face_count} face{it.face_count === 1 ? "" : "s"}</span>
                {me && (
                  <button className="inline-flex items-center gap-1 hover:text-danger" onClick={() => remove(it.photo_id)} aria-label="Delete this photo">
                    <Icon name="trash" className="h-3.5 w-3.5" /> Delete
                  </button>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
