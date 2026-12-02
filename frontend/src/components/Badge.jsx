export function Badge({ value }) {
  const v = String(value || '').toUpperCase();
  let cls = 'bg-slate-100 text-slate-700 border-slate-200';
  if (['HIGH', 'OVERDUE', 'FAILED', 'REJECTED', 'DO_NOT_CONTACT'].includes(v)) {
    cls = 'bg-red-50 text-red-700 border-red-200';
  } else if (['MEDIUM', 'PENDING', 'REQUESTED', 'PARTIAL', 'PAUSED', 'DOCS_PENDING'].includes(v)) {
    cls = 'bg-amber-50 text-amber-700 border-amber-200';
  } else if (['LOW', 'COMPLETED', 'CONFIRMED', 'VERIFIED', 'APPROVED', 'CLOSED_WON', 'OPTED_IN', 'AVAILABLE'].includes(v)) {
    cls = 'bg-emerald-50 text-emerald-700 border-emerald-200';
  } else if (['QUALIFIED', 'TEST_RIDE', 'FINANCE', 'LLM', 'ESTIMATE_SHARED'].includes(v)) {
    cls = 'bg-blue-50 text-blue-700 border-blue-200';
  }
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-md text-xs font-medium border ${cls}`}>
      {value}
    </span>
  );
}
