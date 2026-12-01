export function LoadingSpinner({ label = "Загрузка..." }: { label?: string }) {
  return (
    <div className="flex flex-col items-center justify-center py-12 text-slate-600" role="status">
      <div className="h-8 w-8 animate-spin rounded-full border-4 border-slate-200 border-t-brand-600" />
      <p className="mt-3 text-sm">{label}</p>
    </div>
  );
}
