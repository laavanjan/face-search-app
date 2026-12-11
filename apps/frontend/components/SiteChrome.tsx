"use client";

import { useT } from "@/lib/i18n";

/** Skip link for keyboard and screen-reader users. */
export function SkipLink() {
  const { t } = useT();
  return (
    <a href="#main" className="skip-link">
      {t("skip")}
    </a>
  );
}
