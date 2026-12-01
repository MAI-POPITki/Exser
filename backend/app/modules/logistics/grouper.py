import math
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class GeoOrder:
    order_id: int
    latitude: float
    longitude: float
    scheduled_at: datetime


@dataclass
class OrderGroup:
    group_id: int
    orders: list[GeoOrder]
    centroid_lat: float
    centroid_lon: float


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    earth_radius_km = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(d_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    )
    return 2 * earth_radius_km * math.atan2(math.sqrt(a), math.sqrt(1 - a))


class OrderGrouper(ABC):
    """Abstract interface for spatial-temporal order batching (P2 Google OR-Tools ready)."""

    @abstractmethod
    def group_orders(
        self,
        orders: list[GeoOrder],
        max_distance_km: float = 3.0,
        max_time_diff_minutes: int = 90,
    ) -> list[OrderGroup]:
        raise NotImplementedError


class HaversineOrderGrouper(OrderGrouper):
    """Greedy Haversine distance + time-window order grouper for P0."""

    def group_orders(
        self,
        orders: list[GeoOrder],
        max_distance_km: float = 3.0,
        max_time_diff_minutes: int = 90,
    ) -> list[OrderGroup]:
        if not orders:
            return []

        sorted_orders = sorted(orders, key=lambda item: item.scheduled_at)
        groups: list[list[GeoOrder]] = []

        for order in sorted_orders:
            placed = False
            for group in groups:
                anchor = group[0]
                dist_km = haversine_km(
                    anchor.latitude,
                    anchor.longitude,
                    order.latitude,
                    order.longitude,
                )
                time_diff_min = abs((order.scheduled_at - anchor.scheduled_at).total_seconds()) / 60
                if dist_km <= max_distance_km and time_diff_min <= max_time_diff_minutes:
                    group.append(order)
                    placed = True
                    break
            if not placed:
                groups.append([order])

        result: list[OrderGroup] = []
        for idx, group in enumerate(groups, start=1):
            centroid_lat = sum(o.latitude for o in group) / len(group)
            centroid_lon = sum(o.longitude for o in group) / len(group)
            result.append(
                OrderGroup(
                    group_id=idx,
                    orders=group,
                    centroid_lat=round(centroid_lat, 6),
                    centroid_lon=round(centroid_lon, 6),
                )
            )
        return result
