import { FavoriteButton } from "../components/FavoriteButton";
import { useAuth } from "../context/AuthContext";
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api/endpoints";
import { EmptyState } from "../components/EmptyState";
import { ErrorState } from "../components/ErrorState";
import { LoadingSpinner } from "../components/LoadingSpinner";
import { Rating } from "../components/Rating";
import type { CompanyDetail, ReviewItem } from "../types";

export function CompanyProfilePage() {
  const { id } = useParams();
  const { user } = useAuth();
  const [company, setCompany] = useState<CompanyDetail | null>(null);
  const [reviews, setReviews] = useState<ReviewItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const companyId = Number(id);
      const [compData, revData] = await Promise.all([
        api.getCompany(companyId),
        api.getReviews({ target_company_id: companyId }),
      ]);
      setCompany(compData);
      setReviews(revData);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось загрузить компанию");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  if (loading) return <LoadingSpinner />;
  if (error || !company) {
    return <ErrorState message={error || "Компания не найдена"} onRetry={loadData} />;
  }

  return (
    <div className="space-y-8">
      {user && <FavoriteButton item={{ kind: "company", target_id: company.id, title: company.name }} />}
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-3xl font-bold text-slate-900">{company.name}</h1>
              {company.is_verified && (
                <span className="rounded bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-700">
                  Проверенная компания
                </span>
              )}
            </div>
            {company.district && (
              <p className="mt-1 text-sm text-slate-600">Район: {company.district}</p>
            )}
          </div>
          <Rating value={company.rating} reviewsCount={company.reviews_count} size="md" />
        </div>

        {company.description && <p className="mt-4 text-base text-slate-700">{company.description}</p>}
      </section>

      <section className="space-y-4">
        <h2 className="text-2xl font-bold text-slate-900">
          Услуги компании ({company.services.length})
        </h2>
        {company.services.length === 0 ? (
          <EmptyState title="У компании пока нет опубликованных услуг" />
        ) : (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {company.services.map((svc) => (
              <Link
                key={svc.id}
                to={`/services/${svc.id}`}
                className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm transition hover:border-brand-500"
              >
                <h3 className="text-lg font-semibold text-slate-900">{svc.title}</h3>
                <p className="mt-1 line-clamp-2 text-sm text-slate-600">{svc.description}</p>
                <p className="mt-3 font-bold text-brand-700">
                  от {svc.price_min.toLocaleString("ru-RU")} ₽
                </p>
              </Link>
            ))}
          </div>
        )}
      </section>

      <section className="space-y-4">
        <h2 className="text-2xl font-bold text-slate-900">Отзывы ({reviews.length})</h2>
        {reviews.length === 0 ? (
          <EmptyState title="Отзывов пока нет" />
        ) : (
          <div className="space-y-3">
            {reviews.map((rev) => (
              <div
                key={rev.id}
                className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
              >
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-slate-900">{rev.author_name}</span>
                  <Rating value={rev.rating} />
                </div>
                {rev.comment && <p className="mt-2 text-sm text-slate-700">{rev.comment}</p>}
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
