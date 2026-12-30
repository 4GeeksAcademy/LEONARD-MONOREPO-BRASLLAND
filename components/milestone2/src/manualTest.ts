import { sampleLocations, sampleMenuItems, sampleSales, sampleWasteRecords } from "./data/sampleData.js";
import * as logic from "./index.js";

const menu = sampleMenuItems;
const locations = sampleLocations;
const sales = sampleSales;
const waste = sampleWasteRecords;

const operations: Record<string, () => unknown> = {
  "filter-location": () => logic.filterSalesByLocation(sales, "LOC-MEDELLIN-01"),
  "filter-category": () => logic.filterMenuItemsByCategory(menu, "Meat"),
  "sort-capacity": () => logic.sortLocationsByCapacity(locations, "desc"),
  "sort-price": () => logic.sortMenuItemsByPrice(menu, "COP", "asc"),
  "search-name": () => logic.findMenuItemByName(menu, "picanha 250G"),
  "search-capacity": () => logic.binarySearchLocationByCapacity(logic.sortLocationsByCapacity(locations, "asc"), 100),
  "report-countries": () => logic.calculateCountryComparison(sales, locations, menu),
  "report-ranking": () => logic.rankLocationsByPerformance(locations, sales, waste, menu),
  "report-top": () => logic.findTopSellingItems(sales, menu, 3),
  "report-payments": () => logic.countSalesByPaymentMethod(sales),
  validate: () => logic.validateMenuItem({ ...menu[0]!, name: "", prepTimeMinutes: 90 }),
};

const output = document.getElementById("output")!;
const title = document.getElementById("output-title")!;

for (const button of document.querySelectorAll<HTMLButtonElement>("button[data-operation]")) {
  button.addEventListener("click", () => {
    title.textContent = button.textContent;
    output.textContent = JSON.stringify(operations[button.dataset.operation!]!(), null, 2);
  });
}
