import type { Metadata } from "next";

import { UploadForm } from "@/components/UploadForm";
import { UsageAllowance } from "@/components/UsageAllowance";
import { EvidenceDemo } from "@/components/home/EvidenceDemo";
import { Reveal, StaggerGroup, StaggerItem } from "@/components/motion/primitives";
import { getDictionary } from "@/lib/i18n/dictionaries";
import { interpolate } from "@/lib/i18n/interpolate";
import { isLocale, type Locale } from "@/lib/i18n/locales";
import { getSiteUrl } from "@/lib/site-config";

type HomePageProps = {
  params: Promise<{ lang: string }>;
};

export async function generateMetadata({ params }: HomePageProps): Promise<Metadata> {
  const { lang } = await params;
  if (!isLocale(lang)) return {};
  return {
    alternates: {
      canonical: `/${lang}`,
    },
  };
}

export default async function HomePage({ params }: HomePageProps) {
  const { lang: rawLang } = await params;
  const dict = await getDictionary(rawLang);
  const lang = rawLang as Locale;

  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "WebApplication",
    name: "DocuLens",
    url: `${getSiteUrl()}/${lang}`,
    description: dict.home.jsonLdDescription,
    applicationCategory: "BusinessApplication",
    operatingSystem: "Any (web browser)",
    inLanguage: lang,
  };

  return (
    <div className="flex flex-1 flex-col items-center px-6 py-16 sm:py-20">
      <script
        type="application/ld+json"
        // Static, trusted marketing fields only — never uploaded-document or
        // user-controlled values. `<` is escaped per Next.js guidance for
        // safely embedding JSON in a script tag.
        dangerouslySetInnerHTML={{
          __html: JSON.stringify(jsonLd).replace(/</g, "\\u003c"),
        }}
      />
      <div className="grid w-full max-w-5xl items-start gap-10 lg:grid-cols-[minmax(0,1fr)_22rem] lg:gap-14">
        <Reveal>
          <h1 className="text-3xl font-semibold tracking-tight text-balance text-ink sm:text-4xl lg:text-5xl">
            {dict.home.heading}
          </h1>
          <p className="mt-4 max-w-xl text-base leading-7 text-ink-muted">{dict.home.subheading}</p>

          <div className="mt-8 max-w-xl rounded-card border border-hairline bg-surface p-6 shadow-card">
            <UploadForm dict={dict} lang={lang} />
            <div className="mt-3">
              <UsageAllowance dict={dict.usage} lang={lang} />
            </div>
          </div>
        </Reveal>

        <EvidenceDemo
          question={dict.home.motifQuestion}
          quote={dict.home.motifQuote}
          answer={dict.home.motifAnswer}
          pageLabel={interpolate(dict.questions.evidencePageLabel, { page: 12 })}
        />
      </div>

      <Reveal delay={0.12} className="mt-14 w-full max-w-5xl">
        <StaggerGroup as="ul" className="grid gap-6 sm:grid-cols-3">
          {dict.home.steps.map((item) => (
            <StaggerItem as="li" key={item.step}>
              <div className="flex h-full flex-col gap-1.5 border-t-2 border-accent/25 pt-3">
                <p className="text-xs font-semibold tracking-wide text-accent-strong">
                  {interpolate(dict.home.stepLabel, { step: item.step })}
                </p>
                <p className="text-sm font-semibold text-ink">{item.title}</p>
                <p className="text-sm leading-6 text-ink-muted">{item.description}</p>
              </div>
            </StaggerItem>
          ))}
        </StaggerGroup>
      </Reveal>
    </div>
  );
}
