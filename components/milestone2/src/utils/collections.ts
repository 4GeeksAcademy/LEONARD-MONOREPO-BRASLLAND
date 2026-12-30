import type { Currency, Location, MenuCategory, MenuItem, SaleTransaction, SalesFilter, SortOrder } from "../types/index.js";

/** Returns the sales that meet every criterion given. Both dates are inclusive. */
export function filterSales(sales: SaleTransaction[], criteria: SalesFilter): SaleTransaction[] {
  const { locationId, itemId, paymentMethod, startDate, endDate } = criteria;
  return sales.filter(
    (sale) =>
      (locationId === undefined || sale.locationId === locationId) &&
      (itemId === undefined || sale.itemId === itemId) &&
      (paymentMethod === undefined || sale.paymentMethod === paymentMethod) &&
      (startDate === undefined || sale.timestamp.getTime() >= startDate.getTime()) &&
      (endDate === undefined || sale.timestamp.getTime() <= endDate.getTime()),
  );
}

export function filterSalesByLocation(sales: SaleTransaction[], locationId: string): SaleTransaction[] {
  return filterSales(sales, { locationId });
}

export function filterSalesByDateRange(sales: SaleTransaction[], startDate: Date, endDate: Date): SaleTransaction[] {
  return filterSales(sales, { startDate, endDate });
}

export function filterMenuItemsByCategory(items: MenuItem[], category: MenuCategory): MenuItem[] {
  return items.filter((item) => item.category === category);
}

export function filterActiveLocations(locations: Location[]): Location[] {
  return locations.filter((location) => location.status === "Active");
}

export function sortLocationsByCapacity(locations: Location[], order: SortOrder): Location[] {
  const direction = order === "asc" ? 1 : -1;
  return [...locations].sort((a, b) => (a.seatingCapacity - b.seatingCapacity) * direction);
}

/** Sorts by country, then by city, then from the largest location to the smallest. */
export function sortLocationsByCountryCityAndCapacity(locations: Location[]): Location[] {
  return [...locations].sort(
    (a, b) =>
      a.country.localeCompare(b.country) || a.city.localeCompare(b.city) || b.seatingCapacity - a.seatingCapacity,
  );
}

export function sortMenuItemsByPrice(items: MenuItem[], currency: Currency, order: SortOrder): MenuItem[] {
  const direction = order === "asc" ? 1 : -1;
  return [...items].sort((a, b) => (a.basePrice[currency] - b.basePrice[currency]) * direction);
}
