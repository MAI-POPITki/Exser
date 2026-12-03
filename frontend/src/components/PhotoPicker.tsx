import { useId, useState } from "react";

export interface PickedPhoto {
  name: string;
  data: string;
}

async function preparePhoto(file: File): Promise<PickedPhoto> {
  if (
    !["image/jpeg", "image/png", "image/webp"].includes(file.type) ||
    file.size > 12 * 1024 ** 2
  ) {
    throw new Error("Выберите JPG, PNG или WebP размером до 12 МБ.");
  }
  const image = await createImageBitmap(file);
  try {
    const canvas = document.createElement("canvas");
    let scale = Math.min(1, 1500 / Math.max(image.width, image.height));
    for (let attempt = 0; attempt < 4; attempt++) {
      canvas.width = Math.max(1, Math.round(image.width * scale));
      canvas.height = Math.max(1, Math.round(image.height * scale));
      const context = canvas.getContext("2d");
      if (!context) break;
      context.fillStyle = "white";
      context.fillRect(0, 0, canvas.width, canvas.height);
      context.drawImage(image, 0, 0, canvas.width, canvas.height);
      const data = canvas.toDataURL("image/jpeg", 0.79).split(",")[1];
      if (data && data.length <= 1_024_000) return { name: file.name, data };
      scale *= 0.75;
    }
  } finally {
    image.close();
  }
  throw new Error("Не удалось уменьшить фото.");
}

export function PhotoPicker({
  photos,
  onChange,
  onProcessing,
  limit,
  disabled,
}: {
  photos: PickedPhoto[];
  onChange: (photos: PickedPhoto[]) => void;
  onProcessing: (processing: boolean) => void;
  limit: number;
  disabled?: boolean;
}) {
  const id = useId();
  const [processing, setProcessing] = useState(false);
  const [error, setError] = useState("");

  async function add(files: File[]) {
    if (files.length > limit - photos.length) {
      setError(`Можно прикрепить не больше ${limit} фото.`);
      return;
    }
    setError("");
    setProcessing(true);
    onProcessing(true);
    try {
      const prepared = [];
      for (const file of files) prepared.push(await preparePhoto(file));
      onChange([...photos, ...prepared]);
    } catch (err) {
      setError(
        err instanceof Error && err.name === "Error"
          ? err.message
          : "Не удалось открыть фото.",
      );
    } finally {
      setProcessing(false);
      onProcessing(false);
    }
  }

  return (
    <div className="space-y-2">
      {photos.length < limit && (
        <label
          htmlFor={id}
          className="inline-flex cursor-pointer items-center rounded-lg border border-slate-300 px-3 py-1.5 text-sm text-brand-700 focus-within:ring-2 focus-within:ring-brand-500"
        >
          {processing ? "Готовим фото…" : "Прикрепить фото"}
          <input
            id={id}
            type="file"
            accept="image/jpeg,image/png,image/webp"
            multiple={limit > 1}
            disabled={disabled || processing}
            className="sr-only"
            onChange={(event) => {
              const files = Array.from(event.currentTarget.files ?? []);
              event.currentTarget.value = "";
              if (files.length) void add(files);
            }}
          />
        </label>
      )}
      {photos.length > 0 && (
        <ul className="flex flex-wrap gap-2">
          {photos.map((photo, index) => (
            <li
              key={index}
              className="flex items-center gap-2 rounded-lg border border-slate-200 bg-white p-2 text-sm text-slate-700"
            >
              <img
                src={`data:image/jpeg;base64,${photo.data}`}
                alt=""
                className="h-10 w-10 rounded object-cover"
              />
              <span className="max-w-32 truncate">{photo.name}</span>
              <button
                type="button"
                disabled={disabled || processing}
                onClick={() =>
                  onChange(photos.filter((_, position) => position !== index))
                }
                className="px-1 text-slate-600 hover:text-red-700"
                aria-label={`Удалить фото ${photo.name}`}
              >
                ×
              </button>
            </li>
          ))}
        </ul>
      )}
      {error && (
        <p className="text-sm text-red-700" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}
