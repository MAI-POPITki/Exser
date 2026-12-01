interface ErrorStateProps {
  message: string;
  onRetry?: () => void;
}

export function ErrorState({ message, onRetry }: ErrorStateProps) {
  return (
    <div
      className="rounded-xl border border-red-200 bg-red-50 px-6 py-8 text-center text-red-900"
      role="alert"
    >
      <p className="text-base font-semibold">Произошла ошибка</p>
      <p className="mt-1 text-sm text-red-700">{message}</p>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="mt-4 rounded-lg bg-red-600 px-4 py-2 text-sm font-medium text-white hover:bg-red-700"
        >
          Повторить
        </button>
      )}
    </div>
  );
}
