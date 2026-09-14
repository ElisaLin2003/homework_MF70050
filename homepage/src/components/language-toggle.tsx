"use client";

import { Button } from "@/components/ui/button";
import type { Lang } from "@/lib/content";

export function LanguageToggle({
  lang,
  onChange,
}: {
  lang: Lang;
  onChange: (lang: Lang) => void;
}) {
  return (
    <div
      className="flex items-center rounded-full border border-border bg-background/90 p-0.5 shadow-sm backdrop-blur"
      role="group"
      aria-label="Language"
    >
      <Button
        type="button"
        size="sm"
        variant={lang === "zh" ? "default" : "ghost"}
        className="min-w-12 rounded-full px-3"
        onClick={() => onChange("zh")}
      >
        中文
      </Button>
      <Button
        type="button"
        size="sm"
        variant={lang === "en" ? "default" : "ghost"}
        className="min-w-12 rounded-full px-3"
        onClick={() => onChange("en")}
      >
        EN
      </Button>
    </div>
  );
}
