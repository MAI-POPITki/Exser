import { PhotoPicker, type PickedPhoto } from "../components/PhotoPicker";
import { useEffect, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api/endpoints";
import type { Category } from "../types";

export function NewTaskPage() {
  const navigate = useNavigate();
  const [categories, setCategories] = useState<Category[]>([]);

  // AI Draft state
  const [provider,setProvider]=useState("");
  const [aiPrompt, setAiPrompt] = useState("");
  const [aiLoading, setAiLoading] = useState(false);
  const [aiError, setAiError] = useState<string | null>(null);
  const [aiChecklist, setAiChecklist] = useState<string[]>([]);

  // Form fields
  const [categoryId, setCategoryId] = useState("");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [budget, setBudget] = useState("");
  const [district, setDistrict] = useState("");
  const [scheduledDate, setScheduledDate] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void api.getCategories().then((cats) => {
      setCategories(cats);
      if (cats.length > 0 && !categoryId) {
        setCategoryId(String(cats[0].id));
      }
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleGenerateAI = async () => {
    if (aiPrompt.trim().length < 5) {
      setAiError("Опишите задачу хотя бы в нескольких словах.");
      return;
    }
    setAiLoading(true);
    setAiError(null);
    try {
      const draft = await api.generateTaskDraft(aiPrompt.trim());
      setProvider(draft.provider);
      setTitle(draft.title);
      setDescription(draft.description);
      setBudget(String(draft.estimated_budget));
      if (draft.category_id) {
        setCategoryId(String(draft.category_id));
      }
      setAiChecklist(draft.checklist);
    } catch (err) {
      setAiError(err instanceof Error ? err.message : "Не удалось сгенерировать черновик");
    } finally {
      setAiLoading(false);
    }
  };

  const [photos, setPhotos] = useState<PickedPhoto[]>([]);
  const [preparingPhotos, setPreparingPhotos] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (preparingPhotos || submitting) return;
    setSubmitting(true);
    setError(null);
    try {
      const created = await api.createTask({
        category_id: Number(categoryId),
        photos: photos.map((photo) => photo.data),
        title,
        description,
        budget: budget ? Number(budget) : null,
        district: district.trim() || null,
        scheduled_date: scheduledDate ? new Date(scheduledDate).toISOString() : null,
      });
      navigate(`/tasks/${created.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось опубликовать задание");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-3xl font-bold text-slate-900">Новое задание</h1>
        <p className="mt-1 text-sm text-slate-600">
          Опишите задачу вручную или воспользуйтесь ИИ-помощником для структурирования черновика.
        </p>
      </div>

      {/* AI Helper Block */}
      <section className="rounded-2xl border border-brand-500/30 bg-brand-50/60 p-6">
        <h2 className="text-lg font-semibold text-brand-700">Заполнить с помощью ИИ</h2>
        <p className="text-sm text-slate-600">При подключении модели текст уйдёт внешнему сервису. Не указывайте адрес и контакты. Перед публикацией проверьте черновик.</p>
        {provider && <p>Источник черновика · {provider==="mock"?"Локальный шаблон":provider}</p>}
        <p className="mt-1 text-sm text-slate-600">
          Напишите в свободной форме, что нужно сделать — система подберёт категорию, описание и
          ориентировочный бюджет.
        </p>
        <div className="mt-3 flex flex-col gap-3 sm:flex-row">
          <input
            type="text"
            value={aiPrompt}
            onChange={(e) => setAiPrompt(e.target.value)}
            placeholder="Например: потек кран на кухне, нужно починить сегодня вечером"
            className="flex-1 rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm"
          />
          <button
            type="button"
            disabled={aiLoading}
            onClick={handleGenerateAI}
            className="rounded-xl bg-brand-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-50"
          >
            {aiLoading ? "Генерируем..." : "Заполнить с ИИ"}
          </button>
        </div>
        {aiError && <p className="mt-2 text-sm text-red-700">{aiError}</p>}
        {aiChecklist.length > 0 && (
          <div className="mt-3 rounded-xl bg-white p-3 text-xs text-slate-600">
            <p className="font-semibold text-slate-800">Чек-лист деталей от ИИ:</p>
            <ul className="mt-1 list-inside list-disc space-y-0.5">
              {aiChecklist.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </div>
        )}
      </section>

      {/* Task Form */}
      <form
        onSubmit={handleSubmit}
        className="space-y-5 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
      >
        <div>
          <label className="block text-sm font-medium text-slate-700">Категория</label>
          <select
            required
            value={categoryId}
            onChange={(e) => setCategoryId(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm"
          >
            {categories.map((cat) => (
              <option key={cat.id} value={cat.id}>
                {cat.name}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-sm font-medium text-slate-700">Заголовок задания</label>
          <input
            type="text"
            required
            minLength={3}
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Например: Замена смесителя на кухне"
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-slate-700">Подробное описание</label>
          <textarea
            required
            minLength={10}
            rows={5}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Опишите объём работ, особенности и пожелания..."
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm"
          />
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div>
            <label className="block text-sm font-medium text-slate-700">Бюджет (₽)</label>
            <input
              type="number"
              min={0}
              value={budget}
              onChange={(e) => setBudget(e.target.value)}
              placeholder="2000"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-slate-700">Район</label>
            <input
              type="text"
              value={district}
              onChange={(e) => setDistrict(e.target.value)}
              placeholder="Центральный"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-slate-700">Желаемая дата</label>
            <input
              type="datetime-local"
              value={scheduledDate}
              onChange={(e) => setScheduledDate(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm"
            />
          </div>
        </div>

        {error && (
          <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700" role="alert">
            {error}
          </p>
        )}

        <div>
          <PhotoPicker photos={photos} onChange={setPhotos} onProcessing={setPreparingPhotos} limit={3} disabled={submitting || preparingPhotos} />
          <p className="mt-1 text-xs text-slate-500">До 3 фото. Их увидят все, кто откроет задание.</p>
        </div>
        <button
          type="submit"
          disabled={submitting || preparingPhotos}
          className="rounded-xl bg-brand-600 px-6 py-3 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-50"
        >
          {submitting ? "Публикуем..." : "Опубликовать задание"}
        </button>
      </form>
    </div>
  );
}
