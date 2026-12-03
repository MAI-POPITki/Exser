import { useEffect, useRef, useState } from "react";
import { apiRequest } from "../api/client";

export function PrivatePhoto({ path, alt }: { path: string; alt: string }) {
  const container = useRef<HTMLDivElement>(null);
  const [url, setUrl] = useState("");
  const [error, setError] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    let objectUrl: string | undefined;
    const load = () => {
      setError(false);
      void apiRequest<Blob>(path, {
        auth: true,
        responseType: "blob",
        signal: controller.signal,
      })
        .then((blob) => {
          if (controller.signal.aborted) return;
          objectUrl = URL.createObjectURL(blob);
          setUrl(objectUrl);
        })
        .catch(() => {
          if (!controller.signal.aborted) setError(true);
        });
    };
    const observer = new IntersectionObserver(([entry]) => {
      if (entry.isIntersecting) {
        observer.disconnect();
        load();
      }
    });
    if (container.current) observer.observe(container.current);
    return () => {
      observer.disconnect();
      controller.abort();
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [path, attempt]);

  return (
    <div ref={container} className="mt-1 min-h-8">
      {url ? (
        <a
          href={url}
          target="_blank"
          rel="noreferrer"
          aria-label="Открыть фото"
        >
          <img
            src={url}
            alt={alt}
            className="max-h-64 max-w-full rounded-lg object-contain"
          />
        </a>
      ) : error ? (
        <button
          type="button"
          onClick={() => setAttempt((value) => value + 1)}
          className="text-sm underline"
        >
          Повторить загрузку фото
        </button>
      ) : (
        <span className="text-sm">Фото…</span>
      )}
    </div>
  );
}
