"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import AuthImage from "@/components/AuthImage";
import { deletePhoto, getGallery, type GalleryItem } from "@/lib/api";
import { Alert, EmptyState, Icon, PageHeader, StatusBadge } from "@/components/ui";
import { useSession } from "@/lib/session";

/** Every photo that has been added, with a way to remove any of them. */
export default function LibraryPage() {
  const { ready, me, can } = useSession();
  const [items, setItems] = useState<GalleryItem[] | null>(null);
  const [err, setErr] = useState<string | null>(null);

  function load() {
    getGallery()
      .then((g) => setItems(g.items))
      .catch((e) => setErr(e.message ?? "failed"));
  }

  useEffect(() => {
    if (me) load();
  }, [me]);

  async function remove(photo_id: string) {
    if (!window.confirm("Delete this photo and its face data? This can't be undone.")) return;
    try {
      await deletePhoto(photo_id, "Removed by the owner");
      load();
    } catch (e: any) {
      setErr(e.message ?? "delete failed");
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Your library"
        description="Every photo you have added. Photos are removed automatically after a set time, or you can delete them here."
        actions={items && <span className="badge badge-neutral">{items.length} photo{items.length === 1 ? "" : "s"}</span>}
      />
      {ready && !me && (
        <EmptyState icon="lock" title="Sign in to see your library">
          <Link href="/signin" className="link">Sign in</Link> with your access key.
        </EmptyState>
      )}
      {err && <Alert tone="danger">{err}</Alert>}
      {me && !items && !err && (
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
          <Link href="/upload" className="link">Add some photos</Link> to get started.
        </EmptyState>
      )}
      {items && items.length > 0 && (
        <ul className="grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5">
          {items.map((it) => (
            <li key={it.photo_id} className="card overflow-hidden">
              <div className="relative">
                <AuthImage enlarge photoId={it.photo_id} alt="photo in your library" className="aspect-square w-full object-cover" />
                {it.review_status !== "approved" && (
                  <div className="absolute left-2 top-2 rounded-full bg-surface/90 shadow-sm backdrop-blur">
                    <StatusBadge status={it.review_status} />
                  </div>
                )}
              </div>
              <div className="flex items-center justify-between gap-2 p-3 text-xs text-muted">
                <span>{it.face_count} face{it.face_count === 1 ? "" : "s"}</span>
                {can("photos:delete") && (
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
