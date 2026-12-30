import assert from "node:assert/strict";
import { test } from "node:test";
import { sampleLocations as locations, sampleMenuItems as menu, sampleSales as sales, sampleWasteRecords as waste } from "../dist/data/sampleData.js";
import * as logic from "../dist/index.js";

const [medellin, miami] = locations;
const today = new Date("2024-03-16T00:00:00");

test("filters by location, inclusive dates, category and status", () => {
  assert.deepEqual(logic.filterSalesByLocation(sales, medellin.id), [sales[0]]);
  assert.deepEqual(logic.filterSalesByDateRange(sales, sales[0].timestamp, sales[1].timestamp), sales);
  assert.deepEqual(logic.filterSalesByDateRange(sales, sales[1].timestamp, today), [sales[1]]);
  assert.deepEqual(logic.filterSales(sales, { locationId: miami.id, paymentMethod: "Credit card" }), []);
  assert.deepEqual(logic.filterMenuItemsByCategory(menu, "Side"), [menu[1]]);
  assert.deepEqual(logic.filterActiveLocations([medellin, { ...miami, status: "Under renovation" }]), [medellin]);
});

test("sorts in both directions without changing the original", () => {
  const original = [...locations];
  assert.deepEqual(logic.sortLocationsByCapacity(locations, "desc"), [miami, medellin]);
  assert.deepEqual(logic.sortLocationsByCapacity([miami, medellin], "asc"), [medellin, miami]);
  assert.deepEqual(logic.sortMenuItemsByPrice(menu, "COP", "asc").map((item) => item.id), ["ITEM-COKE", "ITEM-FRIES", "ITEM-PICANHA-250"]);
  const small = { ...medellin, id: "small", seatingCapacity: 10 };
  assert.deepEqual(logic.sortLocationsByCountryCityAndCapacity([miami, small, medellin]), [medellin, small, miami]);
  assert.deepEqual(locations, original);
});

test("searches with and without a match", () => {
  assert.equal(logic.findLocationById(locations, miami.id), miami);
  assert.equal(logic.findLocationById(locations, "nope"), null);
  assert.equal(logic.findMenuItemByName(menu, "coca-COLA"), menu[2]);
  assert.equal(logic.findMenuItemByName([], "x"), null);
  const sorted = [10, 20, 30, 40, 50].map((seatingCapacity) => ({ ...medellin, seatingCapacity }));
  sorted.forEach((location, index) => assert.equal(logic.binarySearchLocationByCapacity(sorted, location.seatingCapacity), index));
  assert.equal(logic.binarySearchLocationByCapacity(sorted, 35), -1);
  assert.equal(logic.binarySearchLocationByCapacity([], 10), -1);
});

test("calculates revenue, margin, waste and currency", () => {
  assert.equal(logic.calculateDailyRevenue(sales, new Date("2024-03-15T00:00:00"), "USD"), 50.5);
  assert.equal(logic.calculateDailyRevenue(sales, today, "COP"), 0);
  assert.equal(logic.calculateLocationMargin(sales, menu, medellin.id, "USD"), 61.08);
  assert.equal(logic.calculateLocationMargin(sales, menu, medellin.id, "COP"), 61.08);
  assert.equal(logic.calculateLocationMargin([], menu, medellin.id, "USD"), 0);
  assert.equal(logic.calculateLocationMargin([...sales, { ...sales[0], itemId: "unknown" }], menu, medellin.id, "USD"), 61.08);
  assert.equal(logic.calculateWasteCost(waste, medellin.id, "COP"), 4800);
  assert.equal(logic.convertCurrency(18.5, "USD", "COP"), 74000);
  assert.equal(logic.convertCurrency(10000, "COP", "USD"), 2.5);
  assert.equal(logic.convertCurrency(1.239, "USD", "USD"), 1.239);
});

test("scores and ranks locations", () => {
  // 37 USD over 5918 days = 0.00; 1 sale / 80 seats * 30 = 0.375; 20 - 3.243% * 2 = 13.514; 61.08 / 10 = 6.108
  assert.equal(logic.scoreLocationPerformance(medellin, sales, waste, menu, today), 20);
  const busy = Array.from({ length: 200 }, () => ({ ...sales[1], totalPrice: { USD: 100000, COP: 400000000 } }));
  assert.equal(logic.scoreLocationPerformance(miami, busy, [], menu, today), 100);
  assert.deepEqual(logic.rankLocationsByPerformance(locations, sales, waste, menu, today).map(({ location }) => location.id), [miami.id, medellin.id]);
  assert.equal(logic.scoreLocationPerformance({ ...miami, seatingCapacity: 0 }, [], waste, [], today), 20);
});

test("aggregates sales and waste", () => {
  assert.deepEqual(logic.countSalesByPaymentMethod(sales), { Cash: 1, "Credit card": 1, "Debit card": 0, "Digital wallet": 0 });
  assert.equal(logic.calculateAverageTicket(sales, "USD"), 25.25);
  assert.equal(logic.calculateAverageTicket([], "USD"), 0);
  assert.deepEqual(logic.findTicketExtremes(sales, "USD"), { highest: 37, lowest: 13.5 });
  assert.equal(logic.findTicketExtremes([], "USD"), null);
  assert.deepEqual(logic.findTopSellingItems(sales, menu, 1), [{ item: menu[1], totalSold: 3 }]);
  assert.equal(logic.groupWasteByReason(waste).Expired.length, 1);
  assert.deepEqual(logic.groupWasteByReason([]).Damage, []);
  const comparison = logic.calculateCountryComparison(sales, [...locations, { ...miami, id: "LOC-2" }], menu);
  assert.deepEqual(comparison.USA, { totalLocations: 2, totalRevenue: { USD: 13.5, COP: 54000 }, averageRevenuePerLocation: { USD: 6.75, COP: 27000 }, totalSales: 1 });
  assert.equal(logic.calculateCountryComparison([], [], []).Colombia.averageRevenuePerLocation.USD, 0);
});

test("validates every business rule", () => {
  for (const item of menu) assert.deepEqual(logic.validateMenuItem(item), { valid: true, errors: [] });
  const zero = { USD: 0, COP: 1 };
  assert.equal(logic.validateMenuItem({ ...menu[0], name: " ", basePrice: zero, ingredientCost: zero, prepTimeMinutes: 61, isAvailableInColombia: false, isAvailableInUSA: false }).errors.length, 5);
  assert.ok(logic.validateMenuItem({ ...menu[0], prepTimeMinutes: 60 }).valid);
  assert.ok(sales.every((sale) => logic.validateSaleTransaction(sale).valid));
  assert.equal(logic.validateSaleTransaction({ ...sales[0], quantity: Number.NaN, totalPrice: zero, waiterName: "" }).errors.length, 3);
  assert.ok(locations.every((location) => logic.validateLocation(location).valid));
  assert.equal(logic.validateLocation({ ...medellin, openingYear: 2007, seatingCapacity: 0, staffCount: 0, monthlyRentCost: zero, averageMonthlyUtilities: zero }).errors.length, 5);
  assert.equal(logic.validateLocation({ ...medellin, openingYear: 2025 }, today).valid, false);
});
