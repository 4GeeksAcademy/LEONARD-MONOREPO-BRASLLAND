import { getLocationDimensions, track } from './telemetry.js';

export function emitInboundOrderCreated(order, ingredient) {
  const dimensions = getLocationDimensions(order.location_id, ingredient.category);
  // A supplier outside the directory has no identifier, so its name is used.
  const supplierId = order.supplier_id ?? order.supplier_name;
  if (!dimensions || !supplierId || !Number.isFinite(order.quantity) || !Number.isFinite(order.unit_price)) return false;
  track('inbound_order_created', {
    orderId: String(order.id),
    supplierId,
    productCount: 1,
    totalQuantity: order.quantity,
    totalCost: order.quantity * order.unit_price,
    ...dimensions,
  });
  return true;
}

export function emitIngredientPriceVariance(order, ingredient) {
  const dimensions = getLocationDimensions(order.location_id, ingredient.category);
  if (!dimensions || !Number.isFinite(order.expected_unit_price) || !Number.isFinite(order.unit_price)) return false;
  track('ingredient_price_variance_detected', {
    productId: ingredient.sku,
    expectedPrice: order.expected_unit_price,
    actualPrice: order.unit_price,
    variance: order.unit_price - order.expected_unit_price,
    ...dimensions,
  });
  return true;
}

export function emitStockWasteRegistered(order, ingredient) {
  const dimensions = getLocationDimensions(order.location_id, ingredient.category);
  if (!dimensions || !order.waste_reason || !Number.isFinite(order.unit_price)) return false;
  track('stock_waste_registered', {
    productId: ingredient.sku,
    quantity: order.quantity,
    cost: order.quantity * order.unit_price,
    reason: order.waste_reason,
    ...dimensions,
  });
  return true;
}

export function emitStockThresholdTriggered(order, ingredient, previousStock, remainingStock, daysUntilStockout) {
  const dimensions = getLocationDimensions(order.location_id, ingredient.category);
  const minimumStock = Number(ingredient.minimum_stock ?? 10);
  if (!dimensions || previousStock === null || !Number.isFinite(order.quantity) || !Number.isFinite(daysUntilStockout)) return false;
  if (previousStock < minimumStock || remainingStock >= minimumStock) return false;
  track('stock_threshold_triggered', {
    productId: ingredient.sku,
    currentStock: remainingStock,
    minimumThreshold: minimumStock,
    daysUntilStockout,
    ...dimensions,
  });
  return true;
}

export function emitDirectStockEditRejected(locationId, ingredient, attemptedQuantityChange, rejectionReason) {
  const dimensions = getLocationDimensions(locationId, ingredient.category);
  if (!dimensions || !Number.isInteger(attemptedQuantityChange)) return false;
  track('direct_stock_edit_rejected', {
    productId: ingredient.sku,
    attemptedQuantityChange,
    rejectionReason,
    timestamp: new Date().toISOString(),
    ...dimensions,
  });
  return true;
}
