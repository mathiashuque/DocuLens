import { lang } from "next/root-params";
import Link from "next/link";

import { PRIMARY_BUTTON } from "@/components/ui/button-styles";
import { getDictionary } from "@/lib/i18n/dictionaries";
import { DEFAULT_LOCALE } from "@/lib/i18n/locales";

export default async function DocumentNotFound() {
  const locale = (await lang()) ?? DEFAULT_LOCALE;
  const dict = await getDictionary(locale);
  return (
    <div className="mx-auto flex w-full max-w-xl flex-1 flex-col items-center justify-center gap-4 px-6 py-24 text-center">
      <h1 className="text-2xl font-semibold text-ink">{dict.document.notFoundHeading}</h1>
      <p className="text-ink-muted">{dict.document.notFoundBody}</p>
      <Link
        href={`/${locale}`}
        className={`mt-2 ${PRIMARY_BUTTON}`}
      >
        {dict.document.uploadCta}
      </Link>
    </div>
  );
}
