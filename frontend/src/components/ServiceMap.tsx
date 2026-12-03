import { useEffect, useRef } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import type { ServiceItem } from "../types";

export type MapPoint = { lat: number; lon: number };

const moscow = { lat: 55.75, lon: 37.62 };
const startZoom = 11;

export default function ServiceMap({
  point,
  services,
  radius,
  onPick,
  onOpenService,
}: {
  point: MapPoint | null;
  services?: ServiceItem[];
  radius?: number;
  onPick: (point: MapPoint) => void;
  onOpenService?: (id: number) => void;
}) {
  const container = useRef<HTMLDivElement>(null);
  const mapRef = useRef<L.Map>();
  const marks = useRef<L.LayerGroup>();
  const pick = useRef(onPick);
  const openService = useRef(onOpenService);
  const start = useRef(point ?? moscow);
  pick.current = onPick;
  openService.current = onOpenService;

  useEffect(() => {
    if (!container.current) return;
    const map = L.map(container.current).setView(
      [start.current.lat, start.current.lon],
      startZoom,
    );
    const layer = L.layerGroup().addTo(map);
    mapRef.current = map;
    marks.current = layer;
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution:
        '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
      maxZoom: 19,
    }).addTo(map);
    map.on("click", (event: L.LeafletMouseEvent) => {
      pick.current({ lat: event.latlng.lat, lon: event.latlng.wrap().lng });
    });
    return () => {
      map.remove();
      mapRef.current = undefined;
      marks.current = undefined;
    };
  }, []);

  useEffect(() => {
    const layer = marks.current;
    if (!layer) return;
    layer.clearLayers();
    if (point) {
      L.circleMarker([point.lat, point.lon], {
        radius: 8,
        color: "#b45309",
        fillOpacity: 0.9,
      }).addTo(layer);
      if (radius)
        L.circle([point.lat, point.lon], {
          radius: radius * 1000,
          color: "#b45309",
          fillOpacity: 0.08,
          interactive: false,
        }).addTo(layer);
    }
    const grouped = new Map<
      string,
      { position: L.LatLngTuple; items: ServiceItem[] }
    >();
    for (const service of services ?? []) {
      if (service.latitude === null || service.longitude === null) continue;
      const key = `${service.latitude}:${service.longitude}`;
      const existing = grouped.get(key);
      if (existing) existing.items.push(service);
      else
        grouped.set(key, {
          position: [service.latitude, service.longitude],
          items: [service],
        });
    }
    for (const { position, items } of grouped.values()) {
      const links = document.createElement("div");
      for (const item of items) {
        const link = document.createElement("a");
        link.href = `/services/${item.id}`;
        link.textContent = item.title;
        link.className = "block py-1 font-medium";
        link.addEventListener("click", (event) => {
          if (
            !openService.current ||
            event.ctrlKey ||
            event.metaKey ||
            event.shiftKey
          )
            return;
          event.preventDefault();
          openService.current(item.id);
        });
        links.append(link);
      }
      L.circleMarker(position, {
        radius: 7 + Math.min(items.length, 6),
        color: "#1d4ed8",
        fillOpacity: 0.75,
      })
        .bindPopup(links)
        .addTo(layer);
    }
  }, [point, radius, services]);

  return (
    <div className="space-y-2">
      <div
        ref={container}
        className="relative z-0 isolate h-64 overflow-hidden rounded-xl border border-slate-200 bg-slate-100 sm:h-80"
        aria-label="Карта Exser"
      />
      <button
        type="button"
        className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm text-brand-700 hover:bg-brand-50"
        onClick={() => {
          const center = mapRef.current?.getCenter().wrap();
          if (center) onPick({ lat: center.lat, lon: center.lng });
        }}
      >
        Выбрать центр карты
      </button>
    </div>
  );
}
