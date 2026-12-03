import { FavoriteButton } from "../components/FavoriteButton";
import { useAuth } from "../context/AuthContext";
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api/endpoints";
import { EmptyState } from "../components/EmptyState";
import { ErrorState } from "../components/ErrorState";
import { LoadingSpinner } from "../components/LoadingSpinner";
import { Rating } from "../components/Rating";
import type { PublicUserProfile, ReviewItem } from "../types";

export function UserProfilePage() {
  const { id } = useParams();
  const { user } = useAuth();
  const [profile, setProfile] = useState<PublicUserProfile | null>(null);
  const [reviews, setReviews] = useState<ReviewItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const userId = Number(id);
      const [userData, revData] = await Promise.all([
        api.getPublicUser(userId),
        api.getReviews({ target_user_id: userId }),
      ]);
      setProfile(userData);
      setReviews(revData);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось загрузить профиль");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  if (loading) return <LoadingSpinner />;
  if (error || !profile) {
    return <ErrorState message={error || "Пользователь не найден"} onRetry={loadData} />;
  }

  return (
    <div className="space-y-8">
      {user && <FavoriteButton item={{ kind: "provider", target_id: profile.id, title: profile.full_name }} />}
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-3xl font-bold text-slate-900">{profile.full_name}</h1>
            <p className="mt-1 text-sm text-slate-600">
              {profile.is_provider ? "Частный исполнитель" : "Пользователь Exser"}
              {profile.district ? ` • Район: ${profile.district}` : ""}
            </p>
          </div>
          <Rating value={profile.rating} reviewsCount={profile.reviews_count} size="md" />
        </div>

        {profile.bio && <p className="mt-4 text-base text-slate-700">{profile.bio}</p>}

        {profile.skills.length > 0 && (
          <div className="mt-4 flex flex-wrap gap-2">
            {profile.skills.map((skill) => (
              <span
                key={skill}
                className="rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-700"
              >
                {skill}
              </span>
            ))}
          </div>
        )}
      </section>

      <section className="space-y-4">
        <h2 className="text-2xl font-bold text-slate-900">Услуги ({profile.services.length})</h2>
        {profile.services.length === 0 ? (
          <EmptyState title="У этого пользователя пока нет опубликованных услуг" />
        ) : (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {profile.services.map((svc) => (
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
