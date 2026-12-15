import type { BankPeriod, StatementPreview } from "../types/api";

export function statementFitsConsent(preview: StatementPreview, period: BankPeriod): boolean {
  return preview.issues.length === 0
    && preview.rows.length > 0
    && preview.rows.every(row => period.from_date <= row.transaction_date && row.transaction_date <= period.to_date);
}

export function statementMimeType(name: string): string | undefined {
  if (/\.csv$/i.test(name)) return "text/csv";
  if (/\.pdf$/i.test(name)) return "application/pdf";
}
