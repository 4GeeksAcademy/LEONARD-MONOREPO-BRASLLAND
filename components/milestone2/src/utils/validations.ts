import type { Location, MenuItem, Price, SaleTransaction, ValidationResult } from "../types/index.js";

const FOUNDING_YEAR = 2008;
const MAX_PREP_TIME_MINUTES = 60;

function toResult(checks: Array<[passes: boolean, message: string]>): ValidationResult {
  const errors = checks.filter(([passes]) => !passes).map(([, message]) => message);
  return { valid: errors.length === 0, errors };
}

// Written as "is above zero" so that NaN is rejected as well.
function isPositivePrice(price: Price): boolean {
  return price.USD > 0 && price.COP > 0;
}

export function validateMenuItem(item: MenuItem): ValidationResult {
  return toResult([
    [item.name.trim() !== "", "name must not be empty"],
    [isPositivePrice(item.basePrice), "basePrice must be greater than 0 in USD and COP"],
    [isPositivePrice(item.ingredientCost), "ingredientCost must be greater than 0 in USD and COP"],
    [
      item.prepTimeMinutes > 0 && item.prepTimeMinutes <= MAX_PREP_TIME_MINUTES,
      `prepTimeMinutes must be greater than 0 and at most ${MAX_PREP_TIME_MINUTES}`,
    ],
    [item.isAvailableInColombia || item.isAvailableInUSA, "item must be available in at least one country"],
  ]);
}

export function validateSaleTransaction(sale: SaleTransaction): ValidationResult {
  return toResult([
    [sale.quantity > 0, "quantity must be greater than 0"],
    [isPositivePrice(sale.totalPrice), "totalPrice must be greater than 0 in USD and COP"],
    [sale.waiterName.trim() !== "", "waiterName must not be empty"],
  ]);
}

export function validateLocation(location: Location, today: Date = new Date()): ValidationResult {
  const currentYear = today.getFullYear();
  return toResult([
    [
      location.openingYear >= FOUNDING_YEAR && location.openingYear <= currentYear,
      `openingYear must be between ${FOUNDING_YEAR} and ${currentYear}`,
    ],
    [location.seatingCapacity > 0, "seatingCapacity must be greater than 0"],
    [location.staffCount > 0, "staffCount must be greater than 0"],
    [isPositivePrice(location.monthlyRentCost), "monthlyRentCost must be greater than 0 in USD and COP"],
    [isPositivePrice(location.averageMonthlyUtilities), "averageMonthlyUtilities must be greater than 0 in USD and COP"],
  ]);
}
