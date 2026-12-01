interface RatingProps {
  value: number;
  reviewsCount?: number;
  size?: "sm" | "md";
}

export function Rating({ value, reviewsCount, size = "sm" }: RatingProps) {
  const textSize = size === "md" ? "text-base" : "text-sm";
  return (
    <span className={`inline-flex items-center gap-1 font-medium text-slate-800 ${textSize}`}>
      <span className="text-amber-500" aria-hidden="true">
        ★
      </span>
      <span>{value > 0 ? value.toFixed(1) : "Новый"}</span>
      {reviewsCount !== undefined && (
        <span className="font-normal text-slate-500">({reviewsCount})</span>
      )}
    </span>
  );
}
