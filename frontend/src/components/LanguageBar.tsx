import { getLanguageColor } from "../utils/languageMeta";

interface LanguageBarProps {
  languages: Record<string, number>;
  showLegend?: boolean;
}

export function LanguageBar({ languages, showLegend = true }: LanguageBarProps) {
  const entries = Object.entries(languages).sort((a, b) => b[1] - a[1]);
  const total = entries.reduce((sum, [, count]) => sum + count, 0);

  if (total === 0) return null;

  return (
    <div className="w-full space-y-2">
      <div className="flex h-2 w-full overflow-hidden rounded-full bg-white/[0.06]">
        {entries.map(([lang, count]) => {
          const pct = (count / total) * 100;
          return (
            <div
              key={lang}
              title={`${lang}: ${count} file${count > 1 ? "s" : ""} (${pct.toFixed(1)}%)`}
              className="h-full transition-all duration-300"
              style={{
                width: `${pct}%`,
                backgroundColor: getLanguageColor(lang),
              }}
            />
          );
        })}
      </div>

      {showLegend && (
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-[#8b949e]">
          {entries.slice(0, 6).map(([lang, count]) => {
            const pct = ((count / total) * 100).toFixed(0);
            return (
              <span key={lang} className="inline-flex items-center gap-1.5">
                <span
                  className="h-2 w-2 rounded-full"
                  style={{ backgroundColor: getLanguageColor(lang) }}
                />
                <span className="font-medium text-[#c9d1d9]">{lang}</span>
                <span className="text-[#6e7681]">{pct}%</span>
              </span>
            );
          })}
        </div>
      )}
    </div>
  );
}
