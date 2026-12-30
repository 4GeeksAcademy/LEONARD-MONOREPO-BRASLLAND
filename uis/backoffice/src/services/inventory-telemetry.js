import { getLocationDimensions, track } from './telemetry.js';

// The briefing's example: a price is abnormal when it differs by more than 10% from the previous one.
export const PRICE_VARIANCE_THRESHOLD = 0.1;

// Dimensions required by the telemetry briefing in every inventory event.
function inventoryDimensions(locationId, ingredient, quantity) {
  const location = getLocationDimensions(locationId, ingredient.category);
  if (!location || !Number.isFinite(quantity)) return null;
  return { ...location, productId: ingredient.sku, unit: ingredient.unit, quantity };
}

// A supplier outside the directory has no identifier, so its name is used.
const supplierOf = order => order.supplier_id ?? order.supplier_name;

export function emitInboundOrderCreated(order, ingredient) {
  const dimensions = inventoryDimensions(order.location_id, ingredient, order.quantity);
  if (!dimensions || !Number.isFinite(order.unit_price)) return false;
  track('inbound_order_created', {
    orderId: String(order.id),
    supplierId: supplierOf(order),
    productCount: 1,
    totalQuantity: order.quantity,
    totalCost: order.quantity * order.unit_price,
    ...dimensions,
  });
  return true;
}

export function emitIngredientPriceVariance(order, ingredient) {
  const dimensions = inventoryDimensions(order.location_id, ingredient, order.quantity);
  const expected = order.expected_unit_price;
  if (!dimensions || !Number.isFinite(expected) || !Number.isFinite(order.unit_price)) return false;
  const variance = order.unit_price - expected;
  if (Math.abs(variance) <= expected * PRICE_VARIANCE_THRESHOLD) return false;
  track('ingredient_price_variance_detected', {
    orderId: String(order.id),
    supplierId: supplierOf(order),
    expectedPrice: expected,
    actualPrice: order.unit_price,
    variance,
    ...dimensions,
  });
  return true;
}

export function emitOutboundOrderCreated(order, ingredient) {
  const dimensions = inventoryDimensions(order.location_id, ingredient, order.quantity);
  if (!dimensions || order.reason !== 'consumption') return false;
  track('outbound_order_created', {
    orderId: String(order.id),
    productCount: 1,
    totalQuantity: order.quantity,
    ...dimensions,
  });
  return true;
}

export function emitStockWasteRegistered(order, ingredient) {
  const dimensions = inventoryDimensions(order.location_id, ingredient, order.quantity);
  if (!dimensions || !order.waste_reason || !Number.isFinite(order.unit_price)) return false;
  track('stock_waste_registered', {
    cost: order.quantity * order.unit_price,
    reason: order.waste_reason,
    ...dimensions,
  });
  return true;
}

// `status` is the ingredient as the API returns it for the location, after the exit.
export function emitStockThresholdTriggered(order, status) {
  const dimensions = inventoryDimensions(order.location_id, status, order.quantity);
  const { current_stock: currentStock, minimum_stock: minimumThreshold, daysUntilStockout } = status;
  if (!dimensions || !Number.isFinite(daysUntilStockout)) return false;
  if (currentStock >= minimumThreshold || currentStock + order.quantity < minimumThreshold) return false;
  track('stock_threshold_triggered', { currentStock, minimumThreshold, daysUntilStockout, ...dimensions });
  return true;
}

export function emitDirectStockEditRejected(locationId, ingredient, attemptedQuantityChange, rejectionReason) {
  const dimensions = inventoryDimensions(locationId, ingredient, attemptedQuantityChange);
  if (!dimensions || !Number.isInteger(attemptedQuantityChange)) return false;
  track('direct_stock_edit_rejected', {
    attemptedQuantityChange,
    rejectionReason,
    timestamp: new Date().toISOString(),
    ...dimensions,
  });
  return true;
}
