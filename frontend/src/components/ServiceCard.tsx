import { Link } from "react-router-dom";
import type { ServiceItem } from "../types";
import { FavoriteButton } from "./FavoriteButton";
import { Rating } from "./Rating";

export function ServiceCard({ service,offer }: { service: ServiceItem;offer?:number }) {
  const priceLabel = service.price_max
    ? `${service.price_min.toLocaleString("ru-RU")} – ${service.price_max.toLocaleString("ru-RU")} ₽`
    : `от ${service.price_min.toLocaleString("ru-RU")} ₽`;

  const providerHref =
    service.provider.type === "company"
      ? `/companies/${service.provider.id}`
      : `/users/${service.provider.id}`;

  return (
    <article className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-5 shadow-sm transition hover:border-brand-500/50 hover:shadow-md">
      <div>
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
          <span className="rounded-full bg-brand-50 px-2.5 py-1 font-medium text-brand-700">
            {service.category.name}
          </span>
          <span
            className={`rounded-full px-2.5 py-1 font-medium ${
              service.is_available
                ? "bg-emerald-50 text-emerald-700"
                : "bg-slate-100 text-slate-600"
            }`}
          >
            {service.is_available ? "Доступно" : "Временно недоступно"}
          </span>
        </div>

        <Link to={`/services/${service.id}`} className="mt-3 block">
          <h3 className="text-lg font-semibold text-slate-900 hover:text-brand-600">
            {service.title}
          </h3>
        </Link>

        <p className="mt-2 line-clamp-2 text-sm text-slate-600">{service.description}</p>
        {service.distance_km != null && <p className="mt-2 text-sm text-slate-600">{service.distance_km.toLocaleString("ru-RU")} км от выбранной точки</p>}
      </div>

      <div className="mt-5 border-t border-slate-100 pt-4">
        <div className="flex items-center justify-between gap-2">
          {offer!=null && <p className="text-emerald-700 text-sm font-bold">FreeSlot от {offer} ₽</p>}
          <p className="text-base font-bold text-slate-900">{priceLabel}</p>
          {service.district && (
            <span className="text-xs text-slate-500">р-н {service.district}</span>
          )}
        </div>

        <div className="mt-3 flex items-center justify-between gap-2 text-sm">
          <Link to={providerHref} className="truncate font-medium text-slate-700 hover:text-brand-600">
            {service.provider.type === "company" ? "Компания: " : ""}
            {service.provider.name}
          </Link>
          <Rating value={service.provider.rating} reviewsCount={service.provider.reviews_count} />
          <FavoriteButton item={{ kind: "service", target_id: service.id, title: service.title }} compact />
        </div>
      </div>
    </article>
  );
}
