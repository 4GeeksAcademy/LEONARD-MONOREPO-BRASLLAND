/** Returns the sales that meet every criterion given. Both dates are inclusive. */
export function filterSales(sales, criteria) {
    const { locationId, itemId, paymentMethod, startDate, endDate } = criteria;
    return sales.filter((sale) => (locationId === undefined || sale.locationId === locationId) &&
        (itemId === undefined || sale.itemId === itemId) &&
        (paymentMethod === undefined || sale.paymentMethod === paymentMethod) &&
        (startDate === undefined || sale.timestamp.getTime() >= startDate.getTime()) &&
        (endDate === undefined || sale.timestamp.getTime() <= endDate.getTime()));
}
export function filterSalesByLocation(sales, locationId) {
    return filterSales(sales, { locationId });
}
export function filterSalesByDateRange(sales, startDate, endDate) {
    return filterSales(sales, { startDate, endDate });
}
export function filterMenuItemsByCategory(items, category) {
    return items.filter((item) => item.category === category);
}
export function filterActiveLocations(locations) {
    return locations.filter((location) => location.status === "Active");
}
export function sortLocationsByCapacity(locations, order) {
    const direction = order === "asc" ? 1 : -1;
    return [...locations].sort((a, b) => (a.seatingCapacity - b.seatingCapacity) * direction);
}
/** Sorts by country, then by city, then from the largest location to the smallest. */
export function sortLocationsByCountryCityAndCapacity(locations) {
    return [...locations].sort((a, b) => a.country.localeCompare(b.country) || a.city.localeCompare(b.city) || b.seatingCapacity - a.seatingCapacity);
}
export function sortMenuItemsByPrice(items, currency, order) {
    const direction = order === "asc" ? 1 : -1;
    return [...items].sort((a, b) => (a.basePrice[currency] - b.basePrice[currency]) * direction);
}
