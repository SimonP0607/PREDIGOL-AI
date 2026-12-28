import { fieldVariants } from "@/components/ui/field";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";

const INPUT = cn(fieldVariants(), "mt-1");

/**
 * The password again - and the code when the account has a second factor - before data leaves or is deleted (plan UX, A4) and before the owner links the
 * Telegram where the readers' questions arrive (SEG-043).
 */
export function Reauth({
  needsCode,
  password,
  code,
  setPassword,
  setCode,
  testId = "privacy",
}: {
  needsCode: boolean;
  password: string;
  code: string;
  setPassword: (v: string) => void;
  setCode: (v: string) => void;
  testId?: string;
}) {
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      <label className="block">
        <span className="text-xs text-muted-foreground">{t("legal.privacy.password")}</span>
        <input
          type="password"
          autoComplete="current-password"
          value={password}
          data-testid={`${testId}-password`}
          onChange={(e) => setPassword(e.target.value)}
          className={INPUT}
        />
      </label>
      {needsCode ? (
        <label className="block">
          <span className="text-xs text-muted-foreground">{t("legal.privacy.code")}</span>
          <input
            inputMode="numeric"
            autoComplete="one-time-code"
            value={code}
            data-testid={`${testId}-code`}
            onChange={(e) => setCode(e.target.value.replace(/\s/g, ""))}
            className={INPUT}
          />
        </label>
      ) : null}
    </div>
  );
}
