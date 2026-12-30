import { filterSalesByLocation } from "./collections.js";
const COP_PER_USD = 4000;
const MILLISECONDS_PER_DAY = 24 * 60 * 60 * 1000;
function round(value) {
    return Math.round((value + Number.EPSILON) * 100) / 100;
}
function sumRevenue(sales, currency) {
    return sales.reduce((total, sale) => total + sale.totalPrice[currency], 0);
}
function isSameDay(a, b) {
    return a.getFullYear() === b.getFullYear() && a.getMonth() === b.getMonth() && a.getDate() === b.getDate();
}
export function calculateDailyRevenue(sales, date, currency) {
    return round(sumRevenue(sales.filter((sale) => isSameDay(sale.timestamp, date)), currency));
}
/**
 * Margin of a location as a percentage. A location that sells below cost gets a negative margin.
 * Sales of an item missing from the menu are left out: with no known cost they would inflate the margin.
 */
export function calculateLocationMargin(sales, menuItems, locationId, currency) {
    const itemsById = new Map(menuItems.map((item) => [item.id, item]));
    let revenue = 0;
    let ingredientCost = 0;
    for (const sale of filterSalesByLocation(sales, locationId)) {
        const item = itemsById.get(sale.itemId);
        if (!item)
            continue;
        revenue += sale.totalPrice[currency];
        ingredientCost += item.ingredientCost[currency] * sale.quantity;
    }
    return revenue === 0 ? 0 : round(((revenue - ingredientCost) / revenue) * 100);
}
export function calculateWasteCost(wasteRecords, locationId, currency) {
    return round(wasteRecords
        .filter((record) => record.locationId === locationId)
        .reduce((total, record) => total + record.cost[currency], 0));
}
export function convertCurrency(amount, fromCurrency, toCurrency) {
    if (fromCurrency === toCurrency)
        return amount;
    return round(fromCurrency === "USD" ? amount * COP_PER_USD : amount / COP_PER_USD);
}
function scoreRevenue(location, revenue, today) {
    const daysSinceOpening = (today.getTime() - new Date(location.openingYear, 0, 1).getTime()) / MILLISECONDS_PER_DAY;
    const operatingDays = Math.max(1, Math.floor(daysSinceOpening));
    return Math.min(40, (revenue / operatingDays / 1000) * 40);
}
function scoreEfficiency(location, salesCount) {
    return location.seatingCapacity > 0 ? Math.min(30, (salesCount / location.seatingCapacity) * 30) : 0;
}
function scoreWaste(wasteCost, revenue) {
    if (wasteCost === 0)
        return 20;
    return revenue === 0 ? 0 : Math.max(0, 20 - (wasteCost / revenue) * 100 * 2);
}
/** Score from 0 to 100. `today` only needs to be given to get a repeatable result. */
export function scoreLocationPerformance(location, sales, wasteRecords, menuItems, today = new Date()) {
    const locationSales = filterSalesByLocation(sales, location.id);
    const revenue = sumRevenue(locationSales, "USD");
    const margin = calculateLocationMargin(sales, menuItems, location.id, "USD");
    return round(scoreRevenue(location, revenue, today) +
        scoreEfficiency(location, locationSales.length) +
        scoreWaste(calculateWasteCost(wasteRecords, location.id, "USD"), revenue) +
        Math.min(10, Math.max(0, margin / 10)));
}
export function rankLocationsByPerformance(locations, sales, wasteRecords, menuItems, today = new Date()) {
    return locations
        .map((location) => ({ location, score: scoreLocationPerformance(location, sales, wasteRecords, menuItems, today) }))
        .sort((a, b) => b.score - a.score);
}
export function countSalesByPaymentMethod(sales) {
    const counts = { Cash: 0, "Credit card": 0, "Debit card": 0, "Digital wallet": 0 };
    for (const sale of sales)
        counts[sale.paymentMethod] += 1;
    return counts;
}
export function calculateAverageTicket(sales, currency) {
    return sales.length === 0 ? 0 : round(sumRevenue(sales, currency) / sales.length);
}
export function findTicketExtremes(sales, currency) {
    const [first, ...rest] = sales.map((sale) => sale.totalPrice[currency]);
    if (first === undefined)
        return null;
    return rest.reduce((extremes, total) => ({ highest: Math.max(extremes.highest, total), lowest: Math.min(extremes.lowest, total) }), { highest: first, lowest: first });
}
export function findTopSellingItems(sales, menuItems, topN) {
    const soldById = new Map();
    for (const sale of sales)
        soldById.set(sale.itemId, (soldById.get(sale.itemId) ?? 0) + sale.quantity);
    return menuItems
        .map((item) => ({ item, totalSold: soldById.get(item.id) ?? 0 }))
        .filter(({ totalSold }) => totalSold > 0)
        .sort((a, b) => b.totalSold - a.totalSold)
        .slice(0, Math.max(0, topN));
}
export function groupWasteByReason(wasteRecords) {
    const groups = {
        Expired: [], "Cooking error": [], "Customer return": [], Damage: [], Other: [],
    };
    for (const record of wasteRecords)
        groups[record.reason].push(record);
    return groups;
}
function summarizeCountry(country, sales, locations) {
    const locationIds = new Set(locations.filter((location) => location.country === country).map(({ id }) => id));
    const countrySales = sales.filter((sale) => locationIds.has(sale.locationId));
    const totalRevenue = { USD: round(sumRevenue(countrySales, "USD")), COP: round(sumRevenue(countrySales, "COP")) };
    const divisor = Math.max(1, locationIds.size);
    return {
        totalLocations: locationIds.size,
        totalRevenue,
        averageRevenuePerLocation: { USD: round(totalRevenue.USD / divisor), COP: round(totalRevenue.COP / divisor) },
        totalSales: countrySales.length,
    };
}
/** The briefing's signature includes the menu, although none of the metrics it asks for needs it. */
export function calculateCountryComparison(sales, locations, _menuItems) {
    return {
        Colombia: summarizeCountry("Colombia", sales, locations),
        USA: summarizeCountry("USA", sales, locations),
    };
}
