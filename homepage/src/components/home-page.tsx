"use client";

import Image from "next/image";
import { useEffect, useState } from "react";
import { Mail } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { LanguageToggle } from "@/components/language-toggle";
import { ageFromBirthdate } from "@/lib/age";
import { copy, type Lang } from "@/lib/content";

const STORAGE_KEY = "jiamin-homepage-lang";

export function HomePage() {
  const [lang, setLang] = useState<Lang>("zh");
  const [age, setAge] = useState<number | null>(null);

  useEffect(() => {
    const saved = window.localStorage.getItem(STORAGE_KEY);
    if (saved === "zh" || saved === "en") setLang(saved);
    setAge(ageFromBirthdate());
  }, []);

  useEffect(() => {
    window.localStorage.setItem(STORAGE_KEY, lang);
    document.documentElement.lang = lang === "zh" ? "zh-CN" : "en";
  }, [lang]);

  const t = copy[lang];
  const displayAge = age ?? ageFromBirthdate();

  return (
    <div className="min-h-full bg-[oklch(0.98_0.01_90)] text-foreground">
      <header className="sticky top-0 z-20 border-b border-border/80 bg-[oklch(0.98_0.01_90)]/90 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-5xl items-center justify-between px-4 sm:px-6">
          <p className="text-sm font-medium tracking-wide">
            {t.name}
            <span className="ml-2 hidden text-muted-foreground sm:inline">
              {t.nameSecondary}
            </span>
          </p>
          <LanguageToggle lang={lang} onChange={setLang} />
        </div>
      </header>

      <main className="mx-auto flex max-w-5xl flex-col gap-10 px-4 py-8 sm:px-6 sm:py-12">
        <section className="grid grid-cols-1 gap-6 md:grid-cols-[160px_1fr] md:items-stretch md:gap-8">
          <div className="relative mx-auto aspect-[3/4] w-36 overflow-hidden rounded-2xl shadow-md ring-1 ring-foreground/10 md:mx-0 md:aspect-auto md:h-full md:min-h-0 md:w-full">
            <Image
              src="/portrait.png"
              alt={t.name}
              fill
              sizes="160px"
              priority
              className="object-cover object-top"
            />
          </div>

          <div className="flex flex-col gap-5">
            <div>
              <h1 className="font-heading text-3xl font-semibold tracking-tight sm:text-4xl">
                {t.name}
              </h1>
              <p className="mt-1 text-muted-foreground">{t.nameSecondary}</p>
              <p className="mt-3 text-sm sm:text-base">
                {t.gender}
                <span className="mx-2 text-border">|</span>
                <span suppressHydrationWarning>{t.ageLabel(displayAge)}</span>
              </p>
              <a
                href={`mailto:${t.email}`}
                className="mt-3 inline-flex items-center gap-2 text-sm text-primary hover:underline"
              >
                <Mail className="size-4" />
                {t.email}
              </a>
            </div>

            <div>
              <h2 className="text-sm font-medium tracking-wide text-muted-foreground">
                {t.educationTitle}
              </h2>
              <ul className="mt-2 space-y-2">
                {t.education.map((item) => (
                  <li
                    key={item.school}
                    className="flex flex-col gap-0.5 sm:flex-row sm:items-baseline sm:justify-between"
                  >
                    <span>{item.school}</span>
                    <span className="text-sm text-muted-foreground">
                      {item.period}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </section>

        <section>
          <h2 className="mb-3 text-lg font-semibold">{t.bioTitle}</h2>
          <div className="max-w-3xl space-y-4 leading-7">
            {t.bio.map((paragraph) => (
              <p key={paragraph}>{paragraph}</p>
            ))}
          </div>
        </section>

        <section className="grid gap-4 sm:grid-cols-2">
          <Card className="sm:col-span-2">
            <CardHeader>
              <CardTitle>{t.cards.courses.title}</CardTitle>
            </CardHeader>
            <CardContent className="flex flex-wrap gap-2">
              {t.cards.courses.items.map((item) => (
                <Badge key={item} variant="secondary">
                  {item}
                </Badge>
              ))}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>{t.cards.skills.title}</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              {t.cards.skills.groups.map((group) => (
                <div key={group.label}>
                  <p className="mb-1.5 text-xs font-medium tracking-wide text-muted-foreground">
                    {group.label}
                  </p>
                  <div className="flex flex-wrap gap-1.5">
                    {group.items.map((item) => (
                      <Badge key={item} variant="outline">
                        {item}
                      </Badge>
                    ))}
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>

          <div className="flex flex-col gap-4">
            <Card>
              <CardHeader>
                <CardTitle>{t.cards.certificates.title}</CardTitle>
              </CardHeader>
              <CardContent className="flex flex-wrap gap-2">
                {t.cards.certificates.items.map((item) => (
                  <Badge key={item} variant="secondary">
                    {item}
                  </Badge>
                ))}
              </CardContent>
            </Card>

            <Card className="flex-1">
              <CardHeader>
                <CardTitle>{t.cards.mbti.title}</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3">
                {t.cards.mbti.mix.map((item) => (
                  <div key={item.type} className="space-y-1">
                    <div className="flex items-baseline justify-between gap-3 text-sm">
                      <span className="font-medium">{item.type}</span>
                      <span className="text-muted-foreground">
                        {t.cards.mbti.timeLabel(item.percent)}
                      </span>
                    </div>
                    <div className="h-1.5 overflow-hidden rounded-full bg-muted">
                      <div
                        className="h-full rounded-full bg-foreground/80"
                        style={{ width: `${item.percent}%` }}
                      />
                    </div>
                  </div>
                ))}
              </CardContent>
            </Card>
          </div>

          <Card className="sm:col-span-2">
            <CardHeader>
              <CardTitle>{t.cards.internships.title}</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              {t.cards.internships.items.map((item) => (
                <div
                  key={`${item.org}-${item.period}`}
                  className="border-b border-border/70 pb-4 last:border-0 last:pb-0"
                >
                  <div className="flex flex-col gap-1 sm:flex-row sm:items-baseline sm:justify-between">
                    <p className="font-medium">
                      {item.org}
                      <span className="mx-2 text-muted-foreground">·</span>
                      <span className="font-normal">{item.role}</span>
                    </p>
                    <p className="text-sm text-muted-foreground">
                      {item.period}
                    </p>
                  </div>
                  <p className="mt-1 text-sm leading-6 text-muted-foreground">
                    {item.summary}
                  </p>
                </div>
              ))}
            </CardContent>
          </Card>

          <Card className="sm:col-span-2">
            <CardHeader>
              <CardTitle>{t.cards.interests.title}</CardTitle>
            </CardHeader>
            <CardContent className="flex flex-wrap gap-2">
              {t.cards.interests.items.map((item) => (
                <Badge key={item} variant="outline">
                  {item}
                </Badge>
              ))}
            </CardContent>
          </Card>
        </section>
      </main>

      <footer className="border-t border-border/80 py-6 text-center text-xs text-muted-foreground">
        © {new Date().getFullYear()} {t.footer}
      </footer>
    </div>
  );
}
