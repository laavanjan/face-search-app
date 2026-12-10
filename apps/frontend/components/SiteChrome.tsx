"use client";

import Link from "next/link";
import { Icon } from "@/components/ui";
import { useT } from "@/lib/i18n";

/** Skip link for keyboard and screen-reader users (ACC-01). */
export function SkipLink() {
  const { t } = useT();
  return (
    <a href="#main" className="skip-link">
      {t("skip")}
    </a>
  );
}

/** Persistent, plain-language AI disclosure (TRAN-01, ACC-07: not misleading). */
export function AiNotice() {
  const { t } = useT();
  return (
    <div role="note" className="mb-5 flex items-center gap-2 text-xs text-muted">
      <span className="badge badge-warning">AI</span>
      <p>
        {t("banner.body")}{" "}
        <Link href="/privacy" className="link">{t("banner.privacy")}</Link>
      </p>
    </div>
  );
}

export function SiteFooter() {
  const { t } = useT();
  return (
    <footer className="mt-16 border-t border-line">
      <div className="mx-auto flex max-w-6xl flex-col gap-4 px-4 py-8 text-sm text-muted sm:flex-row sm:items-center sm:justify-between sm:px-6">
        <span>Face Search</span>
        <nav aria-label="Footer" className="flex flex-wrap gap-x-5 gap-y-2">
          {[
            ["/privacy", t("banner.privacy")],
            ["/accessibility", t("footer.accessibility")],
            ["/transparency", t("footer.transparency")],
            ["/appeal", t("nav.appeal")],
          ].map(([href, label]) => (
            <Link key={href} href={href} className="underline decoration-line-strong underline-offset-4 hover:text-fg hover:decoration-fg">
              {label}
            </Link>
          ))}
        </nav>
      </div>
    </footer>
  );
}
